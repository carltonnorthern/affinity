from uuid import UUID
from fastapi import APIRouter, HTTPException, status

from app.api.deps import Database, CurrentUser
from app.schemas.recommendation import (
    RecommendationResponse,
    RecommendationGenerateRequest,
)
from app.services.recommendations import recommendation_service

router = APIRouter()


@router.post("/generate", response_model=list[RecommendationResponse])
async def generate_recommendations(
    request: RecommendationGenerateRequest,
    user: CurrentUser,
    db: Database,
):
    """Generate new recommendations using Claude AI."""
    recommendations = await recommendation_service.generate_recommendations(
        db=db,
        user_id=user.id,
        media_types=request.media_types,
        force_regenerate=request.force_regenerate,
    )

    return [
        RecommendationResponse(
            id=rec.id,
            media_item={
                "id": rec.media_item.id,
                "media_type": rec.media_item.media_type,
                "title": rec.media_item.title,
                "external_ids": rec.media_item.external_ids,
                "metadata": rec.media_item.metadata_,
                "created_at": rec.media_item.created_at,
            },
            score=rec.score,
            reasoning=rec.reasoning,
            generated_at=rec.generated_at,
            dismissed=rec.dismissed,
            saved=rec.saved,
        )
        for rec in recommendations
    ]


@router.get("", response_model=list[RecommendationResponse])
async def get_recommendations(user: CurrentUser, db: Database):
    """Get user's current recommendations."""
    recommendations = await recommendation_service.get_recommendations(
        db=db,
        user_id=user.id,
    )

    return [
        RecommendationResponse(
            id=rec.id,
            media_item={
                "id": rec.media_item.id,
                "media_type": rec.media_item.media_type,
                "title": rec.media_item.title,
                "external_ids": rec.media_item.external_ids,
                "metadata": rec.media_item.metadata_,
                "created_at": rec.media_item.created_at,
            },
            score=rec.score,
            reasoning=rec.reasoning,
            generated_at=rec.generated_at,
            dismissed=rec.dismissed,
            saved=rec.saved,
        )
        for rec in recommendations
    ]


@router.post("/{recommendation_id}/dismiss")
async def dismiss_recommendation(
    recommendation_id: UUID,
    user: CurrentUser,
    db: Database,
):
    """Mark a recommendation as not interested."""
    success = await recommendation_service.dismiss_recommendation(
        db=db,
        user_id=user.id,
        recommendation_id=recommendation_id,
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recommendation not found",
        )

    return {"message": "Recommendation dismissed"}


@router.post("/{recommendation_id}/save")
async def save_recommendation(
    recommendation_id: UUID,
    user: CurrentUser,
    db: Database,
):
    """Save a recommendation for later."""
    success = await recommendation_service.save_recommendation(
        db=db,
        user_id=user.id,
        recommendation_id=recommendation_id,
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recommendation not found",
        )

    return {"message": "Recommendation saved"}
