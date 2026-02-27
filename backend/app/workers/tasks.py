import asyncio
from uuid import UUID
from celery import shared_task
from sqlalchemy import select

from app.workers import celery_app
from app.core.database import AsyncSessionLocal
from app.models.platform import PlatformConnection
from app.services.platforms import get_platform


def run_async(coro):
    """Helper to run async code in sync context."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(bind=True, max_retries=3)
def sync_platform_task(self, connection_id: str):
    """
    Background task to sync a platform connection.

    Args:
        connection_id: UUID of the PlatformConnection to sync
    """
    return run_async(_sync_platform(self, connection_id))


async def _sync_platform(task, connection_id: str):
    async with AsyncSessionLocal() as db:
        # Get connection
        result = await db.execute(
            select(PlatformConnection).where(
                PlatformConnection.id == UUID(connection_id)
            )
        )
        connection = result.scalar_one_or_none()

        if not connection:
            return {"error": "Connection not found"}

        try:
            platform_service = get_platform(connection.platform)
            likes = await platform_service.sync_likes(connection, db)

            return {
                "status": "success",
                "platform": connection.platform,
                "items_synced": len(likes),
            }
        except Exception as e:
            # Retry on failure
            task.retry(exc=e, countdown=60 * (task.request.retries + 1))


@celery_app.task(bind=True, max_retries=3)
def sync_all_platforms_task(self, user_id: str):
    """
    Background task to sync all connected platforms for a user.

    Args:
        user_id: UUID of the user
    """
    return run_async(_sync_all_platforms(self, user_id))


async def _sync_all_platforms(task, user_id: str):
    async with AsyncSessionLocal() as db:
        # Get all connections for user
        result = await db.execute(
            select(PlatformConnection).where(
                PlatformConnection.user_id == UUID(user_id)
            )
        )
        connections = result.scalars().all()

        results = []
        for connection in connections:
            try:
                platform_service = get_platform(connection.platform)
                likes = await platform_service.sync_likes(connection, db)
                results.append(
                    {
                        "platform": connection.platform,
                        "status": "success",
                        "items_synced": len(likes),
                    }
                )
            except Exception as e:
                results.append(
                    {
                        "platform": connection.platform,
                        "status": "failed",
                        "error": str(e),
                    }
                )

        return results


@celery_app.task
def refresh_tokens_task():
    """
    Periodic task to refresh OAuth tokens that are about to expire.
    Should be scheduled to run every hour.
    """
    return run_async(_refresh_tokens())


async def _refresh_tokens():
    from datetime import datetime, timezone, timedelta

    async with AsyncSessionLocal() as db:
        # Get connections with tokens expiring in next 30 minutes
        threshold = datetime.now(timezone.utc) + timedelta(minutes=30)

        result = await db.execute(
            select(PlatformConnection).where(
                PlatformConnection.token_expires_at < threshold,
                PlatformConnection.refresh_token.isnot(None),
            )
        )
        connections = result.scalars().all()

        refreshed = 0
        for connection in connections:
            try:
                platform_service = get_platform(connection.platform)
                if await platform_service.refresh_token(connection, db):
                    refreshed += 1
            except Exception:
                pass

        return {"refreshed": refreshed, "total": len(connections)}


# Celery Beat schedule for periodic tasks
celery_app.conf.beat_schedule = {
    "refresh-tokens-every-hour": {
        "task": "app.workers.tasks.refresh_tokens_task",
        "schedule": 3600.0,  # Every hour
    },
}
