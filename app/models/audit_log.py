import uuid
from datetime import datetime, timezone
from sqlalchemy import ForeignKey, String, Text, DateTime, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID

from app.db.session import Base


class AuditLog(Base):
    """Неизменяемая запись событий безопасности (вход, выход, регистрация и т.д.)."""
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_user_id", "user_id"),
        Index("ix_audit_logs_event",   "event"),
    )

    id:         Mapped[uuid.UUID]        = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id:    Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    event:      Mapped[str]              = mapped_column(String(100))   # "login", "logout", ...
    detail:     Mapped[str | None]       = mapped_column(Text, nullable=True)
    ip_address: Mapped[str | None]       = mapped_column(String(45), nullable=True)
    created_at: Mapped[datetime]         = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    user: Mapped["User | None"] = relationship("User", back_populates="audit_logs")
