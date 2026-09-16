"""
test_real_world_bhel.py

An end-to-end scenario test proving Nexus answers a real supply-chain
risk question correctly -- not just that its algorithms are
structurally sound on toy graphs. Runs the full analysis /
simulation / recommendation pipeline against the real BHEL dataset
from scripts/seed_bhel_demo.py (public reporting on BHEL's actual
business segments and two live 2025-26 geopolitical risks: China's
rare-earth export curbs and India's structural copper import
dependency) and asserts against that dataset's own documented
narrative.

Deliberately kept separate from tests/: pyproject.toml scopes
`testpaths` to tests/ only, so a plain `pytest` run never collects
this file and the existing suite's 141-test result is untouched.
Run it explicitly:

    pytest scenarios/
"""

from __future__ import annotations

import pytest

from nexus.analysis.risk_analysis import rank_nodes_by_risk, rank_nodes_by_weighted_risk
from nexus.recommendation.mitigation import recommend_mitigations
from nexus.simulation.cascading_failure import simulate_cascading_failure, simulate_compound_failure
from scenarios._bhel_data import CUSTOMERS, MATERIALS, PROJECTS, SUPPLIERS, build_bhel_graph

RISK_LEVEL_LIKELIHOOD = {"high": 1.0, "moderate": 0.5, "low": 0.1}


@pytest.fixture(scope="module")
def graph():
    return build_bhel_graph()


def test_graph_matches_the_real_dataset_shape(graph) -> None:
    """Sanity check that the real dataset loads into a valid Graph 1:1 -- no dropped nodes/edges."""

    expected_nodes = len(SUPPLIERS) + len(MATERIALS) + len(PROJECTS) + len(CUSTOMERS)
    expected_edges = (
        len(MATERIALS)
        + sum(len(material_ids) for _, _, _, material_ids in PROJECTS)
        + sum(len(project_ids) for _, _, _, project_ids in CUSTOMERS)
    )

    assert len(graph) == expected_nodes
    assert len(graph.edges) == expected_edges


def test_copper_is_the_top_structural_risk_as_the_dataset_itself_claims(graph) -> None:
    """
    The dataset's own narrative calls copper "the single biggest
    structural risk in this whole map" because ~90% of it is imported
    and it feeds nearly every project. Verify rank_nodes_by_risk
    reaches the same conclusion from graph structure alone, with no
    knowledge of that narrative.
    """

    top_supplier = next(
        score for score in rank_nodes_by_risk(graph) if score.node_id.startswith("supplier-")
    )

    assert top_supplier.node_id == "supplier-copper-imports"
    assert top_supplier.criticality_score == pytest.approx(0.5)


def test_rare_earth_export_curbs_cascade_to_the_real_nuclear_customer(graph) -> None:
    """
    China's rare-earth curbs are the dataset's most acute single-point
    risk, feeding project-phwr-700. Simulate that supplier failing and
    confirm the cascade reaches the real project and customer the
    narrative names (NPCIL's 700 MWe PHWR turbine program) -- and
    nothing further, since rare-earth magnets feed only that one
    project in this dataset.
    """

    report = simulate_cascading_failure(graph, "supplier-china-rare-earth")

    assert report.impacted_node_ids == [
        "material-rare-earth-magnets",
        "project-phwr-700",
        "customer-npcil",
    ]


def test_simultaneous_copper_and_rare_earth_disruption_reaches_all_but_one_customer(graph) -> None:
    """
    Stress scenario: both live 2025-26 disruptions hit at once. Copper
    alone already touches 9 of 10 projects, so the compound failure
    should reach every customer except the one whose sole project
    (coal gasification) needs neither material.
    """

    report = simulate_compound_failure(
        graph, ["supplier-copper-imports", "supplier-china-rare-earth"]
    )
    impacted_customers = {
        node_id for node_id in report.impacted_node_ids if node_id.startswith("customer-")
    }
    all_customers = {node_id for node_id, *_ in CUSTOMERS}

    assert impacted_customers == all_customers - {"customer-industrial-offtakers"}


def test_weighted_risk_underrates_a_real_narrow_but_acute_disruption(graph) -> None:
    """
    Documents a genuine scoring gap rather than a happy path. The
    dataset flags china-rare-earth as risk_level "high" -- the same
    tier as copper, and its own narrative calls it "the most acute
    single-point risk in the map." But rank_nodes_by_weighted_risk
    (criticality * likelihood) still buries it outside the top 5,
    because its structural footprint is narrow (1 material -> 1
    project -> 1 customer) and criticality varies far more (~0.06-0.5)
    than the likelihood multiplier does (0.1-1.0), so a large but only
    moderately-likely supplier (e.g. domestic-steel) outranks it.

    This is worth a human look: a pure criticality*likelihood model
    under-weights acute risks with a narrow blast radius, exactly the
    "rare but severe" shape real geopolitical shocks tend to have.
    """

    likelihood_by_node = {
        node_id: RISK_LEVEL_LIKELIHOOD[metadata["risk_level"]]
        for node_id, _name, metadata in SUPPLIERS
    }
    weighted = rank_nodes_by_weighted_risk(graph, likelihood_by_node)
    ranked_ids = [score.node_id for score in weighted]

    assert "supplier-copper-imports" == ranked_ids[0]
    assert "supplier-china-rare-earth" not in ranked_ids[:5]


def test_mitigation_flags_the_real_top_spof_but_candidates_are_domain_naive(graph) -> None:
    """
    Mechanical check that the full mitigation pipeline (SPOF detection
    -> max-flow bottleneck -> diversification candidates) completes on
    real-shaped data and correctly flags the same top SPOF as the
    structural ranking above.

    Also documents a real limitation, not just a pass: recommend_mitigations
    proposes any other same-node_type node as a diversification
    candidate. That's a reasonable proxy in an enterprise-IT graph
    (swap one database for another), but it's domain-naive for raw
    commodities -- it will happily suggest replacing a copper supplier
    with an aluminum or rare-earth supplier, which are not real
    substitutes. The math (projected criticality reduction) is
    correct; the candidate *selection* needs a human/domain filter
    before these recommendations are actionable.
    """

    recommendations = recommend_mitigations(graph)
    top = max(recommendations, key=lambda rec: rec.criticality_score)

    assert top.node_id == "supplier-copper-imports"
    assert top.projected_reduction == pytest.approx(0.5)
    # Domain-naive: aluminum/rare-earth/nuclear-alloy suppliers show up
    # as "candidates" purely because node_type == SUPPLIER, not because
    # they can plausibly replace a copper source.
    assert "supplier-aluminum" in top.diversification_candidates
    assert "supplier-china-rare-earth" in top.diversification_candidates
