import asyncio
import time
from itertools import combinations

import pytest

from nexus.graph.edge import DependencyType
from nexus.graph.exceptions import NodeNotFoundError
from nexus.simulation import parallel
from nexus.simulation.cascading_failure import simulate_compound_failure
from nexus.simulation.parallel import simulate_many
from nexus.utils.dataset_generator import generate_graph


@pytest.fixture
def use_processes(monkeypatch) -> None:
    monkeypatch.setattr(parallel, "_MIN_PARALLEL_WORK", 0)


@pytest.mark.parametrize("types", [None, {DependencyType.USES, DependencyType.DEPENDS_ON}])
async def test_parallel_results_equal_one_by_one_results(use_processes, types) -> None:
    graph = generate_graph(60, 200, seed=1)
    scenarios = list(combinations([node.id for node in graph.nodes], 2))

    results = await simulate_many(graph, scenarios, types, workers=2)

    for scenario, result in zip(scenarios, results, strict=True):
        report = simulate_compound_failure(graph, list(scenario), types)
        assert result.failed_node_ids == scenario
        assert result.total_impacted == report.total_impacted
        assert result.max_depth == max((i.depth for i in report.impacted), default=0)


async def test_serial_and_parallel_agree(use_processes) -> None:
    graph = generate_graph(40, 120, seed=2)
    scenarios = [(node.id,) for node in graph.nodes]

    assert await simulate_many(graph, scenarios, workers=1) == await simulate_many(
        graph, scenarios, workers=3
    )


async def test_no_scenarios() -> None:
    assert await simulate_many(generate_graph(5, 5, seed=1), [], workers=4) == []


async def test_small_runs_do_not_start_processes(monkeypatch) -> None:
    monkeypatch.setattr(parallel, "ProcessPoolExecutor", None)
    graph = generate_graph(10, 20, seed=1)

    assert len(await simulate_many(graph, [(n.id,) for n in graph.nodes], workers=4)) == 10


async def test_unknown_node_raises_from_a_worker_process(use_processes) -> None:
    graph = generate_graph(10, 20, seed=1)
    with pytest.raises(NodeNotFoundError):
        await simulate_many(graph, [("ghost",)] * 20, workers=2)


@pytest.mark.parametrize("workers", [1, 2])
async def test_timeout_stops_the_run_early(monkeypatch, use_processes, workers) -> None:
    monkeypatch.setattr(parallel, "_MAX_CHUNK", 20)
    graph = generate_graph(300, 1500, seed=1)
    scenarios = [(node.id,) for node in graph.nodes] * 400  # well over 10 s of work

    started = time.perf_counter()
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(simulate_many(graph, scenarios, workers=workers), 0.2)
    assert time.perf_counter() - started < 5
