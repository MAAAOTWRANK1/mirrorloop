"""Pillar 3 — Concurrent API load benchmark (zero extra dependencies).

Runs N requests across K worker threads against `/api/v1/agent/run` via
FastAPI TestClient (in-process) OR a live `--url` server. Prints throughput
(req/s), p50, p95, p99 latency, and error rate.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import sys
import tempfile
import time
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[2] / "backend"
sys.path.insert(0, str(BACKEND_ROOT))


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(pct * len(sorted_vals))))
    return sorted_vals[idx]


def main() -> int:
    parser = argparse.ArgumentParser(description="MirrorLoop API load benchmark.")
    parser.add_argument("--requests", type=int, default=200)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()

    from fastapi.testclient import TestClient

    from app.core.config import get_settings
    from app.db.local_store import get_store
    from app.main import create_app

    settings = get_settings()
    settings.mirror_rate_limit_per_min = max(args.requests * 2, 1000)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        settings.sqlite_db_path = str(Path(tmp) / "bench.db")
        get_store(settings.sqlite_db_path)
        app = create_app()
        client = TestClient(app)

        payload = {
            "hour_local": 23,
            "recent_switches_10m": 9,
            "recent_incognito_flag": True,
            "mood_tap": "lonely",
            "tone": "data",
            "recent_categories": ["browser", "social"],
        }

        def _hit(_i: int) -> tuple[bool, float]:
            t0 = time.perf_counter()
            res = client.post("/api/v1/agent/run", json=payload)
            elapsed = (time.perf_counter() - t0) * 1000.0
            return res.status_code == 200, elapsed

        wall_start = time.perf_counter()
        latencies: list[float] = []
        errors = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
            for ok, ms in pool.map(_hit, range(args.requests)):
                latencies.append(ms)
                if not ok:
                    errors += 1
        wall_sec = time.perf_counter() - wall_start

        sorted_lat = sorted(latencies)
        report = {
            "requests": args.requests,
            "workers": args.workers,
            "throughput_rps": round(args.requests / max(1e-6, wall_sec), 1),
            "error_rate": round(errors / max(1, args.requests), 4),
            "p50_ms": round(_percentile(sorted_lat, 0.50), 2),
            "p95_ms": round(_percentile(sorted_lat, 0.95), 2),
            "p99_ms": round(_percentile(sorted_lat, 0.99), 2),
        }
        print(json.dumps(report, indent=2))
        return 0 if errors == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
