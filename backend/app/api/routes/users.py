import json
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import selectinload
import io

from app.api.deps import Database, CurrentUser
from app.models.user import User
from app.models.platform import PlatformConnection
from app.models.media import UserLike
from app.models.recommendation import Recommendation
from app.schemas.user import UserResponse, UserUpdate

router = APIRouter()


@router.get("", response_model=UserResponse)
async def get_current_user(user: CurrentUser):
    """Get current user's profile."""
    return user


@router.patch("", response_model=UserResponse)
async def update_user(
    update: UserUpdate,
    user: CurrentUser,
    db: Database,
):
    """Update current user's profile."""
    if update.display_name is not None:
        user.display_name = update.display_name
    if update.avatar_url is not None:
        user.avatar_url = update.avatar_url

    await db.commit()
    await db.refresh(user)
    return user


@router.delete("")
async def delete_user(user: CurrentUser, db: Database):
    """Delete current user and all associated data."""
    await db.delete(user)
    await db.commit()
    return {"message": "Account deleted successfully"}


@router.get("/export")
async def export_user_data(user: CurrentUser, db: Database):
    """Export all user data (GDPR compliance)."""
    # Gather all user data
    export_data = {
        "user": {
            "id": str(user.id),
            "email": user.email,
            "display_name": user.display_name,
            "avatar_url": user.avatar_url,
            "created_at": user.created_at.isoformat(),
            "last_login": user.last_login.isoformat(),
        },
        "platform_connections": [],
        "likes": [],
        "recommendations": [],
        "exported_at": datetime.now(timezone.utc).isoformat(),
    }

    # Platform connections
    result = await db.execute(
        select(PlatformConnection).where(PlatformConnection.user_id == user.id)
    )
    connections = result.scalars().all()
    for conn in connections:
        export_data["platform_connections"].append(
            {
                "platform": conn.platform,
                "external_user_id": conn.external_user_id,
                "last_sync_at": conn.last_sync_at.isoformat() if conn.last_sync_at else None,
                "created_at": conn.created_at.isoformat(),
            }
        )

    # Likes with media items
    result = await db.execute(
        select(UserLike)
        .options(selectinload(UserLike.media_item))
        .where(UserLike.user_id == user.id)
    )
    likes = result.scalars().all()
    for like in likes:
        export_data["likes"].append(
            {
                "title": like.media_item.title,
                "media_type": like.media_item.media_type,
                "source_platform": like.source_platform,
                "liked_at": like.liked_at.isoformat() if like.liked_at else None,
                "imported_at": like.imported_at.isoformat(),
                "metadata": like.media_item.metadata_,
            }
        )

    # Recommendations
    result = await db.execute(
        select(Recommendation)
        .options(selectinload(Recommendation.media_item))
        .where(Recommendation.user_id == user.id)
    )
    recommendations = result.scalars().all()
    for rec in recommendations:
        export_data["recommendations"].append(
            {
                "title": rec.media_item.title,
                "media_type": rec.media_item.media_type,
                "score": rec.score,
                "reasoning": rec.reasoning,
                "generated_at": rec.generated_at.isoformat(),
                "dismissed": rec.dismissed,
                "saved": rec.saved,
            }
        )

    # Create JSON file
    json_content = json.dumps(export_data, indent=2)
    buffer = io.BytesIO(json_content.encode())

    return StreamingResponse(
        buffer,
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="user_data_export_{user.id}.json"'
        },
    )
