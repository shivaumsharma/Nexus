"""
rbac.py

Role definitions and the role-hierarchy comparison used for
role-based access control. Framework-free on purpose: the FastAPI
dependency that enforces a minimum role lives in api/deps.py, which
composes this with the current-user lookup.
"""

from __future__ import annotations

from enum import StrEnum


class Role(StrEnum):
    VIEWER = "viewer"
    ANALYST = "analyst"
    ADMIN = "admin"


_ROLE_RANK: dict[Role, int] = {
    Role.VIEWER: 0,
    Role.ANALYST: 1,
    Role.ADMIN: 2,
}


def role_at_least(role: Role, minimum: Role) -> bool:
    """Return True if role grants at least the privileges of minimum."""

    return _ROLE_RANK[role] >= _ROLE_RANK[minimum]
