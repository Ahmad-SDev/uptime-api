from prometheus_client import Counter, Gauge, Histogram

from uptime_api.checks import CheckOutcome

TARGET_UP = Gauge(
    "uptime_target_up", "1 when the last check of a target succeeded, 0 otherwise", ["target"]
)
CHECKS = Counter("uptime_checks_total", "Checks run, by kind and result", ["kind", "result"])
CHECK_LATENCY = Histogram("uptime_check_latency_seconds", "Latency of successful checks", ["kind"])
API_REQUESTS = Counter(
    "uptime_api_requests_total", "API requests served", ["method", "route", "status"]
)
API_LATENCY = Histogram(
    "uptime_api_request_duration_seconds", "Time spent serving API requests", ["method", "route"]
)


def record_check(target: str, kind: str, outcome: CheckOutcome) -> None:
    TARGET_UP.labels(target).set(1 if outcome.is_up else 0)
    CHECKS.labels(kind, "up" if outcome.is_up else "down").inc()
    if outcome.latency_ms is not None:
        CHECK_LATENCY.labels(kind).observe(outcome.latency_ms / 1000)
