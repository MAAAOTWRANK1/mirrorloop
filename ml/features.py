"""Week 6: Temporal feature pipeline & automated data-quality checks.

Guarantees:
1. Strict privacy check: rejects any record containing raw URL/title/domain keys.
2. Strictly causal rolling features (past-only lag windows; zero future leakage).
3. Chronological 70% / 15% / 15% train / val / test split with overlap assertion.
"""

from __future__ import annotations

import json
import math
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

FORBIDDEN_KEYS = frozenset(
    {"url", "raw_url", "title", "page_title", "domain", "hostname", "query", "screenshot", "message_content"}
)
DRIFT_CATEGORIES = frozenset({"social", "video", "browser", "chat"})
RISK_MOODS = frozenset({"bored", "stuck", "tired", "lonely"})

FEATURE_NAMES = [
    "hour_sin",
    "hour_cos",
    "is_night",
    "is_weekend",
    "switch_count_norm",
    "switch_lag3_mean_norm",
    "duration_min_norm",
    "drift_cat_flag",
    "drift_ratio_lag5",
    "mood_risk_flag",
    "mood_focused_flag",
    "incognito_lag3_any",
    "mins_since_prev_norm",
]


@dataclass
class FeatureRow:
    ts: datetime
    x: list[float]
    y: int  # 1 if next event is a risk/urge/slip window, else 0


def load_privacy_checked_events(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, start=1):
            raw = line.strip()
            if not raw:
                continue
            ev = json.loads(raw)
            bad = FORBIDDEN_KEYS.intersection({k.lower() for k in ev.keys()})
            if bad:
                raise ValueError(f"Privacy violation at line {line_no}: forbidden keys {sorted(bad)}")
            rows.append(ev)

    rows.sort(key=lambda r: r["ts_bucket"])
    return rows


def _is_risk_event(ev: dict[str, Any]) -> int:
    return int(bool(ev.get("is_incognito_session") or ev.get("event_tag") in {"urge", "slip_reset"}))


def build_temporal_features(events: list[dict[str, Any]]) -> list[FeatureRow]:
    """Predict whether the **next** window is a high-risk event using only past/current signals."""
    if len(events) < 2:
        return []

    prev_switches: deque[int] = deque(maxlen=3)
    prev_drift: deque[int] = deque(maxlen=5)
    prev_incognito: deque[int] = deque(maxlen=3)
    prev_ts: datetime | None = None

    dataset: list[FeatureRow] = []
    for idx in range(len(events) - 1):
        ev = events[idx]
        nxt = events[idx + 1]
        ts = datetime.fromisoformat(ev["ts_bucket"].replace("Z", "+00:00"))

        angle = 2.0 * math.pi * (ts.hour + ts.minute / 60.0) / 24.0
        hour_sin = math.sin(angle)
        hour_cos = math.cos(angle)
        is_night = 1.0 if ev.get("is_night") else 0.0
        is_weekend = 1.0 if ts.weekday() >= 5 else 0.0

        sw = int(ev.get("switch_count", 0))
        switch_norm = min(1.0, sw / 15.0)
        lag3_mean = (sum(prev_switches) / len(prev_switches)) if prev_switches else float(sw)
        lag3_mean_norm = min(1.0, lag3_mean / 15.0)

        dur_min_norm = min(1.0, (float(ev.get("duration_sec", 0)) / 60.0) / 15.0)
        is_drift = 1.0 if ev.get("app_category") in DRIFT_CATEGORIES else 0.0
        drift_lag5 = (sum(prev_drift) / len(prev_drift)) if prev_drift else is_drift

        mood = ev.get("mood_tap")
        mood_risk = 1.0 if mood in RISK_MOODS else 0.0
        mood_focused = 1.0 if mood == "focused" else 0.0
        incog_lag3 = 1.0 if any(prev_incognito) else 0.0

        if prev_ts is None:
            gap_mins = 15.0
        else:
            gap_mins = max(0.0, (ts - prev_ts).total_seconds() / 60.0)
        gap_norm = min(1.0, gap_mins / 120.0)

        vec = [
            round(hour_sin, 5),
            round(hour_cos, 5),
            is_night,
            is_weekend,
            round(switch_norm, 5),
            round(lag3_mean_norm, 5),
            round(dur_min_norm, 5),
            is_drift,
            round(drift_lag5, 5),
            mood_risk,
            mood_focused,
            incog_lag3,
            round(gap_norm, 5),
        ]

        # Target = next window risk (forecasting ahead, zero target leakage)
        dataset.append(FeatureRow(ts=ts, x=vec, y=_is_risk_event(nxt)))

        # Update causal lag buffers AFTER building features
        prev_switches.append(sw)
        prev_drift.append(int(is_drift))
        prev_incognito.append(int(bool(ev.get("is_incognito_session"))))
        prev_ts = ts

    return dataset


def chronological_split(
    rows: list[FeatureRow],
    train_frac: float = 0.70,
    val_frac: float = 0.15,
) -> tuple[list[FeatureRow], list[FeatureRow], list[FeatureRow]]:
    n = len(rows)
    if n < 10:
        raise ValueError(f"Need at least 10 rows for chronological split, got {n}")
    t_end = int(n * train_frac)
    v_end = int(n * (train_frac + val_frac))
    train = rows[:t_end]
    val = rows[t_end:v_end]
    test = rows[v_end:]

    assert train[-1].ts <= val[0].ts <= test[0].ts, "Temporal leakage detected in split!"
    return train, val, test


def run_data_quality_checks(
    train: list[FeatureRow],
    val: list[FeatureRow],
    test: list[FeatureRow],
) -> dict[str, Any]:
    all_rows = train + val + test
    expected_dim = len(FEATURE_NAMES)
    bad_dim = sum(1 for r in all_rows if len(r.x) != expected_dim)
    bad_num = sum(1 for r in all_rows for v in r.x if not math.isfinite(v))
    chronological_ok = train[-1].ts <= val[0].ts <= test[0].ts

    def pos_rate(subset: list[FeatureRow]) -> float:
        return round(sum(r.y for r in subset) / max(1, len(subset)), 4)

    return {
        "feature_count": expected_dim,
        "total_rows": len(all_rows),
        "train_rows": len(train),
        "val_rows": len(val),
        "test_rows": len(test),
        "train_pos_rate": pos_rate(train),
        "val_pos_rate": pos_rate(val),
        "test_pos_rate": pos_rate(test),
        "bad_dimensions": bad_dim,
        "non_finite_values": bad_num,
        "chronological_split_ok": chronological_ok,
        "passed": bad_dim == 0 and bad_num == 0 and chronological_ok,
    }
