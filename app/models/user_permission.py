import uuid
from sqlalchemy import ForeignKey, UniqueConstraint, Text, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID

from app.db.session import Base
from app.models.enums import PermissionEffect


class UserPermission(Base):
    """
    Прямое переопределение разрешения для конкретного пользователя.

    effect=ALLOW -> явное разрешение (дополняет права из ролей)
    effect=DENY  -> явный запрет, перекрывает любое разрешение из роли
    """
    __tablename__ = "user_permissions"
    __table_args__ = (
        UniqueConstraint("user_id", "permission_id", name="uq_user_permission"),
    )

    id:            Mapped[uuid.UUID]        = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id:       Mapped[uuid.UUID]        = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    permission_id: Mapped[uuid.UUID]        = mapped_column(ForeignKey("permissions.id", ondelete="CASCADE"))
    effect:        Mapped[PermissionEffect] = mapped_column(
        SAEnum(PermissionEffect, name="permission_effect_enum"),
        default=PermissionEffect.ALLOW,
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    user:       Mapped["User"]       = relationship("User", back_populates="direct_permissions")
    permission: Mapped["Permission"] = relationship("Permission", back_populates="user_permissions")
