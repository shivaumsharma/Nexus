from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.api.deps import get_current_user, require_role
from nexus.api.schemas.auth import RegisterRequest, TokenResponse, UpdateRoleRequest, UserResponse
from nexus.core.rbac import Role
from nexus.db.session import get_db
from nexus.models.user import UserORM
from nexus.repositories.user_repository import update_user_role
from nexus.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest, session: AsyncSession = Depends(get_db)
) -> UserORM:
    try:
        user = await auth_service.register_user(session, payload.username, payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    await session.commit()
    return user


@router.post("/login", response_model=TokenResponse)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(), session: AsyncSession = Depends(get_db)
) -> TokenResponse:
    user = await auth_service.authenticate_user(session, form_data.username, form_data.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password"
        )
    return TokenResponse(access_token=auth_service.issue_token_for_user(user))


@router.get("/me", response_model=UserResponse)
async def me(current_user: UserORM = Depends(get_current_user)) -> UserORM:
    return current_user


@router.patch(
    "/users/{username}/role",
    response_model=UserResponse,
    dependencies=[Depends(require_role(Role.ADMIN))],
)
async def update_role(
    username: str, payload: UpdateRoleRequest, session: AsyncSession = Depends(get_db)
) -> UserORM:
    try:
        user = await update_user_role(session, username, payload.role)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    await session.commit()
    return user
