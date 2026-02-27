import uuid
from datetime import datetime, timezone
from sqlalchemy import String, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from app.core.database import Base


class PlatformConnection(Base):
    __tablename__ = "platform_connections"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    platform: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # 'spotify', 'imdb', 'letterboxd'
    access_token: Mapped[str] = mapped_column(
        Text, nullable=True
    )  # encrypted, nullable for scraped platforms
    refresh_token: Mapped[str] = mapped_column(Text, nullable=True)  # encrypted
    token_expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    external_user_id: Mapped[str] = mapped_column(
        String(255), nullable=True
    )  # profile URL or user ID
    last_sync_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    sync_status: Mapped[str] = mapped_column(
        String(20), default="pending"
    )  # 'pending', 'syncing', 'completed', 'failed'
    sync_error: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="platform_connections")
