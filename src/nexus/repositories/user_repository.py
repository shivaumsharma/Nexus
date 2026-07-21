"""
user_repository.py

Persistence access for authentication/RBAC users.
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.core.rbac import Role
from nexus.models.user import UserORM


async def get_user_by_username(session: AsyncSession, username: str) -> UserORM | None:
    result = await session.execute(select(UserORM).where(UserORM.username == username))
    return result.scalar_one_or_none()


async def any_users_exist(session: AsyncSession) -> bool:
    result = await session.execute(select(func.count()).select_from(UserORM))
    return (result.scalar_one() or 0) > 0


async def create_user(
    session: AsyncSession, username: str, hashed_password: str, role: Role = Role.VIEWER
) -> UserORM:
    if await get_user_by_username(session, username) is not None:
        raise ValueError(f"User '{username}' already exists.")

    row = UserORM(username=username, hashed_password=hashed_password, role=role.value)
    session.add(row)
    await session.flush()
    return row


async def update_user_role(session: AsyncSession, username: str, role: Role) -> UserORM:
    user = await get_user_by_username(session, username)
    if user is None:
        raise LookupError(f"User '{username}' does not exist.")

    user.role = role.value
    await session.flush()
    return user
