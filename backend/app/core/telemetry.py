"""Thread-safe Prometheus OpenMetrics counters & privacy-safe structured JSON logger."""

from __future__ import annotations

import json
import logging
import threading
from datetime import UTC, datetime

logger = logging.getLogger("mirrorloop")


class MetricsRegistry:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.requests_total: int = 0
        self.events_ingested_total: int = 0
        self.privacy_rejections_total: int = 0
        self.agent_runs_total: int = 0
        self.agent_blocked_total: int = 0
        self.latency_sum_ms: float = 0.0
        self.latency_count: int = 0

    def record_request(self, status_code: int, latency_ms: float, path: str) -> None:
        with self._lock:
            self.requests_total += 1
            self.latency_sum_ms += latency_ms
            self.latency_count += 1
            if status_code == 422 and path.startswith("/api/"):
                self.privacy_rejections_total += 1

    def inc_events(self, count: int) -> None:
        with self._lock:
            self.events_ingested_total += max(0, count)

    def inc_agent_run(self, blocked: int) -> None:
        with self._lock:
            self.agent_runs_total += 1
            self.agent_blocked_total += max(0, blocked)

    def render_prometheus(self) -> str:
        with self._lock:
            avg_ms = (self.latency_sum_ms / self.latency_count) if self.latency_count else 0.0
            lines = [
                "# HELP mirrorloop_requests_total Total HTTP requests handled.",
                "# TYPE mirrorloop_requests_total counter",
                f"mirrorloop_requests_total {self.requests_total}",
                "# HELP mirrorloop_events_ingested_total Privacy-safe telemetry events ingested.",
                "# TYPE mirrorloop_events_ingested_total counter",
                f"mirrorloop_events_ingested_total {self.events_ingested_total}",
                "# HELP mirrorloop_privacy_rejections_total Payloads rejected with HTTP 422.",
                "# TYPE mirrorloop_privacy_rejections_total counter",
                f"mirrorloop_privacy_rejections_total {self.privacy_rejections_total}",
                "# HELP mirrorloop_agent_runs_total Total Agent Harness executions.",
                "# TYPE mirrorloop_agent_runs_total counter",
                f"mirrorloop_agent_runs_total {self.agent_runs_total}",
                "# HELP mirrorloop_agent_blocked_total Actions blocked by Policy Gate.",
                "# TYPE mirrorloop_agent_blocked_total counter",
                f"mirrorloop_agent_blocked_total {self.agent_blocked_total}",
                "# HELP mirrorloop_request_latency_ms_avg Mean HTTP request latency in ms.",
                "# TYPE mirrorloop_request_latency_ms_avg gauge",
                f"mirrorloop_request_latency_ms_avg {avg_ms:.3f}",
            ]
        return "\n".join(lines) + "\n"


METRICS = MetricsRegistry()


def log_structured_request(method: str, path: str, status_code: int, latency_ms: float) -> None:
    """Emit structured JSON log with zero query strings, headers, or PII."""
    payload = {
        "ts": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "event": "http_request",
        "method": method,
        "path": path,
        "status": status_code,
        "latency_ms": round(latency_ms, 3),
        "privacy_mode": "strict_no_urls",
    }
    logger.info(json.dumps(payload))
