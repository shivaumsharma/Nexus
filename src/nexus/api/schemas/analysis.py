from __future__ import annotations

from pydantic import BaseModel

from nexus.analysis.risk_analysis import NodeRiskScore, WeightedRiskScore


class NodeRiskScoreResponse(BaseModel):
    node_id: str
    blast_radius_size: int
    direct_dependents: int
    criticality_score: float

    @classmethod
    def from_domain(cls, score: NodeRiskScore) -> NodeRiskScoreResponse:
        return cls(
            node_id=score.node_id,
            blast_radius_size=score.blast_radius_size,
            direct_dependents=score.direct_dependents,
            criticality_score=score.criticality_score,
        )


class RiskAnalysisResponse(BaseModel):
    scores: list[NodeRiskScoreResponse]


class WeightedRiskScoreResponse(BaseModel):
    node_id: str
    criticality_score: float
    likelihood: float
    weighted_score: float

    @classmethod
    def from_domain(cls, score: WeightedRiskScore) -> WeightedRiskScoreResponse:
        return cls(
            node_id=score.node_id,
            criticality_score=score.criticality_score,
            likelihood=score.likelihood,
            weighted_score=score.weighted_score,
        )


class WeightedRiskAnalysisResponse(BaseModel):
    scores: list[WeightedRiskScoreResponse]
