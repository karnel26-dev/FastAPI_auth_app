# Auth & Authorization Service

Кастомная система аутентификации и авторизации на стеке **Python · FastAPI · PostgreSQL**.

---

## Содержание

1. [Архитектура системы прав доступа](#архитектура-системы-прав-доступа)
2. [Схема базы данных](#схема-базы-данных)
3. [Алгоритм разрешения прав](#алгоритм-разрешения-прав)
4. [Тестовые данные](#тестовые-данные)
5. [Быстрый старт](#быстрый-старт)
6. [Структура проекта](#структура-проекта)
7. [API Reference](#api-reference)

---

## Архитектура системы прав доступа

Система реализует **RBAC (Role-Based Access Control)** с поддержкой **прямых переопределений** разрешений на уровне пользователя.

### Ключевые концепции

| Сущность | Назначение |
|---|---|
| **User** | Учётная запись пользователя |
| **Resource** | Тип защищённого ресурса (`document`, `project`, `report`, `user_account`) |
| **Action** | Операция: `create`, `read`, `update`, `delete`, `manage` |
| **Permission** | Пара (action, resource) — конкретное право, например `read:document` |
| **Role** | Именованный набор Permission. Например, роль `manager` включает `create:document`, `read:document`, `update:document` |
| **UserRole** | M2M: пользователь ↔ роль |
| **RolePermission** | M2M: роль ↔ разрешение |
| **UserPermission** | Прямое разрешение / запрет для конкретного пользователя (override) |

### Специальное действие `manage`

Если у пользователя есть разрешение `manage:<resource>` (через роль или напрямую), это автоматически означает наличие любого действия на этом ресурсе (`create`, `read`, `update`, `delete`). Это позволяет не перечислять все CRUD-права для привилегированных ролей.

### Два эффекта в `UserPermission`

- **`allow`** — явно разрешает действие (дополняет права из ролей)
- **`deny`** — явно запрещает (имеет приоритет над любым `allow`, в том числе из ролей)

Явный `deny` всегда побеждает.

---

## Схема базы данных

```
┌─────────────────────────────────────────────────────────┐
│  users                                                  │
│  id            UUID PK                                  │
│  first_name    VARCHAR(100)                             │
│  last_name     VARCHAR(100)                             │
│  middle_name   VARCHAR(100) nullable                    │
│  email         VARCHAR(255) UNIQUE NOT NULL             │
│  hashed_password VARCHAR(255)                           │
│  is_active     BOOLEAN DEFAULT true                     │
│  created_at    TIMESTAMPTZ                              │
│  updated_at    TIMESTAMPTZ                              │
└──────────────┬──────────────────────────┬──────────────┘
               │ 1:M                      │ 1:M
        ┌──────▼──────┐           ┌───────▼────────┐
        │  user_roles │           │user_permissions│
        │  user_id FK │           │  user_id    FK │
        │  role_id FK │           │  permission_id │
        │  assigned_at│           │  effect        │
        └──────┬──────┘           │  reason        │
               │ M:1              └───────┬────────┘
        ┌──────▼──────┐                  │ M:1
        │    roles    │           ┌───────▼──────────┐
        │  id  UUID PK│           │   permissions    │
        │  name       │           │  id      UUID PK │
        │  description│           │  action  ENUM    │
        │  is_system  │           │  resource_id  FK │
        └──────┬──────┘           │  description     │
               │ 1:M              └───────┬──────────┘
        ┌──────▼─────────┐               │ M:1
        │role_permissions│        ┌───────▼──────────┐
        │  role_id    FK │        │    resources     │
        │  permission_id │        │  id      UUID PK │
        └────────────────┘        │  name            │
                                  │  description     │
                                  └──────────────────┘

┌──────────────────────────────────────┐
│  refresh_tokens                      │
│  id          UUID PK                 │
│  user_id     UUID FK → users         │
│  token_hash  VARCHAR(255) UNIQUE     │
│  created_at  TIMESTAMPTZ             │
│  expires_at  TIMESTAMPTZ             │
│  revoked     BOOLEAN DEFAULT false   │
│  revoked_at  TIMESTAMPTZ nullable    │
└──────────────────────────────────────┘

┌──────────────────────────────────────┐
│  audit_logs                          │
│  id          UUID PK                 │
│  user_id     UUID FK → users NULL    │
│  event       VARCHAR(100)            │
│  detail      TEXT nullable           │
│  ip_address  VARCHAR(45)             │
│  created_at  TIMESTAMPTZ             │
└──────────────────────────────────────┘
```

### Описание таблиц

**`users`** — учётные записи. Удаление мягкое: `is_active = false`. Пользователь с `is_active = false` не может аутентифицироваться.

**`resources`** — справочник типов ресурсов. Каждая строка — «класс» бизнес-объектов: `document`, `project`, `report`, `user_account`.

**`permissions`** — атомарные права: комбинация `action × resource`. Уникальный составной индекс исключает дублирование. Служит точкой привязки для ролей и прямых назначений.

**`roles`** — именованный профиль прав. Флаг `is_system` защищает системные роли от удаления через API.

**`user_roles`** — M2M пользователь ↔ роль. Один пользователь может иметь несколько ролей.

**`role_permissions`** — M2M роль ↔ разрешение. Задаёт набор прав каждой роли.

**`user_permissions`** — **ключевая таблица переопределений**. Позволяет явно разрешить (`allow`) или запретить (`deny`) конкретный permission для конкретного пользователя, независимо от его ролей. Поле `reason` позволяет задокументировать причину.

**`refresh_tokens`** — серверное хранилище refresh-токенов (SHA-256 хэш). Поддерживает отзыв одного токена (logout) или всех сразу (logout-all). При обновлении токен ротируется.

**`audit_logs`** — неизменяемый журнал событий: `register`, `login`, `logout`, `logout_all`, `account_deleted`. Хранит IP и ссылку на пользователя.

---

## Алгоритм разрешения прав

```
has_permission(user, action, resource_name):

  1. Собрать все permission_id из ролей пользователя
       → role_allowed_ids

  2. Собрать прямые UserPermission для пользователя:
       effect=DENY  → denied_ids
       effect=ALLOW → direct_allowed_ids

  3. allowed_ids = (role_allowed_ids ∪ direct_allowed_ids) \ denied_ids

  4. Найти target_perm_id  = id для (action, resource_name)
     Найти manage_perm_id  = id для (MANAGE, resource_name)

  5. Если target_perm_id ∈ denied_ids  → DENIED  ← deny всегда первый
     Если manage_perm_id ∈ denied_ids  → DENIED

  6. Если target_perm_id ∈ allowed_ids → ALLOWED
     Если manage_perm_id ∈ allowed_ids → ALLOWED  ← manage = wildcard

  7. Иначе → DENIED
```

Явный `deny` проверяется первым и не может быть перекрыт никаким `allow`.

---

## Тестовые данные

После запуска `python -m app.db.seed`:

| Email | Пароль | Роль | Особенности |
|---|---|---|---|
| `admin@example.com` | `Admin1234!` | admin | `manage` на все ресурсы |
| `manager@example.com` | `Manager123!` | manager | CRUD на document/project/report, read на user_account |
| `viewer@example.com` | `Viewer123!` | viewer | только `read` на все ресурсы |
| `bob@example.com` | `Bob12345!` | viewer | read-only + **явный DENY** на `delete:document` |

### Матрица прав

| Действие | admin | manager | viewer | bob |
|---|:---:|:---:|:---:|:---:|
| `read:document` | ✅ | ✅ | ✅ | ✅ |
| `create:document` | ✅ | ✅ | ❌ | ❌ |
| `update:document` | ✅ | ✅ | ❌ | ❌ |
| `delete:document` | ✅ | ❌ | ❌ | ❌ (DENY) |
| `read:project` | ✅ | ✅ | ✅ | ✅ |
| `create:project` | ✅ | ✅ | ❌ | ❌ |
| `delete:project` | ✅ | ❌ | ❌ | ❌ |
| `read:report` | ✅ | ✅ | ✅ | ✅ |
| `create:report` | ✅ | ✅ | ❌ | ❌ |
| `read:user_account` | ✅ | ✅ | ❌ | ❌ |

---

## Быстрый старт

### Docker Compose (рекомендуется)

В проекте есть **два Dockerfile** под разные условия сборки:

| Файл | Менеджер пакетов | Когда использовать |
|---|---|---|
| `Dockerfile` | **venv** + `requirements.txt` | По умолчанию. Работает везде, не требует доступа к внешним ресурсам |
| `Dockerfile.poetry` | **Poetry** | Если Poetry доступен (нет ограничений по сети) |

По умолчанию `docker-compose.yml` использует `Dockerfile` (venv):

```bash
cd auth_app
docker-compose up --build
# Приложение: http://localhost:8000
# Swagger UI:  http://localhost:8000/docs
```

Чтобы собрать через Poetry — изменить одну строку в `docker-compose.yml`:

```yaml
app:
  build:
    context: .
    dockerfile: Dockerfile.poetry   # ← заменить Dockerfile на Dockerfile.poetry
```

Или собрать образ напрямую без docker-compose:

```bash
# через venv (по умолчанию)
docker build -t auth-service .

# через Poetry
docker build -f Dockerfile.poetry -t auth-service .
```

При старте контейнер автоматически применяет миграции Alembic, запускает сидер и стартует uvicorn.

> **Важно:** при изменении зависимостей в `pyproject.toml` нужно пересгенерировать
> `requirements.txt` (используется в `Dockerfile`):
> ```bash
> poetry export --only main --without-hashes -f requirements.txt -o requirements.txt
> ```

### Локально

```bash
# Установить Poetry (если ещё не установлен)
curl -sSL https://install.python-poetry.org | python3 -

# Установить зависимости (Poetry создаст venv автоматически)
cd auth_app
poetry install

cp .env.example .env           # указать DATABASE_URL и SECRET_KEY

poetry run alembic upgrade head      # применить миграции
poetry run python -m app.db.seed     # заполнить тестовыми данными
poetry run uvicorn app.main:app --reload  # запустить сервер
```

Для запуска команд без префикса `poetry run` можно активировать виртуальное окружение напрямую:

```bash
poetry shell        # активировать venv
alembic upgrade head
python -m app.db.seed
uvicorn app.main:app --reload
```

---

## Структура проекта

```
auth_app/
├── app/
│   ├── api/v1/
│   │   ├── endpoints/
│   │   │   ├── auth.py         # POST /auth/register|login|logout|refresh
│   │   │   ├── users.py        # GET|PATCH|DELETE /users/me
│   │   │   ├── admin.py        # /admin/* — управление RBAC (только admin)
│   │   │   └── business.py     # Mock бизнес-ресурсы с проверкой прав
│   │   └── router.py
│   ├── core/
│   │   ├── config.py           # Pydantic Settings
│   │   ├── security.py         # JWT + bcrypt
│   │   └── dependencies.py     # get_current_user, require_permission, require_admin
│   ├── db/
│   │   ├── session.py          # AsyncEngine, AsyncSession, Base
│   │   └── seed.py             # Тестовые данные
│   ├── models/                 # SQLAlchemy ORM — один файл на сущность
│   │   ├── __init__.py         # Re-export всех моделей
│   │   ├── enums.py            # ActionEnum, PermissionEffect
│   │   ├── user.py
│   │   ├── resource.py
│   │   ├── permission.py
│   │   ├── role.py
│   │   ├── user_role.py        # M2M User ↔ Role
│   │   ├── role_permission.py  # M2M Role ↔ Permission
│   │   ├── user_permission.py  # Прямые overrides (allow/deny)
│   │   ├── refresh_token.py
│   │   └── audit_log.py
│   ├── schemas/                # Pydantic — один файл на сущность
│   │   ├── __init__.py         # Re-export всех схем
│   │   ├── user.py             # UserRegister, UserUpdate, UserResponse, UserWithRoles
│   │   ├── token.py            # LoginRequest, TokenResponse, RefreshRequest
│   │   ├── resource.py         # ResourceCreate, ResourceResponse
│   │   ├── permission.py       # PermissionCreate, PermissionResponse
│   │   ├── role.py             # RoleCreate, RoleResponse, RoleWithPermissions
│   │   ├── assignment.py       # AssignRoleToUser, AssignPermissionToRole, AssignDirectPermission
│   │   └── common.py           # MessageResponse, ErrorResponse
│   ├── services/
│   │   ├── user_service.py         # CRUD пользователей, мягкое удаление
│   │   ├── token_service.py        # Refresh-токены: создание, ротация, отзыв
│   │   └── authorization_service.py # Движок RBAC + deny-overrides
│   └── main.py                 # FastAPI app factory
├── alembic/
│   ├── env.py
│   └── versions/
├── alembic.ini
├── docker-compose.yml
├── Dockerfile
├── pyproject.toml
├── poetry.lock
└── README.md
```

---

## API Reference

Интерактивная документация — `/docs` (Swagger UI).

### Аутентификация

| Метод | Путь | Описание |
|---|---|---|
| POST | `/api/v1/auth/register` | Регистрация |
| POST | `/api/v1/auth/login` | Вход → `access_token` + `refresh_token` |
| POST | `/api/v1/auth/refresh` | Обновление токенов (ротация) |
| POST | `/api/v1/auth/logout` | Выход (отзыв refresh-токена) |
| POST | `/api/v1/auth/logout-all` | Выход со всех устройств |

### Профиль

| Метод | Путь | Описание |
|---|---|---|
| GET | `/api/v1/users/me` | Профиль + роли |
| PATCH | `/api/v1/users/me` | Обновить профиль |
| DELETE | `/api/v1/users/me` | Мягкое удаление аккаунта |

### Администрирование (роль `admin`)

| Метод | Путь | Описание |
|---|---|---|
| GET | `/api/v1/admin/users` | Все пользователи |
| GET/POST | `/api/v1/admin/roles` | Список / создать роль |
| DELETE | `/api/v1/admin/roles/{id}` | Удалить роль |
| GET/POST | `/api/v1/admin/resources` | Список / создать ресурс |
| GET/POST | `/api/v1/admin/permissions` | Список / создать разрешение |
| POST | `/api/v1/admin/roles/{role_id}/permissions/{perm_id}` | Назначить permission роли |
| DELETE | `/api/v1/admin/roles/{role_id}/permissions/{perm_id}` | Снять permission с роли |
| POST | `/api/v1/admin/users/{user_id}/roles/{role_id}` | Назначить роль пользователю |
| DELETE | `/api/v1/admin/users/{user_id}/roles/{role_id}` | Снять роль |
| POST | `/api/v1/admin/users/{user_id}/permissions` | Прямой override (allow/deny) |
| DELETE | `/api/v1/admin/users/{user_id}/permissions/{perm_id}` | Удалить override |

### Бизнес-ресурсы (mock)

| Метод | Путь | Требуемое право |
|---|---|---|
| GET | `/api/v1/business/documents` | `read:document` |
| POST | `/api/v1/business/documents` | `create:document` |
| PUT | `/api/v1/business/documents/{id}` | `update:document` |
| DELETE | `/api/v1/business/documents/{id}` | `delete:document` |
| GET | `/api/v1/business/projects` | `read:project` |
| POST | `/api/v1/business/projects` | `create:project` |
| DELETE | `/api/v1/business/projects/{id}` | `delete:project` |
| GET | `/api/v1/business/reports` | `read:report` |
| POST | `/api/v1/business/reports` | `create:report` |

### HTTP-коды

| Код | Ситуация |
|---|---|
| 200 / 201 | Успех |
| 400 | Невалидные данные (email занят, пароли не совпадают и т.д.) |
| 401 | Токен отсутствует, невалидный или истёк |
| 403 | Пользователь определён, но права недостаточны |
| 404 | Объект не найден |
| 500 | Внутренняя ошибка сервера |

---

## Тестирование

Тесты используют SQLite (файловая БД `/tmp/pytest_auth_test.db`) — PostgreSQL для их запуска не нужен.

```bash
# Установить зависимости (включая dev-группу)
poetry install

# Запустить все тесты
poetry run pytest tests/ -v

# Запустить конкретный модуль
poetry run pytest tests/test_auth.py -v
poetry run pytest tests/test_authorization.py -v

# С покрытием
poetry run pytest tests/ --cov=app --cov-report=term-missing
```

### Структура тестов

| Файл | Что тестирует | Тестов |
|---|---|---|
| `tests/test_auth.py` | register, login, refresh, logout, logout-all | 14 |
| `tests/test_users.py` | GET/PATCH/DELETE /users/me, soft-delete | 9 |
| `tests/test_authorization.py` | RBAC-движок: роли, MANAGE-wildcard, deny-overrides | 14 |
| `tests/test_business.py` | Бизнес-эндпоинты: 401/403 по правам доступа | 15 |
| `tests/test_admin.py` | Управление ролями, ресурсами, правами (admin) | 11 |

**Итого: 66 тестов, все зелёные.**

---

## Инструменты разработки

### pre-commit

```bash
# Установить хуки
poetry run pre-commit install

# Запустить вручную на всех файлах
poetry run pre-commit run --all-files
```

Настроен в `.pre-commit-config.yaml`:
- **ruff** — линтер + форматтер (заменяет black + flake8 + isort)
- **mypy** — статическая типизация
- **pre-commit-hooks** — trailing whitespace, YAML/TOML syntax, no-commit-to-main

### Ruff

```bash
# Проверить
poetry run ruff check app/

# Исправить автоматически
poetry run ruff check --fix app/

# Форматировать
poetry run ruff format app/
```

### Mypy

```bash
poetry run mypy app/
```
