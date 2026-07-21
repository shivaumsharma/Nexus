"""
edge.py (ORM)

SQLAlchemy persistence model for a graph Edge. A synthetic integer
primary key is used since (source_id, target_id, dependency_type) is
the natural key -- enforced via a unique constraint to mirror the
domain-level duplicate-edge check in nexus.graph.validators.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from nexus.models.base import Base


class EdgeORM(Base):
    __tablename__ = "edges"
    __table_args__ = (
        UniqueConstraint(
            "source_id", "target_id", "dependency_type", name="uq_edge_source_target_type"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_id: Mapped[str] = mapped_column(
        String(255), ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False
    )
    target_id: Mapped[str] = mapped_column(
        String(255), ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False
    )
    dependency_type: Mapped[str] = mapped_column(String(64), nullable=False)
    weight: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    source = relationship(
        "NodeORM", foreign_keys=[source_id], back_populates="outgoing_edges"
    )
    target = relationship(
        "NodeORM", foreign_keys=[target_id], back_populates="incoming_edges"
    )
