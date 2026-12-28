"""
metrics.py

Prometheus metrics, served by GET /metrics. They live in this process, so
run one uvicorn worker per container and scale by adding containers.
"""

from __future__ import annotations

from prometheus_client import Counter, Gauge, Histogram

REQUEST_DURATION = Histogram(
    "nexus_http_request_duration_seconds",
    "Time to handle an HTTP request.",
    ["method", "route", "status"],
    buckets=(0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)
CACHE_REQUESTS = Counter(
    "nexus_cache_requests_total",
    "Cacheable queries by result: hit, miss, or bypass (cache off or unavailable).",
    ["query", "result"],
)
QUEUE_DEPTH = Gauge("nexus_job_queue_depth", "Background jobs waiting or running.")
REDIS_UP = Gauge("nexus_redis_up", "1 if Redis answered the last scrape, else 0.")
