from datetime import datetime, timezone
from typing import Optional
from uuid import UUID
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.claude import claude_client
from app.core.security import hash_likes_snapshot
from app.models.media import MediaItem, UserLike
from app.models.recommendation import Recommendation, RecommendationSession


class RecommendationService:
    async def get_user_likes_for_recommendations(
        self,
        db: AsyncSession,
        user_id: UUID,
        media_types: Optional[list[str]] = None,
    ) -> list[dict]:
        """Get user's likes formatted for Claude."""
        query = (
            select(UserLike)
            .options(selectinload(UserLike.media_item))
            .where(UserLike.user_id == user_id)
        )

        if media_types:
            query = query.join(MediaItem).where(MediaItem.media_type.in_(media_types))

        result = await db.execute(query)
        likes = result.scalars().all()

        return [
            {
                "title": like.media_item.title,
                "media_type": like.media_item.media_type,
                "external_ids": like.media_item.external_ids,
                "metadata": like.media_item.metadata_,
            }
            for like in likes
        ]

    async def generate_recommendations(
        self,
        db: AsyncSession,
        user_id: UUID,
        media_types: Optional[list[str]] = None,
        force_regenerate: bool = False,
    ) -> list[Recommendation]:
        """Generate new recommendations using Claude."""
        # Get user's likes
        likes = await self.get_user_likes_for_recommendations(db, user_id, media_types)

        if not likes:
            return []

        # Create snapshot hash
        snapshot_hash = hash_likes_snapshot([like["title"] for like in likes])

        # Check if we have recent recommendations with same likes
        if not force_regenerate:
            existing = await self._get_cached_recommendations(
                db, user_id, media_types, snapshot_hash
            )
            if existing:
                return existing

        # Generate new recommendations
        prompt, claude_recommendations = await claude_client.generate_recommendations(
            likes=likes,
            media_types=media_types,
            num_recommendations=10,
        )

        # Create session
        session = RecommendationSession(
            user_id=user_id,
            media_types=media_types,
            likes_snapshot_hash=snapshot_hash,
            claude_prompt=prompt,
            claude_response=str(claude_recommendations),
        )
        db.add(session)
        await db.flush()

        # Process recommendations
        recommendations = []
        for rec_data in claude_recommendations:
            try:
                # Create or find media item
                media_item = await self._get_or_create_media_item(db, rec_data)

                # Create recommendation
                recommendation = Recommendation(
                    user_id=user_id,
                    media_item_id=media_item.id,
                    session_id=session.id,
                    score=rec_data.get("score"),
                    reasoning=rec_data.get("reason"),
                )
                db.add(recommendation)
                recommendations.append(recommendation)

            except Exception:
                # Skip invalid recommendations
                continue

        await db.commit()

        # Refresh to load relationships
        for rec in recommendations:
            await db.refresh(rec, ["media_item"])

        return recommendations

    async def _get_cached_recommendations(
        self,
        db: AsyncSession,
        user_id: UUID,
        media_types: Optional[list[str]],
        snapshot_hash: str,
    ) -> Optional[list[Recommendation]]:
        """Check for cached recommendations."""
        # Find recent session with matching hash
        query = select(RecommendationSession).where(
            RecommendationSession.user_id == user_id,
            RecommendationSession.likes_snapshot_hash == snapshot_hash,
        )

        if media_types:
            query = query.where(RecommendationSession.media_types == media_types)

        query = query.order_by(RecommendationSession.created_at.desc()).limit(1)

        result = await db.execute(query)
        session = result.scalar_one_or_none()

        if not session:
            return None

        # Get recommendations for this session
        result = await db.execute(
            select(Recommendation)
            .options(selectinload(Recommendation.media_item))
            .where(
                Recommendation.session_id == session.id,
                Recommendation.dismissed == False,
            )
            .order_by(Recommendation.score.desc())
        )

        return list(result.scalars().all())

    async def _get_or_create_media_item(
        self, db: AsyncSession, rec_data: dict
    ) -> MediaItem:
        """Create or find a media item from recommendation data."""
        title = rec_data.get("title", "Unknown")
        media_type = rec_data.get("media_type", "movie")

        # Check if item exists by title and type
        result = await db.execute(
            select(MediaItem).where(
                MediaItem.title == title,
                MediaItem.media_type == media_type,
            )
        )
        existing = result.scalar_one_or_none()

        if existing:
            return existing

        # Create new item
        media_item = MediaItem(
            media_type=media_type,
            title=title,
            external_ids={},
            metadata_={
                "year": rec_data.get("year"),
                "artist": rec_data.get("artist"),
                "director": rec_data.get("director"),
                "genre": rec_data.get("genre", []),
                "source": "claude_recommendation",
            },
        )
        db.add(media_item)
        await db.flush()

        return media_item

    async def get_recommendations(
        self,
        db: AsyncSession,
        user_id: UUID,
        include_dismissed: bool = False,
    ) -> list[Recommendation]:
        """Get user's current recommendations."""
        query = (
            select(Recommendation)
            .options(selectinload(Recommendation.media_item))
            .where(Recommendation.user_id == user_id)
        )

        if not include_dismissed:
            query = query.where(Recommendation.dismissed == False)

        query = query.order_by(Recommendation.score.desc())

        result = await db.execute(query)
        return list(result.scalars().all())

    async def dismiss_recommendation(
        self, db: AsyncSession, user_id: UUID, recommendation_id: UUID
    ) -> bool:
        """Mark a recommendation as dismissed."""
        result = await db.execute(
            select(Recommendation).where(
                Recommendation.id == recommendation_id,
                Recommendation.user_id == user_id,
            )
        )
        recommendation = result.scalar_one_or_none()

        if not recommendation:
            return False

        recommendation.dismissed = True
        await db.commit()
        return True

    async def save_recommendation(
        self, db: AsyncSession, user_id: UUID, recommendation_id: UUID
    ) -> bool:
        """Mark a recommendation as saved."""
        result = await db.execute(
            select(Recommendation).where(
                Recommendation.id == recommendation_id,
                Recommendation.user_id == user_id,
            )
        )
        recommendation = result.scalar_one_or_none()

        if not recommendation:
            return False

        recommendation.saved = True
        await db.commit()
        return True


recommendation_service = RecommendationService()
