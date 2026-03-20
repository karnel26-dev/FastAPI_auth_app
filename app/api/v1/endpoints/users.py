from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas import UserResponse, UserUpdate, UserWithRoles, MessageResponse
from app.services.user_service import UserService
from app.models import User, AuditLog
from app.core.dependencies import get_current_user

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserWithRoles)
async def get_my_profile(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Получить профиль текущего пользователя вместе со списком его ролей."""
    role_names = await UserService.get_role_names(db, current_user)
    data = UserWithRoles(
        id=current_user.id,
        first_name=current_user.first_name,
        last_name=current_user.last_name,
        middle_name=current_user.middle_name,
        email=current_user.email,
        is_active=current_user.is_active,
        created_at=current_user.created_at,
        roles=role_names,
    )
    return data


@router.patch("/me", response_model=UserResponse)
async def update_my_profile(
    body: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Обновить профиль текущего пользователя."""
    try:
        user = await UserService.update(db, current_user, body)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return user


@router.delete("/me", response_model=MessageResponse)
async def delete_my_account(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Мягкое удаление аккаунта:
    - устанавливает is_active=False
    - отзывает все refresh-токены
    - при последующих запросах пользователь получит 401
    """
    await UserService.soft_delete(db, current_user)
    db.add(AuditLog(
        user_id=current_user.id,
        event="account_deleted",
        ip_address=request.client.host if request.client else None,
    ))
    return MessageResponse(message="Account deactivated successfully")
