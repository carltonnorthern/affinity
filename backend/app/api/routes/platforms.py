from uuid import UUID
from fastapi import APIRouter, HTTPException, status, Query
from fastapi.responses import RedirectResponse
from sqlalchemy import select

from app.api.deps import Database, CurrentUser
from app.core.config import settings
from app.models.platform import PlatformConnection
from app.schemas.platform import (
    PlatformInfo,
    PlatformConnectionResponse,
    PlatformConnectRequest,
    SyncStatusResponse,
)
from app.services.platforms import PLATFORM_INFO, get_platform

router = APIRouter()


@router.get("", response_model=list[PlatformInfo])
async def list_platforms():
    """List all available platforms for connection."""
    return PLATFORM_INFO


@router.get("/connected", response_model=list[PlatformConnectionResponse])
async def list_connected_platforms(user: CurrentUser, db: Database):
    """List user's connected platforms."""
    result = await db.execute(
        select(PlatformConnection).where(PlatformConnection.user_id == user.id)
    )
    connections = result.scalars().all()
    return connections


@router.get("/{platform}/connect")
async def connect_platform(
    platform: str,
    user: CurrentUser,
    db: Database,
    profile_url: str = Query(None, description="Profile URL for scrape-based platforms"),
):
    """
    Initiate platform connection.

    For OAuth platforms (spotify): Redirects to OAuth flow.
    For scrape platforms (imdb, letterboxd): Provide profile_url query param.
    """
    try:
        platform_service = get_platform(platform)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown platform: {platform}",
        )

    if platform_service.auth_type == "oauth":
        # OAuth flow
        state = str(user.id)  # Use user ID as state for callback
        auth_url = await platform_service.get_auth_url(state)
        return RedirectResponse(url=auth_url)
    else:
        # Scrape flow
        if not profile_url:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="profile_url is required for this platform",
            )

        try:
            connection = await platform_service.connect_with_profile(
                profile_url, db, user.id
            )
            return PlatformConnectionResponse.model_validate(connection)
        except ValueError as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(e),
            )


@router.get("/{platform}/callback")
async def platform_oauth_callback(
    platform: str,
    code: str,
    state: str,
    db: Database,
):
    """Handle OAuth callback from platforms."""
    try:
        platform_service = get_platform(platform)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown platform: {platform}",
        )

    if platform_service.auth_type != "oauth":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This platform does not use OAuth",
        )

    try:
        user_id = UUID(state)
        connection = await platform_service.handle_callback(code, db, user_id)

        # Redirect to frontend with success
        return RedirectResponse(
            url=f"{settings.FRONTEND_URL}/platforms?connected={platform}"
        )
    except Exception as e:
        return RedirectResponse(
            url=f"{settings.FRONTEND_URL}/platforms?error={str(e)}"
        )


@router.post("/{platform}/sync", response_model=SyncStatusResponse)
async def sync_platform(platform: str, user: CurrentUser, db: Database):
    """Trigger a sync for the specified platform."""
    # Get connection
    result = await db.execute(
        select(PlatformConnection).where(
            PlatformConnection.user_id == user.id,
            PlatformConnection.platform == platform,
        )
    )
    connection = result.scalar_one_or_none()

    if not connection:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No connection found for platform: {platform}",
        )

    try:
        platform_service = get_platform(platform)
        likes = await platform_service.sync_likes(connection, db)

        return SyncStatusResponse(
            platform=platform,
            status=connection.sync_status,
            last_sync_at=connection.last_sync_at,
            items_synced=len(likes),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Sync failed: {str(e)}",
        )


@router.delete("/{platform}")
async def disconnect_platform(platform: str, user: CurrentUser, db: Database):
    """Disconnect a platform."""
    result = await db.execute(
        select(PlatformConnection).where(
            PlatformConnection.user_id == user.id,
            PlatformConnection.platform == platform,
        )
    )
    connection = result.scalar_one_or_none()

    if not connection:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No connection found for platform: {platform}",
        )

    await db.delete(connection)
    await db.commit()

    return {"message": f"Disconnected from {platform}"}
