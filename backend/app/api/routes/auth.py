from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, status, Response, Request
from fastapi.responses import RedirectResponse
from authlib.integrations.httpx_client import AsyncOAuth2Client
from sqlalchemy import select

from app.api.deps import Database
from app.core.config import settings
from app.core.security import create_access_token, create_refresh_token, verify_token
from app.models.user import User, AuthProvider
from app.schemas.user import TokenResponse, AuthCallbackResponse, UserResponse

router = APIRouter()

# OAuth configurations
GOOGLE_DISCOVERY_URL = "https://accounts.google.com/.well-known/openid-configuration"


@router.get("/google")
async def google_login():
    """Initiate Google OAuth flow."""
    if not settings.GOOGLE_CLIENT_ID:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Google OAuth not configured",
        )

    client = AsyncOAuth2Client(
        client_id=settings.GOOGLE_CLIENT_ID,
        client_secret=settings.GOOGLE_CLIENT_SECRET,
        redirect_uri=settings.GOOGLE_REDIRECT_URI,
        scope="openid email profile",
    )

    authorization_url = (
        "https://accounts.google.com/o/oauth2/v2/auth?"
        f"client_id={settings.GOOGLE_CLIENT_ID}&"
        f"redirect_uri={settings.GOOGLE_REDIRECT_URI}&"
        "response_type=code&"
        "scope=openid%20email%20profile&"
        "access_type=offline&"
        "prompt=consent"
    )

    return RedirectResponse(url=authorization_url)


@router.get("/google/callback")
async def google_callback(code: str, db: Database, response: Response):
    """Handle Google OAuth callback."""
    if not settings.GOOGLE_CLIENT_ID:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Google OAuth not configured",
        )

    client = AsyncOAuth2Client(
        client_id=settings.GOOGLE_CLIENT_ID,
        client_secret=settings.GOOGLE_CLIENT_SECRET,
        redirect_uri=settings.GOOGLE_REDIRECT_URI,
    )

    # Exchange code for tokens
    try:
        token = await client.fetch_token(
            url="https://oauth2.googleapis.com/token",
            code=code,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to exchange code: {str(e)}",
        )

    # Get user info
    async with AsyncOAuth2Client(token=token) as authed_client:
        resp = await authed_client.get("https://www.googleapis.com/oauth2/v3/userinfo")
        user_info = resp.json()

    google_id = user_info["sub"]
    email = user_info.get("email")
    name = user_info.get("name")
    picture = user_info.get("picture")

    # Find or create user
    result = await db.execute(
        select(AuthProvider).where(
            AuthProvider.provider == "google",
            AuthProvider.provider_user_id == google_id,
        )
    )
    auth_provider = result.scalar_one_or_none()

    if auth_provider:
        # Existing user - update last login
        user = auth_provider.user
        user.last_login = datetime.now(timezone.utc)
    else:
        # Check if email already exists
        result = await db.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()

        if user:
            # Link Google to existing account
            auth_provider = AuthProvider(
                user_id=user.id,
                provider="google",
                provider_user_id=google_id,
            )
            db.add(auth_provider)
        else:
            # Create new user
            user = User(
                email=email,
                display_name=name,
                avatar_url=picture,
            )
            db.add(user)
            await db.flush()

            auth_provider = AuthProvider(
                user_id=user.id,
                provider="google",
                provider_user_id=google_id,
            )
            db.add(auth_provider)

    await db.commit()
    await db.refresh(user)

    # Create JWT tokens
    access_token = create_access_token(data={"sub": str(user.id), "email": user.email})
    refresh_token = create_refresh_token(data={"sub": str(user.id)})

    # Set refresh token as httpOnly cookie
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
    )

    # Redirect to frontend with access token
    redirect_url = f"{settings.FRONTEND_URL}/auth/callback?token={access_token}"
    return RedirectResponse(url=redirect_url)


@router.post("/apple")
async def apple_login():
    """Initiate Apple OAuth flow."""
    if not settings.APPLE_CLIENT_ID:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Apple OAuth not configured",
        )

    authorization_url = (
        "https://appleid.apple.com/auth/authorize?"
        f"client_id={settings.APPLE_CLIENT_ID}&"
        f"redirect_uri={settings.APPLE_REDIRECT_URI}&"
        "response_type=code%20id_token&"
        "scope=name%20email&"
        "response_mode=form_post"
    )

    return RedirectResponse(url=authorization_url)


@router.post("/apple/callback")
async def apple_callback(request: Request, db: Database, response: Response):
    """Handle Apple OAuth callback."""
    form_data = await request.form()
    code = form_data.get("code")
    id_token = form_data.get("id_token")

    if not code:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing authorization code",
        )

    # For Apple, the id_token contains user info
    # In production, verify the token signature
    # This is a simplified implementation

    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Apple sign-in implementation pending",
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(request: Request, db: Database):
    """Refresh access token using refresh token from cookie."""
    refresh_token = request.cookies.get("refresh_token")

    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token not found",
        )

    payload = verify_token(refresh_token, token_type="refresh")
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    user_id = payload.get("sub")
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    access_token = create_access_token(data={"sub": str(user.id), "email": user.email})

    return TokenResponse(
        access_token=access_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.post("/logout")
async def logout(response: Response):
    """Invalidate session by clearing refresh token cookie."""
    response.delete_cookie(key="refresh_token")
    return {"message": "Logged out successfully"}
