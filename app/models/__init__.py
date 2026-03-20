"""
Реэкспорт всех моделей и перечислений.

Порядок импорта важен: SQLAlchemy разрешает строковые ссылки в relationship
во время конфигурации маппера, поэтому все классы должны быть зарегистрированы
в одном реестре до первого запроса. Импорт этого пакета гарантирует это.

Использование:
    from app.models import User, Role, Permission, ActionEnum, ...
"""

# 1. Чистые перечисления — без зависимостей от БД
from app.models.enums import ActionEnum, PermissionEffect

# 2. Базовые сущности (нет FK-зависимостей друг от друга)
from app.models.user import User
from app.models.resource import Resource

# 3. Permission зависит от Resource (FK) и ActionEnum
from app.models.permission import Permission

# 4. Role — независима от User/Permission на уровне колонок
from app.models.role import Role

# 5. Таблицы связей — зависят от всех вышеперечисленных
from app.models.user_role import UserRole
from app.models.role_permission import RolePermission
from app.models.user_permission import UserPermission

# 6. Токены сессии
from app.models.refresh_token import RefreshToken

# 7. Журнал аудита
from app.models.audit_log import AuditLog

__all__ = [
    "ActionEnum",
    "PermissionEffect",
    "User",
    "Resource",
    "Permission",
    "Role",
    "UserRole",
    "RolePermission",
    "UserPermission",
    "RefreshToken",
    "AuditLog",
]
