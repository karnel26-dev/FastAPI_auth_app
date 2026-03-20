import uuid
from sqlalchemy import Text, ForeignKey, UniqueConstraint, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID

from app.db.session import Base
from app.models.enums import ActionEnum


class Permission(Base):
    """
    Атомарное право: конкретное действие на конкретный тип ресурса.
    Пример: action=READ, resource=document -> кодовое имя 'read:document'
    """
    __tablename__ = "permissions"
    __table_args__ = (
        UniqueConstraint("action", "resource_id", name="uq_permission_action_resource"),
    )

    id:          Mapped[uuid.UUID]  = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    action:      Mapped[ActionEnum] = mapped_column(SAEnum(ActionEnum, name="action_enum"))
    resource_id: Mapped[uuid.UUID]  = mapped_column(ForeignKey("resources.id", ondelete="CASCADE"))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    resource: Mapped["Resource"] = relationship("Resource", back_populates="permissions")

    role_permissions: Mapped[list["RolePermission"]] = relationship(
        "RolePermission", back_populates="permission", cascade="all, delete-orphan"
    )
    user_permissions: Mapped[list["UserPermission"]] = relationship(
        "UserPermission", back_populates="permission", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Permission {self.action}:{self.resource_id}>"
