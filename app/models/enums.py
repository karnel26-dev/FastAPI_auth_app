import enum


class ActionEnum(str, enum.Enum):
    CREATE = "create"
    READ   = "read"
    UPDATE = "update"
    DELETE = "delete"
    MANAGE = "manage"   # маска: предоставляет все действия на ресурс


class PermissionEffect(str, enum.Enum):
    ALLOW = "allow"
    DENY  = "deny"      # явный запрет всегда приоритетнее разрешения
