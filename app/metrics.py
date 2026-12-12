from prometheus_client import Counter, Gauge, Histogram

API_REQUESTS = Counter(
    "uptime_api_requests_total",
    "HTTP requests served by the API.",
    ("method", "route", "status"),
)
CHECKS = Counter(
    "uptime_checks_total",
    "Monitor checks performed by the worker.",
    ("result",),
)
CHECK_LATENCY = Histogram(
    "uptime_check_latency_seconds",
    "Time spent performing monitor checks.",
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)
AVAILABILITY = Gauge(
    "uptime_availability_ratio",
    "Observed availability from persisted checks during the last seven days.",
    ("monitor_id",),
)
