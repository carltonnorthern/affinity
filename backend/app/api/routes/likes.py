from uuid import UUID
from fastapi import APIRouter, HTTPException, status, Query
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload

from app.api.deps import Database, CurrentUser
from app.models.media import MediaItem, UserLike
from app.schemas.media import UserLikeResponse, LikesStatsResponse

router = APIRouter()


@router.get("", response_model=list[UserLikeResponse])
async def get_likes(
    user: CurrentUser,
    db: Database,
    media_type: str = Query(None, description="Filter by media type"),
    platform: str = Query(None, description="Filter by source platform"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
):
    """Get user's likes with pagination and filtering."""
    query = (
        select(UserLike)
        .options(selectinload(UserLike.media_item))
        .where(UserLike.user_id == user.id)
    )

    if media_type:
        query = query.join(MediaItem).where(MediaItem.media_type == media_type)

    if platform:
        query = query.where(UserLike.source_platform == platform)

    # Pagination
    offset = (page - 1) * page_size
    query = query.offset(offset).limit(page_size)

    # Order by most recent
    query = query.order_by(UserLike.imported_at.desc())

    result = await db.execute(query)
    likes = result.scalars().all()

    return [
        UserLikeResponse(
            id=like.id,
            media_item={
                "id": like.media_item.id,
                "media_type": like.media_item.media_type,
                "title": like.media_item.title,
                "external_ids": like.media_item.external_ids,
                "metadata": like.media_item.metadata_,
                "created_at": like.media_item.created_at,
            },
            source_platform=like.source_platform,
            liked_at=like.liked_at,
            imported_at=like.imported_at,
        )
        for like in likes
    ]


@router.get("/stats", response_model=LikesStatsResponse)
async def get_likes_stats(user: CurrentUser, db: Database):
    """Get aggregated statistics about user's likes."""
    # Total count
    total_result = await db.execute(
        select(func.count(UserLike.id)).where(UserLike.user_id == user.id)
    )
    total = total_result.scalar() or 0

    # Count by media type
    by_type_result = await db.execute(
        select(MediaItem.media_type, func.count(UserLike.id))
        .join(UserLike, UserLike.media_item_id == MediaItem.id)
        .where(UserLike.user_id == user.id)
        .group_by(MediaItem.media_type)
    )
    by_type = {row[0]: row[1] for row in by_type_result.all()}

    # Count by platform
    by_platform_result = await db.execute(
        select(UserLike.source_platform, func.count(UserLike.id))
        .where(UserLike.user_id == user.id)
        .group_by(UserLike.source_platform)
    )
    by_platform = {row[0]: row[1] for row in by_platform_result.all()}

    return LikesStatsResponse(
        total=total,
        by_type=by_type,
        by_platform=by_platform,
    )


@router.delete("/{like_id}")
async def delete_like(like_id: UUID, user: CurrentUser, db: Database):
    """Remove a like from the user's collection."""
    result = await db.execute(
        select(UserLike).where(
            UserLike.id == like_id,
            UserLike.user_id == user.id,
        )
    )
    like = result.scalar_one_or_none()

    if not like:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Like not found",
        )

    await db.delete(like)
    await db.commit()

    return {"message": "Like removed"}
