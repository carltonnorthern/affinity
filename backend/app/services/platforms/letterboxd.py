import re
from datetime import datetime, timezone
from uuid import UUID
import httpx
from bs4 import BeautifulSoup
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.platforms.base import BasePlatform
from app.models.platform import PlatformConnection
from app.models.media import UserLike


class LetterboxdPlatform(BasePlatform):
    platform_id = "letterboxd"
    name = "Letterboxd"
    auth_type = "scrape"

    BASE_URL = "https://letterboxd.com"

    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
    }

    async def get_auth_url(self, state: str) -> str:
        raise NotImplementedError("Letterboxd uses profile URL scraping, not OAuth")

    async def handle_callback(
        self, code: str, db: AsyncSession, user_id: UUID
    ) -> PlatformConnection:
        raise NotImplementedError("Letterboxd uses profile URL scraping, not OAuth")

    async def connect_with_profile(
        self, profile_url: str, db: AsyncSession, user_id: UUID
    ) -> PlatformConnection:
        """Connect using Letterboxd profile URL."""
        # Validate and extract username from URL
        # Supports: https://letterboxd.com/username/
        match = re.search(r"letterboxd\.com/([a-zA-Z0-9_]+)", profile_url)
        if not match:
            raise ValueError(
                "Invalid Letterboxd profile URL. Expected format: https://letterboxd.com/username/"
            )

        username = match.group(1)

        # Verify the profile exists
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.BASE_URL}/{username}/",
                headers=self.HEADERS,
                follow_redirects=True,
            )

            if response.status_code == 404:
                raise ValueError("Letterboxd profile not found")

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
            connection.external_user_id = username
            connection.sync_status = "pending"
        else:
            connection = PlatformConnection(
                user_id=user_id,
                platform=self.platform_id,
                external_user_id=username,
                sync_status="pending",
            )
            db.add(connection)

        await db.commit()
        await db.refresh(connection)
        return connection

    async def refresh_token(
        self, connection: PlatformConnection, db: AsyncSession
    ) -> bool:
        # Letterboxd doesn't use tokens
        return True

    async def sync_likes(
        self, connection: PlatformConnection, db: AsyncSession
    ) -> list[UserLike]:
        """Scrape user's liked and rated films from Letterboxd."""
        likes = []
        username = connection.external_user_id

        connection.sync_status = "syncing"
        await db.commit()

        try:
            # Scrape liked films
            likes.extend(await self._scrape_likes(username, connection.user_id, db))

            # Scrape rated films (4+ stars)
            likes.extend(await self._scrape_ratings(username, connection.user_id, db))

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

    async def _scrape_likes(
        self, username: str, user_id: UUID, db: AsyncSession
    ) -> list[UserLike]:
        """Scrape user's liked films."""
        likes = []
        page = 1

        async with httpx.AsyncClient(timeout=30.0) as client:
            while True:
                response = await client.get(
                    f"{self.BASE_URL}/{username}/likes/films/page/{page}/",
                    headers=self.HEADERS,
                    follow_redirects=True,
                )

                if response.status_code != 200:
                    break

                soup = BeautifulSoup(response.text, "lxml")

                # Find film posters
                films = soup.select(".poster-container")

                if not films:
                    break

                for film in films:
                    try:
                        poster = film.select_one(".film-poster")
                        if not poster:
                            continue

                        # Get film slug
                        film_slug = poster.get("data-film-slug", "")
                        if not film_slug:
                            continue

                        # Get title from image alt or data attribute
                        img = poster.select_one("img")
                        title = img.get("alt", "") if img else ""

                        if not title:
                            continue

                        # Try to get year from the page later or use slug
                        year = None

                        # Get TMDB ID if available
                        tmdb_id = poster.get("data-tmdb-id")

                        media_item = await self.get_or_create_media_item(
                            db,
                            media_type="movie",
                            title=title,
                            external_ids={
                                "letterboxd": film_slug,
                                **({"tmdb": tmdb_id} if tmdb_id else {}),
                            },
                            metadata={
                                "year": year,
                                "source": "letterboxd_likes",
                            },
                        )

                        like = await self.create_user_like(
                            db,
                            user_id=user_id,
                            media_item_id=media_item.id,
                            source_platform=self.platform_id,
                        )
                        likes.append(like)

                    except Exception:
                        continue

                page += 1
                if page > 50:  # Safety limit
                    break

        await db.commit()
        return likes

    async def _scrape_ratings(
        self, username: str, user_id: UUID, db: AsyncSession
    ) -> list[UserLike]:
        """Scrape user's highly rated films (4+ stars)."""
        likes = []
        page = 1

        async with httpx.AsyncClient(timeout=30.0) as client:
            while True:
                # Get films rated 4+ stars
                response = await client.get(
                    f"{self.BASE_URL}/{username}/films/ratings/page/{page}/",
                    headers=self.HEADERS,
                    follow_redirects=True,
                )

                if response.status_code != 200:
                    break

                soup = BeautifulSoup(response.text, "lxml")

                # Find film items with ratings
                films = soup.select(".poster-container")

                if not films:
                    break

                for film in films:
                    try:
                        poster = film.select_one(".film-poster")
                        if not poster:
                            continue

                        # Get rating
                        rating_elem = film.select_one(".rating")
                        if not rating_elem:
                            continue

                        # Parse rating (class contains "rated-X" where X is 1-10 for half stars)
                        rating_class = " ".join(rating_elem.get("class", []))
                        rating_match = re.search(r"rated-(\d+)", rating_class)

                        if not rating_match:
                            continue

                        rating = int(rating_match.group(1))

                        # Only include 4+ star ratings (8+ in half-star scale)
                        if rating < 8:
                            continue

                        film_slug = poster.get("data-film-slug", "")
                        if not film_slug:
                            continue

                        img = poster.select_one("img")
                        title = img.get("alt", "") if img else ""

                        if not title:
                            continue

                        tmdb_id = poster.get("data-tmdb-id")

                        media_item = await self.get_or_create_media_item(
                            db,
                            media_type="movie",
                            title=title,
                            external_ids={
                                "letterboxd": film_slug,
                                **({"tmdb": tmdb_id} if tmdb_id else {}),
                            },
                            metadata={
                                "user_rating": rating / 2,  # Convert to 5-star scale
                                "source": "letterboxd_ratings",
                            },
                        )

                        like = await self.create_user_like(
                            db,
                            user_id=user_id,
                            media_item_id=media_item.id,
                            source_platform=self.platform_id,
                        )
                        likes.append(like)

                    except Exception:
                        continue

                page += 1
                if page > 50:  # Safety limit
                    break

        await db.commit()
        return likes
