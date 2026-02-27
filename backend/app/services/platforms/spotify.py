from datetime import datetime, timezone, timedelta
from typing import Optional
from uuid import UUID
import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.platforms.base import BasePlatform
from app.models.platform import PlatformConnection
from app.models.media import UserLike
from app.core.config import settings
from app.core.security import encrypt_token, decrypt_token


class SpotifyPlatform(BasePlatform):
    platform_id = "spotify"
    name = "Spotify"
    auth_type = "oauth"

    AUTHORIZE_URL = "https://accounts.spotify.com/authorize"
    TOKEN_URL = "https://accounts.spotify.com/api/token"
    API_BASE = "https://api.spotify.com/v1"

    SCOPES = [
        "user-library-read",  # Saved tracks and albums
        "user-follow-read",  # Followed artists
        "user-top-read",  # Top tracks and artists
    ]

    async def get_auth_url(self, state: str) -> str:
        params = {
            "client_id": settings.SPOTIFY_CLIENT_ID,
            "response_type": "code",
            "redirect_uri": settings.SPOTIFY_REDIRECT_URI,
            "scope": " ".join(self.SCOPES),
            "state": state,
        }
        query = "&".join(f"{k}={v}" for k, v in params.items())
        return f"{self.AUTHORIZE_URL}?{query}"

    async def handle_callback(
        self, code: str, db: AsyncSession, user_id: UUID
    ) -> PlatformConnection:
        # Exchange code for tokens
        async with httpx.AsyncClient() as client:
            response = await client.post(
                self.TOKEN_URL,
                data={
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": settings.SPOTIFY_REDIRECT_URI,
                    "client_id": settings.SPOTIFY_CLIENT_ID,
                    "client_secret": settings.SPOTIFY_CLIENT_SECRET,
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            response.raise_for_status()
            token_data = response.json()

        access_token = token_data["access_token"]
        refresh_token = token_data.get("refresh_token")
        expires_in = token_data.get("expires_in", 3600)

        # Get user profile
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.API_BASE}/me",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            response.raise_for_status()
            profile = response.json()

        # Check for existing connection
        from sqlalchemy import select

        result = await db.execute(
            select(PlatformConnection).where(
                PlatformConnection.user_id == user_id,
                PlatformConnection.platform == self.platform_id,
            )
        )
        connection = result.scalar_one_or_none()

        if connection:
            # Update existing connection
            connection.access_token = encrypt_token(access_token)
            connection.refresh_token = (
                encrypt_token(refresh_token) if refresh_token else connection.refresh_token
            )
            connection.token_expires_at = datetime.now(timezone.utc) + timedelta(
                seconds=expires_in
            )
            connection.external_user_id = profile["id"]
            connection.sync_status = "pending"
        else:
            # Create new connection
            connection = PlatformConnection(
                user_id=user_id,
                platform=self.platform_id,
                access_token=encrypt_token(access_token),
                refresh_token=encrypt_token(refresh_token) if refresh_token else None,
                token_expires_at=datetime.now(timezone.utc)
                + timedelta(seconds=expires_in),
                external_user_id=profile["id"],
                sync_status="pending",
            )
            db.add(connection)

        await db.commit()
        await db.refresh(connection)
        return connection

    async def connect_with_profile(
        self, profile_url: str, db: AsyncSession, user_id: UUID
    ) -> PlatformConnection:
        raise NotImplementedError("Spotify requires OAuth authentication")

    async def refresh_token(
        self, connection: PlatformConnection, db: AsyncSession
    ) -> bool:
        if not connection.refresh_token:
            return False

        refresh_token = decrypt_token(connection.refresh_token)

        async with httpx.AsyncClient() as client:
            response = await client.post(
                self.TOKEN_URL,
                data={
                    "grant_type": "refresh_token",
                    "refresh_token": refresh_token,
                    "client_id": settings.SPOTIFY_CLIENT_ID,
                    "client_secret": settings.SPOTIFY_CLIENT_SECRET,
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )

            if response.status_code != 200:
                return False

            token_data = response.json()

        connection.access_token = encrypt_token(token_data["access_token"])
        if "refresh_token" in token_data:
            connection.refresh_token = encrypt_token(token_data["refresh_token"])
        connection.token_expires_at = datetime.now(timezone.utc) + timedelta(
            seconds=token_data.get("expires_in", 3600)
        )

        await db.commit()
        return True

    async def sync_likes(
        self, connection: PlatformConnection, db: AsyncSession
    ) -> list[UserLike]:
        """Sync liked songs and saved albums from Spotify."""
        # Check and refresh token if needed
        if connection.token_expires_at and connection.token_expires_at < datetime.now(
            timezone.utc
        ):
            refreshed = await self.refresh_token(connection, db)
            if not refreshed:
                connection.sync_status = "failed"
                connection.sync_error = "Token refresh failed"
                await db.commit()
                return []

        access_token = decrypt_token(connection.access_token)
        likes = []

        connection.sync_status = "syncing"
        await db.commit()

        try:
            # Fetch liked songs
            likes.extend(
                await self._fetch_liked_songs(access_token, connection.user_id, db)
            )

            # Fetch saved albums
            likes.extend(
                await self._fetch_saved_albums(access_token, connection.user_id, db)
            )

            connection.sync_status = "completed"
            connection.last_sync_at = datetime.now(timezone.utc)
            connection.sync_error = None
            await db.commit()

        except Exception as e:
            connection.sync_status = "failed"
            connection.sync_error = str(e)
            await db.commit()
            raise

        return likes

    async def _fetch_liked_songs(
        self, access_token: str, user_id: UUID, db: AsyncSession
    ) -> list[UserLike]:
        likes = []
        next_url = f"{self.API_BASE}/me/tracks?limit=50"

        async with httpx.AsyncClient() as client:
            while next_url:
                response = await client.get(
                    next_url,
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                response.raise_for_status()
                data = response.json()

                for item in data.get("items", []):
                    track = item["track"]
                    if not track:
                        continue

                    # Create media item
                    media_item = await self.get_or_create_media_item(
                        db,
                        media_type="song",
                        title=track["name"],
                        external_ids={
                            "spotify": track["id"],
                            "isrc": track.get("external_ids", {}).get("isrc"),
                        },
                        metadata={
                            "artist": ", ".join(a["name"] for a in track["artists"]),
                            "album": track["album"]["name"],
                            "duration_ms": track["duration_ms"],
                            "popularity": track["popularity"],
                            "release_date": track["album"].get("release_date"),
                            "preview_url": track.get("preview_url"),
                            "image_url": (
                                track["album"]["images"][0]["url"]
                                if track["album"]["images"]
                                else None
                            ),
                        },
                    )

                    # Create like
                    like = await self.create_user_like(
                        db,
                        user_id=user_id,
                        media_item_id=media_item.id,
                        source_platform=self.platform_id,
                        liked_at=item.get("added_at"),
                    )
                    likes.append(like)

                next_url = data.get("next")

        await db.commit()
        return likes

    async def _fetch_saved_albums(
        self, access_token: str, user_id: UUID, db: AsyncSession
    ) -> list[UserLike]:
        likes = []
        next_url = f"{self.API_BASE}/me/albums?limit=50"

        async with httpx.AsyncClient() as client:
            while next_url:
                response = await client.get(
                    next_url,
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                response.raise_for_status()
                data = response.json()

                for item in data.get("items", []):
                    album = item["album"]

                    # Create media item
                    media_item = await self.get_or_create_media_item(
                        db,
                        media_type="album",
                        title=album["name"],
                        external_ids={
                            "spotify": album["id"],
                            "upc": album.get("external_ids", {}).get("upc"),
                        },
                        metadata={
                            "artist": ", ".join(a["name"] for a in album["artists"]),
                            "total_tracks": album["total_tracks"],
                            "release_date": album.get("release_date"),
                            "label": album.get("label"),
                            "image_url": (
                                album["images"][0]["url"] if album["images"] else None
                            ),
                        },
                    )

                    # Create like
                    like = await self.create_user_like(
                        db,
                        user_id=user_id,
                        media_item_id=media_item.id,
                        source_platform=self.platform_id,
                        liked_at=item.get("added_at"),
                    )
                    likes.append(like)

                next_url = data.get("next")

        await db.commit()
        return likes
