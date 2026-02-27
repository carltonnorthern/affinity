import uuid
from datetime import datetime, timezone
from sqlalchemy import String, DateTime, ForeignKey, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.core.database import Base


class MediaItem(Base):
    __tablename__ = "media_items"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    media_type: Mapped[str] = mapped_column(
        String(20), nullable=False
    )  # 'movie', 'song', 'album', 'tv_show', 'book', 'podcast', 'game'
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    external_ids: Mapped[dict] = mapped_column(
        JSONB, default=dict
    )  # {'imdb': 'tt1234567', 'spotify': '...'}
    metadata_: Mapped[dict] = mapped_column(
        "metadata", JSONB, default=dict
    )  # year, artist, genre, etc.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    likes: Mapped[list["UserLike"]] = relationship(back_populates="media_item")
    recommendations: Mapped[list["Recommendation"]] = relationship(
        "Recommendation", back_populates="media_item"
    )


class UserLike(Base):
    __tablename__ = "user_likes"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    media_item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("media_items.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_platform: Mapped[str] = mapped_column(String(50), nullable=False)
    liked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=True
    )  # when they liked it on the platform
    imported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="likes")
    media_item: Mapped["MediaItem"] = relationship(back_populates="likes")

    __table_args__ = (
        UniqueConstraint(
            "user_id", "media_item_id", "source_platform", name="uq_user_media_platform"
        ),
    )
