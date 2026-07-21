"""
auth_service.py

Orchestrates registration, authentication, and token issuance for the
auth API by composing password hashing/JWT (core.security) with user
persistence (repositories.user_repository).
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from nexus.core.rbac import Role
from nexus.core.security import create_access_token, hash_password, verify_password
from nexus.models.user import UserORM
from nexus.repositories.user_repository import any_users_exist, create_user, get_user_by_username


async def register_user(session: AsyncSession, username: str, password: str) -> UserORM:
    """
    Register a new user. Self-service registration can never grant
    ANALYST/ADMIN privileges directly -- but an RBAC-secured system needs
    at least one admin to grant roles at all, so the very first user ever
    registered is bootstrapped as ADMIN; every user after that starts as
    VIEWER and must be promoted via PATCH /auth/users/{username}/role by
    an existing admin.
    """

    role = Role.VIEWER if await any_users_exist(session) else Role.ADMIN
    return await create_user(session, username, hash_password(password), role)


async def authenticate_user(session: AsyncSession, username: str, password: str) -> UserORM | None:
    user = await get_user_by_username(session, username)
    if user is None or not verify_password(password, user.hashed_password):
        return None
    return user


def issue_token_for_user(user: UserORM) -> str:
    return create_access_token(subject=user.username, role=user.role)
