"""
deps.py

FastAPI dependency injection: current-user resolution from a JWT bearer
token, and a require_role(...) dependency factory that composes it with
the framework-free Role hierarchy in core.rbac.
"""

from __future__ import annotations

from collections.abc import Callable, Coroutine
from typing import Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.core.rbac import Role, role_at_least
from nexus.core.security import decode_access_token
from nexus.db.session import get_db
from nexus.models.user import UserORM
from nexus.repositories.user_repository import get_user_by_username

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")


async def get_current_user(
    token: str = Depends(oauth2_scheme), session: AsyncSession = Depends(get_db)
) -> UserORM:
    try:
        payload = decode_access_token(token)
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token"
        ) from exc

    username = payload.get("sub")
    if not username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload"
        )

    user = await get_user_by_username(session, username)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

    return user


def require_role(minimum: Role) -> Callable[[UserORM], Coroutine[Any, Any, UserORM]]:
    async def _dependency(current_user: UserORM = Depends(get_current_user)) -> UserORM:
        if not role_at_least(Role(current_user.role), minimum):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role '{minimum.value}' or higher",
            )
        return current_user

    return _dependency
