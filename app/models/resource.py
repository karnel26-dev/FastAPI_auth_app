import uuid
from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID

from app.db.session import Base


class Resource(Base):
    """
    Тип защищённого ресурса в бизнес-домене.
    Примеры: 'document', 'project', 'report', 'user_account'
    """
    __tablename__ = "resources"

    id:          Mapped[uuid.UUID]  = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name:        Mapped[str]        = mapped_column(String(100), unique=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    permissions: Mapped[list["Permission"]] = relationship(
        "Permission", back_populates="resource"
    )

    def __repr__(self) -> str:
        return f"<Resource {self.name}>"
