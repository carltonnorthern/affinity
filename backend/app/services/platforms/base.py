from abc import ABC, abstractmethod
from typing import Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.platform import PlatformConnection
from app.models.media import MediaItem, UserLike


class BasePlatform(ABC):
    """Base class for platform integrations."""

    platform_id: str
    name: str
    auth_type: str  # 'oauth' or 'scrape'

    @abstractmethod
    async def get_auth_url(self, state: str) -> str:
        """Get OAuth authorization URL (for OAuth platforms)."""
        pass

    @abstractmethod
    async def handle_callback(
        self, code: str, db: AsyncSession, user_id: UUID
    ) -> PlatformConnection:
        """Handle OAuth callback and create connection (for OAuth platforms)."""
        pass

    @abstractmethod
    async def connect_with_profile(
        self, profile_url: str, db: AsyncSession, user_id: UUID
    ) -> PlatformConnection:
        """Connect using profile URL (for scrape platforms)."""
        pass

    @abstractmethod
    async def sync_likes(
        self, connection: PlatformConnection, db: AsyncSession
    ) -> list[UserLike]:
        """Sync user's likes from the platform."""
        pass

    @abstractmethod
    async def refresh_token(
        self, connection: PlatformConnection, db: AsyncSession
    ) -> bool:
        """Refresh OAuth token if needed (for OAuth platforms)."""
        pass

    async def get_or_create_media_item(
        self,
        db: AsyncSession,
        media_type: str,
        title: str,
        external_ids: dict,
        metadata: dict,
    ) -> MediaItem:
        """Get or create a media item."""
        from sqlalchemy import select
        from sqlalchemy.dialects.postgresql import insert

        # Try to find existing item by external IDs
        for id_type, id_value in external_ids.items():
            result = await db.execute(
                select(MediaItem).where(
                    MediaItem.external_ids[id_type].astext == str(id_value)
                )
            )
            existing = result.scalar_one_or_none()
            if existing:
                return existing

        # Create new item
        media_item = MediaItem(
            media_type=media_type,
            title=title,
            external_ids=external_ids,
            metadata_=metadata,
        )
        db.add(media_item)
        await db.flush()
        return media_item

    async def create_user_like(
        self,
        db: AsyncSession,
        user_id: UUID,
        media_item_id: UUID,
        source_platform: str,
        liked_at: Optional[str] = None,
    ) -> UserLike:
        """Create a user like record."""
        from datetime import datetime, timezone
        from sqlalchemy import select

        # Check if already exists
        result = await db.execute(
            select(UserLike).where(
                UserLike.user_id == user_id,
                UserLike.media_item_id == media_item_id,
                UserLike.source_platform == source_platform,
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            return existing

        like = UserLike(
            user_id=user_id,
            media_item_id=media_item_id,
            source_platform=source_platform,
            liked_at=datetime.fromisoformat(liked_at) if liked_at else None,
        )
        db.add(like)
        return like
