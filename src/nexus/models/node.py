"""
node.py (ORM)

SQLAlchemy persistence model for a graph Node. Deliberately separate
from nexus.graph.node.Node (the framework-free domain entity) -- the
repository layer translates between the two.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from nexus.models.base import Base


class NodeORM(Base):
    __tablename__ = "nodes"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    node_type: Mapped[str] = mapped_column(String(64), nullable=False)
    node_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSON, nullable=False, default=dict
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    outgoing_edges = relationship(
        "EdgeORM",
        foreign_keys="EdgeORM.source_id",
        back_populates="source",
        cascade="all, delete-orphan",
    )
    incoming_edges = relationship(
        "EdgeORM",
        foreign_keys="EdgeORM.target_id",
        back_populates="target",
        cascade="all, delete-orphan",
    )
