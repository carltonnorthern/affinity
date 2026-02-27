from fastapi import APIRouter
from app.api.routes import auth, platforms, likes, recommendations, users

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["authentication"])
api_router.include_router(platforms.router, prefix="/platforms", tags=["platforms"])
api_router.include_router(likes.router, prefix="/likes", tags=["likes"])
api_router.include_router(
    recommendations.router, prefix="/recommendations", tags=["recommendations"]
)
api_router.include_router(users.router, prefix="/me", tags=["users"])
