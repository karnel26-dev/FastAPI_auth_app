import uuid
from datetime import datetime, timezone
from sqlalchemy import ForeignKey, Boolean, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID

from app.db.session import Base


class RefreshToken(Base):
    """
    Серверное хранилище refresh-токенов.
    Хранится SHA-256 хэш токена, а не сам токен.
    Поддерживает отзыв одного токена (logout) и всех сразу (logout-all).
    Токен ротируется при каждом вызове /auth/refresh.
    """
    __tablename__ = "refresh_tokens"

    id:         Mapped[uuid.UUID]        = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id:    Mapped[uuid.UUID]        = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    token_hash: Mapped[str]              = mapped_column(String(255), unique=True, index=True)
    created_at: Mapped[datetime]         = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    expires_at: Mapped[datetime]         = mapped_column(DateTime(timezone=True))
    revoked:    Mapped[bool]             = mapped_column(Boolean, default=False)
    revoked_at: Mapped[datetime | None]  = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship("User", back_populates="refresh_tokens")
