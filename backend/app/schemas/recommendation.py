from pydantic import BaseModel
from datetime import datetime
from uuid import UUID
from typing import Optional
from app.schemas.media import MediaItemResponse, MediaType


class RecommendationResponse(BaseModel):
    id: UUID
    media_item: MediaItemResponse
    score: Optional[float]
    reasoning: Optional[str]
    generated_at: datetime
    dismissed: bool
    saved: bool

    class Config:
        from_attributes = True


class RecommendationGenerateRequest(BaseModel):
    media_types: Optional[list[MediaType]] = None  # None means all types
    force_regenerate: bool = False


class RecommendationSessionResponse(BaseModel):
    id: UUID
    media_types: Optional[list[str]]
    created_at: datetime
    recommendation_count: int

    class Config:
        from_attributes = True


class ClaudeRecommendation(BaseModel):
    """Schema for parsing Claude's recommendation response."""

    title: str
    media_type: str
    reason: str
    score: float
    year: Optional[int] = None
    artist: Optional[str] = None  # for music
    director: Optional[str] = None  # for movies
    genre: Optional[list[str]] = None
