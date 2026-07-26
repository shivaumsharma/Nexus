from __future__ import annotations

from pydantic import BaseModel

from nexus.recommendation.mitigation import MitigationRecommendation


class MitigationRecommendationResponse(BaseModel):
    node_id: str
    criticality_score: float
    direct_dependents: int
    bottleneck_capacity: float
    diversification_candidates: list[str]
    projected_criticality_score: float | None
    projected_reduction: float | None

    @classmethod
    def from_domain(cls, rec: MitigationRecommendation) -> MitigationRecommendationResponse:
        return cls(
            node_id=rec.node_id,
            criticality_score=rec.criticality_score,
            direct_dependents=rec.direct_dependents,
            bottleneck_capacity=rec.bottleneck_capacity,
            diversification_candidates=rec.diversification_candidates,
            projected_criticality_score=rec.projected_criticality_score,
            projected_reduction=rec.projected_reduction,
        )


class MitigationRecommendationsResponse(BaseModel):
    recommendations: list[MitigationRecommendationResponse]
