import json
import logging
import re
from datetime import datetime, timezone
from uuid import UUID
import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.platforms.base import BasePlatform
from app.models.platform import PlatformConnection
from app.models.media import UserLike

logger = logging.getLogger(__name__)


class IMDBPlatform(BasePlatform):
    platform_id = "imdb"
    name = "IMDB"
    auth_type = "scrape"

    BASE_URL = "https://www.imdb.com"

    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
    }

    async def get_auth_url(self, state: str) -> str:
        raise NotImplementedError("IMDB uses profile URL scraping, not OAuth")

    async def handle_callback(
        self, code: str, db: AsyncSession, user_id: UUID
    ) -> PlatformConnection:
        raise NotImplementedError("IMDB uses profile URL scraping, not OAuth")

    async def connect_with_profile(
        self, profile_url: str, db: AsyncSession, user_id: UUID
    ) -> PlatformConnection:
        """Connect using IMDB profile URL."""
        # Validate and extract user ID from URL
        # Supports: https://www.imdb.com/user/ur12345678/
        match = re.search(r"imdb\.com/user/(ur\d+)", profile_url)
        if not match:
            raise ValueError(
                "Invalid IMDB profile URL. Expected format: https://www.imdb.com/user/ur12345678/"
            )

        imdb_user_id = match.group(1)

        # Verify the profile exists and is public
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.BASE_URL}/user/{imdb_user_id}/ratings",
                headers=self.HEADERS,
                follow_redirects=True,
            )

            if response.status_code == 404:
                raise ValueError("IMDB profile not found")

            if "private" in response.text.lower() and "this list is private" in response.text.lower():
                raise ValueError("IMDB profile is private. Please make your ratings public.")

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
            connection.external_user_id = imdb_user_id
            connection.sync_status = "pending"
        else:
            connection = PlatformConnection(
                user_id=user_id,
                platform=self.platform_id,
                external_user_id=imdb_user_id,
                sync_status="pending",
            )
            db.add(connection)

        await db.commit()
        await db.refresh(connection)
        return connection

    async def refresh_token(
        self, connection: PlatformConnection, db: AsyncSession
    ) -> bool:
        # IMDB doesn't use tokens
        return True

    async def sync_likes(
        self, connection: PlatformConnection, db: AsyncSession
    ) -> list[UserLike]:
        """Scrape user's ratings and watchlist from IMDB."""
        likes = []
        imdb_user_id = connection.external_user_id

        connection.sync_status = "syncing"
        await db.commit()

        try:
            # Scrape ratings
            likes.extend(await self._scrape_ratings(imdb_user_id, connection.user_id, db))

            # Scrape watchlist
            likes.extend(await self._scrape_watchlist(imdb_user_id, connection.user_id, db))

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

    def _extract_next_data(self, html: str) -> dict | None:
        """Extract __NEXT_DATA__ JSON from IMDB page HTML."""
        match = re.search(
            r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>',
            html,
            re.DOTALL,
        )
        if not match:
            return None
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            return None

    async def _scrape_ratings(
        self, imdb_user_id: str, user_id: UUID, db: AsyncSession
    ) -> list[UserLike]:
        """Scrape user's rated titles from IMDB's __NEXT_DATA__ JSON."""
        likes = []
        page = 1

        async with httpx.AsyncClient(timeout=30.0) as client:
            url = f"{self.BASE_URL}/user/{imdb_user_id}/ratings"

            while url:
                response = await client.get(
                    url,
                    headers=self.HEADERS,
                    follow_redirects=True,
                )
                response.raise_for_status()

                next_data = self._extract_next_data(response.text)
                if not next_data:
                    logger.warning("Could not extract __NEXT_DATA__ from IMDB ratings page %d", page)
                    break

                page_props = next_data.get("props", {}).get("pageProps", {})
                search_data = (
                    page_props
                    .get("mainColumnData", {})
                    .get("advancedTitleSearch", {})
                )
                edges = search_data.get("edges", [])

                if not edges:
                    break

                for edge in edges:
                    try:
                        node = edge.get("node", {})
                        title_data = node.get("title", {})

                        imdb_id = title_data.get("id")
                        title_text = title_data.get("titleText", {}).get("text")
                        if not imdb_id or not title_text:
                            continue

                        # Determine media type
                        title_type = title_data.get("titleType", {}).get("id", "")
                        if title_type in ("tvSeries", "tvMiniSeries"):
                            media_type = "tv_show"
                        elif title_type == "tvMovie":
                            media_type = "movie"
                        elif title_type == "videoGame":
                            continue  # skip video games
                        else:
                            media_type = "movie"

                        # Extract year
                        release_year = title_data.get("releaseYear", {})
                        year = release_year.get("year") if release_year else None

                        # Extract aggregate rating (user's personal rating
                        # is not available without authentication)
                        aggregate_rating = (
                            title_data.get("ratingsSummary", {}).get("aggregateRating")
                        )

                        # Extract genres
                        genres = []
                        title_genres = title_data.get("titleGenres", {})
                        if title_genres:
                            for g in title_genres.get("genres", []):
                                genre_text = g.get("genre", {}).get("text")
                                if genre_text:
                                    genres.append(genre_text)

                        media_item = await self.get_or_create_media_item(
                            db,
                            media_type=media_type,
                            title=title_text,
                            external_ids={"imdb": imdb_id},
                            metadata={
                                "year": year,
                                "imdb_rating": aggregate_rating,
                                "genres": genres,
                                "source": "imdb_ratings",
                            },
                        )

                        # All titles on the ratings page are ones the user
                        # explicitly rated, so treat them as likes
                        like = await self.create_user_like(
                            db,
                            user_id=user_id,
                            media_item_id=media_item.id,
                            source_platform=self.platform_id,
                        )
                        likes.append(like)

                    except Exception:
                        continue

                # Handle pagination
                page_info = search_data.get("pageInfo", {})
                if page_info.get("hasNextPage") and page_info.get("endCursor"):
                    page += 1
                    url = (
                        f"{self.BASE_URL}/user/{imdb_user_id}/ratings"
                        f"?cursor={page_info['endCursor']}"
                    )
                else:
                    url = None

        await db.commit()
        return likes

    async def _scrape_watchlist(
        self, imdb_user_id: str, user_id: UUID, db: AsyncSession
    ) -> list[UserLike]:
        """Scrape user's watchlist using __NEXT_DATA__ JSON."""
        likes = []
        page = 1

        async with httpx.AsyncClient(timeout=30.0) as client:
            url = f"{self.BASE_URL}/user/{imdb_user_id}/watchlist"

            while url:
                response = await client.get(
                    url,
                    headers=self.HEADERS,
                    follow_redirects=True,
                )

                if response.status_code != 200:
                    # Watchlist might be private
                    return likes

                next_data = self._extract_next_data(response.text)
                if not next_data:
                    logger.warning("Could not extract __NEXT_DATA__ from IMDB watchlist page %d", page)
                    break

                page_props = next_data.get("props", {}).get("pageProps", {})
                search_data = (
                    page_props
                    .get("mainColumnData", {})
                    .get("advancedTitleSearch", {})
                )
                edges = search_data.get("edges", [])

                if not edges:
                    break

                for edge in edges:
                    try:
                        node = edge.get("node", {})
                        title_data = node.get("title", {})

                        imdb_id = title_data.get("id")
                        title_text = title_data.get("titleText", {}).get("text")
                        if not imdb_id or not title_text:
                            continue

                        title_type = title_data.get("titleType", {}).get("id", "")
                        if title_type in ("tvSeries", "tvMiniSeries"):
                            media_type = "tv_show"
                        elif title_type == "videoGame":
                            continue
                        else:
                            media_type = "movie"

                        release_year = title_data.get("releaseYear", {})
                        year = release_year.get("year") if release_year else None

                        genres = []
                        title_genres = title_data.get("titleGenres", {})
                        if title_genres:
                            for g in title_genres.get("genres", []):
                                genre_text = g.get("genre", {}).get("text")
                                if genre_text:
                                    genres.append(genre_text)

                        media_item = await self.get_or_create_media_item(
                            db,
                            media_type=media_type,
                            title=title_text,
                            external_ids={"imdb": imdb_id},
                            metadata={
                                "year": year,
                                "genres": genres,
                                "source": "imdb_watchlist",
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

                # Handle pagination
                page_info = search_data.get("pageInfo", {})
                if page_info.get("hasNextPage") and page_info.get("endCursor"):
                    page += 1
                    url = (
                        f"{self.BASE_URL}/user/{imdb_user_id}/watchlist"
                        f"?cursor={page_info['endCursor']}"
                    )
                else:
                    url = None

        await db.commit()
        return likes
