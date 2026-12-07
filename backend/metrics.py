import time

from fastapi import Request
from fastapi.responses import Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

REQUESTS = Counter(
    "subapka_http_requests_total",
    "Liczba zapytan HTTP",
    ["method", "path", "status"],
)
LATENCY = Histogram(
    "subapka_http_request_duration_seconds",
    "Czas obslugi zapytania HTTP",
    ["method", "path"],
)
CACHE = Counter(
    "subapka_cache_requests_total",
    "Odczyty z cache Redis",
    ["result"],
)


async def metrics_middleware(request: Request, call_next):
    start = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        route = request.scope.get("route")
        path = route.path if route else "unmatched"
        if path != "/metrics":
            REQUESTS.labels(request.method, path, str(status)).inc()
            LATENCY.labels(request.method, path).observe(time.perf_counter() - start)


def metrics_endpoint():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
