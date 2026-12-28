"""
graph_state.py (ORM)

A single row holding a random token that changes with every graph write.
Cached results are stored under this token, so a change to the graph makes
every older result unreachable.
"""

from __future__ import annotations

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from nexus.models.base import Base

GRAPH_STATE_ID = 1


class GraphStateORM(Base):
    __tablename__ = "graph_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
