from pydantic import BaseModel
from datetime import datetime
from uuid import UUID
from typing import Optional, Literal


MediaType = Literal["movie", "song", "album", "tv_show", "book", "podcast", "game"]


class MediaItemResponse(BaseModel):
    id: UUID
    media_type: str
    title: str
    external_ids: dict
    metadata: dict
    created_at: datetime

    class Config:
        from_attributes = True


class UserLikeResponse(BaseModel):
    id: UUID
    media_item: MediaItemResponse
    source_platform: str
    liked_at: Optional[datetime]
    imported_at: datetime

    class Config:
        from_attributes = True


class LikesStatsResponse(BaseModel):
    total: int
    by_type: dict[str, int]
    by_platform: dict[str, int]


class LikesFilterParams(BaseModel):
    media_type: Optional[MediaType] = None
    platform: Optional[str] = None
    page: int = 1
    page_size: int = 50
