from pydantic import BaseModel
from datetime import datetime
from uuid import UUID
from typing import Optional, Literal


PlatformType = Literal["spotify", "imdb", "letterboxd", "lastfm", "goodreads"]
SyncStatus = Literal["pending", "syncing", "completed", "failed"]


class PlatformInfo(BaseModel):
    id: str
    name: str
    description: str
    auth_type: Literal["oauth", "scrape"]
    media_types: list[str]
    icon: str


class PlatformConnectionResponse(BaseModel):
    id: UUID
    platform: str
    external_user_id: Optional[str]
    last_sync_at: Optional[datetime]
    sync_status: str
    sync_error: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class PlatformConnectRequest(BaseModel):
    """For scrape-based platforms that need a profile URL."""

    profile_url: Optional[str] = None


class SyncStatusResponse(BaseModel):
    platform: str
    status: SyncStatus
    last_sync_at: Optional[datetime]
    items_synced: int = 0
    error: Optional[str] = None
