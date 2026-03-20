from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas import (
    UserRegister, LoginRequest, TokenResponse,
    RefreshRequest, MessageResponse, UserResponse
)
from app.services.user_service import UserService
from app.services.token_service import TokenService
from app.models import AuditLog, User
from app.core.dependencies import get_current_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


def get_client_ip(request: Request) -> str:
    """Получить IP-адрес клиента с учётом прокси (заголовок X-Forwarded-For)."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(data: UserRegister, request: Request, db: AsyncSession = Depends(get_db)):
    """Зарегистрировать новую учётную запись."""
    try:
        user = await UserService.create(db, data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    db.add(AuditLog(user_id=user.id, event="register", ip_address=get_client_ip(request)))
    return user


@router.post("/login", response_model=TokenResponse)
async def login(data: LoginRequest, request: Request, db: AsyncSession = Depends(get_db)):
    """Аутентификация по email и паролю. Возвращает access + refresh токены."""
    user = await UserService.authenticate(db, data.email, data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials or account inactive",
        )
    access_token, refresh_token = await TokenService.create_token_pair(db, user.id)
    db.add(AuditLog(user_id=user.id, event="login", ip_address=get_client_ip(request)))
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


@router.post("/refresh", response_model=TokenResponse)
async def refresh_tokens(data: RefreshRequest, db: AsyncSession = Depends(get_db)):
    """Обменять валидный refresh-токен на новую пару токенов (ротация)."""
    user_id = await TokenService.validate_refresh_token(db, data.refresh_token)
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )
    # Отзываем старый refresh-токен перед выдачей нового
    await TokenService.revoke_token(db, data.refresh_token)
    access_token, new_refresh = await TokenService.create_token_pair(db, user_id)
    return TokenResponse(access_token=access_token, refresh_token=new_refresh)


@router.post("/logout", response_model=MessageResponse)
async def logout(
    data: RefreshRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Выход из системы: отозвать указанный refresh-токен (текущая сессия)."""
    await TokenService.revoke_token(db, data.refresh_token)
    db.add(AuditLog(user_id=current_user.id, event="logout", ip_address=get_client_ip(request)))
    return MessageResponse(message="Successfully logged out")


@router.post("/logout-all", response_model=MessageResponse)
async def logout_all(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Выход со всех устройств: отозвать все refresh-токены пользователя."""
    await TokenService.revoke_all_user_tokens(db, current_user.id)
    db.add(AuditLog(user_id=current_user.id, event="logout_all", ip_address=get_client_ip(request)))
    return MessageResponse(message="Logged out from all devices")
