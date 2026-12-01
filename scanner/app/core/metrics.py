"""Lightweight Prometheus metrics registry for the Scanner service."""

from __future__ import annotations

import threading
import time

_LOCK = threading.Lock()
_START_TIME = time.time()
_REQUEST_COUNT = 0
_ERROR_COUNT = 0
_LATENCY_SUM_SEC = 0.0
_SCAN_COMPLETED_COUNT = 0
_SCAN_FAILED_COUNT = 0


def record_http_request(*, status_code: int, duration_sec: float) -> None:
    global _REQUEST_COUNT, _ERROR_COUNT, _LATENCY_SUM_SEC
    with _LOCK:
        _REQUEST_COUNT += 1
        _LATENCY_SUM_SEC += max(0.0, duration_sec)
        if status_code >= 500:
            _ERROR_COUNT += 1


def record_scan_outcome(*, success: bool) -> None:
    global _SCAN_COMPLETED_COUNT, _SCAN_FAILED_COUNT
    with _LOCK:
        if success:
            _SCAN_COMPLETED_COUNT += 1
        else:
            _SCAN_FAILED_COUNT += 1


def render_prometheus_metrics() -> str:
    with _LOCK:
        uptime = int(time.time() - _START_TIME)
        lines = [
            "# HELP dpdp_scanner_up Whether the FastAPI scanner service is up",
            "# TYPE dpdp_scanner_up gauge",
            "dpdp_scanner_up 1",
            "# HELP dpdp_scanner_uptime_seconds Scanner process uptime in seconds",
            "# TYPE dpdp_scanner_uptime_seconds gauge",
            f"dpdp_scanner_uptime_seconds {uptime}",
            "# HELP dpdp_scanner_http_requests_total Total HTTP requests handled",
            "# TYPE dpdp_scanner_http_requests_total counter",
            f"dpdp_scanner_http_requests_total {_REQUEST_COUNT}",
            "# HELP dpdp_scanner_http_5xx_total Total HTTP 5xx errors",
            "# TYPE dpdp_scanner_http_5xx_total counter",
            f"dpdp_scanner_http_5xx_total {_ERROR_COUNT}",
            "# HELP dpdp_scanner_http_latency_seconds_sum Cumulative request latency in seconds",
            "# TYPE dpdp_scanner_http_latency_seconds_sum counter",
            f"dpdp_scanner_http_latency_seconds_sum {_LATENCY_SUM_SEC:.6f}",
            "# HELP dpdp_scans_completed_total Total completed personal-data scans",
            "# TYPE dpdp_scans_completed_total counter",
            f"dpdp_scans_completed_total {_SCAN_COMPLETED_COUNT}",
            "# HELP dpdp_scans_failed_total Total failed personal-data scans",
            "# TYPE dpdp_scans_failed_total counter",
            f"dpdp_scans_failed_total {_SCAN_FAILED_COUNT}",
        ]
    return "\n".join(lines) + "\n"
