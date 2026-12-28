"""Compute privacy-safe dashboard aggregates (7d / 30d / 90d), REAL model comparison,
and live-executed Agent Harness scenario traces.

Produces `dashboard/src/data/synthetic_dashboard.json`.
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "ml"))
sys.path.insert(0, str(ROOT / "backend"))

from app.harness.scenarios import generate_preset_scenarios  # noqa: E402
from generate_synthetic import generate_events  # noqa: E402

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
FOCUS_CATS = {"coding", "study"}
THRESHOLDS = [round(0.30 + 0.05 * i, 2) for i in range(13)]


def risk_score_for_event(ev: dict) -> float:
    score = 0.05
    if ev["is_night"]:
        score += 0.25
    if ev["switch_count"] >= 8:
        score += 0.30
    elif ev["switch_count"] >= 5:
        score += 0.15
    if ev["is_incognito_session"]:
        score += 0.25
    if ev["mood_tap"] in {"bored", "stuck", "tired", "lonely"}:
        score += 0.20
    return min(1.0, score)


def is_actual_risk_event(ev: dict) -> bool:
    return bool(ev["is_incognito_session"] or ev["event_tag"] in {"urge", "slip_reset"})


def aggregate_window(events: list[dict], days: int) -> dict:
    parsed = [(datetime.fromisoformat(ev["ts_bucket"].replace("Z", "+00:00")), ev) for ev in events]
    if not parsed:
        return {}
    max_ts = max(ts for ts, _ in parsed)
    window = [(ts, ev) for ts, ev in parsed if (max_ts - ts).total_seconds() <= days * 86400]

    focus_sec = sum(ev["duration_sec"] for _, ev in window if ev["app_category"] in FOCUS_CATS)
    total_sec = sum(ev["duration_sec"] for _, ev in window) or 1
    focus_ratio = round(focus_sec / total_sec, 4)

    cell_switches: dict[tuple[int, int], list[int]] = defaultdict(list)
    cell_risk: dict[tuple[int, int], list[float]] = defaultdict(list)
    cell_moods: dict[tuple[int, int], Counter[str]] = defaultdict(Counter)
    for ts, ev in window:
        key = (ts.weekday(), ts.hour)
        cell_switches[key].append(ev["switch_count"])
        cell_risk[key].append(risk_score_for_event(ev))
        if ev["mood_tap"]:
            cell_moods[key][ev["mood_tap"]] += 1

    heatmap = []
    for d in range(7):
        row = []
        for h in range(24):
            key = (d, h)
            scores = cell_risk[key]
            sw = cell_switches[key]
            row.append(
                {
                    "day": DAYS[d],
                    "hour": h,
                    "risk": round(sum(scores) / len(scores), 3) if scores else 0.0,
                    "avg_switches": round(sum(sw) / len(sw), 1) if sw else 0.0,
                    "top_mood": cell_moods[key].most_common(1)[0][0] if cell_moods[key] else "none",
                    "samples": len(scores),
                }
            )
        heatmap.append(row)

    scored_flags = [(risk_score_for_event(ev), is_actual_risk_event(ev), ev) for _, ev in window]
    base_rate = sum(1 for _, flag, _ in scored_flags if flag) / max(1, len(scored_flags))
    candidate_triggers = [
        ("Late night (23–05h)", lambda e: e["is_night"]),
        ("Rapid switching (≥8)", lambda e: e["switch_count"] >= 8),
        ("Stuck or lonely mood", lambda e: e["mood_tap"] in {"stuck", "lonely"}),
        ("Bored / tired drift", lambda e: e["mood_tap"] in {"bored", "tired"}),
    ]
    lifts = []
    for label, pred in candidate_triggers:
        matched = [flag for _, flag, ev in scored_flags if pred(ev)]
        if matched:
            rate = sum(1 for f in matched if f) / len(matched)
            lifts.append(
                {"label": label, "lift": round(rate / max(base_rate, 0.001), 2), "rate": round(rate, 3), "count": len(matched)}
            )
    lifts.sort(key=lambda item: item["lift"], reverse=True)

    total_actual_risk = sum(1 for _, flag, _ in scored_flags if flag) or 1
    threshold_curve = []
    for th in THRESHOLDS:
        tp = sum(1 for s, flag, _ in scored_flags if s >= th and flag)
        fp = sum(1 for s, flag, _ in scored_flags if s >= th and not flag)
        threshold_curve.append(
            {
                "threshold": th,
                "caught": tp,
                "total_risk": total_actual_risk,
                "recall": round(tp / total_actual_risk, 3),
                "false_alarms_per_day": round(fp / max(1, days), 2),
                "precision": round(tp / max(1, tp + fp), 3),
            }
        )

    small_wins = sum(1 for _, ev in window if ev["event_tag"] == "small_win_done")
    # 24-hour Focus vs. Drift area/line trend
    hourly_trend = []
    for h in range(24):
        in_h = [ev for ts, ev in window if ts.hour == h]
        h_focus = sum(ev["duration_sec"] for ev in in_h if ev["app_category"] in FOCUS_CATS) / 60.0
        h_drift = sum(ev["duration_sec"] for ev in in_h if ev["app_category"] not in FOCUS_CATS) / 60.0
        h_risk = sum(risk_score_for_event(ev) for ev in in_h) / len(in_h) if in_h else 0.0
        hourly_trend.append(
            {
                "hour": f"{h:02d}h",
                "focus_min": round(h_focus, 1),
                "drift_min": round(h_drift, 1),
                "avg_risk": round(h_risk, 3),
            }
        )

    return {
        "days": days,
        "total_events": len(window),
        "focus_ratio": focus_ratio,
        "focus_hours": round(focus_sec / 3600.0, 1),
        "small_wins": small_wins,
        "baseline_risk_rate": round(base_rate, 3),
        "heatmap": heatmap,
        "hourly_trend": hourly_trend,
        "top_triggers": lifts[:3],
        "threshold_curve": threshold_curve,
    }


def main() -> int:
    events = generate_events(days=90, seed=42)
    comp_path = ROOT / "ml" / "artifacts" / "model_comparison.json"
    if comp_path.exists():
        comp = json.loads(comp_path.read_text(encoding="utf-8"))
        models = [
            {
                "model": m["model"],
                "pr_auc": m["pr_auc"],
                "roc_auc": m["roc_auc"],
                "f1": m["unconstrained_f1"]["f1"],
                "budget_precision": m["alert_budget"]["precision"],
                "budget_fp_day": m["alert_budget"]["false_alarms_per_day"],
                "budget_threshold": m["alert_budget"]["threshold"],
                "notes": m["notes"],
            }
            for m in comp["models"]
        ]
        alert_budget = comp.get("alert_budget_max_fp_per_day", 2.0)
    else:
        models = []
        alert_budget = 2.0

    deep_path = ROOT / "ml" / "artifacts" / "deep_ml_report.json"
    deep_ml = json.loads(deep_path.read_text(encoding="utf-8")) if deep_path.exists() else None
    scenarios = generate_preset_scenarios()

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "source": "synthetic_demo_v3_editorial",
        "alert_budget_max_fp_per_day": alert_budget,
        "windows": {
            "7d": aggregate_window(events, 7),
            "30d": aggregate_window(events, 30),
            "90d": aggregate_window(events, 90),
        },
        "model_comparison": models,
        "deep_ml": deep_ml,
        "agent_scenarios": scenarios,
    }
    out_path = ROOT / "dashboard" / "src" / "data" / "synthetic_dashboard.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {out_path} ({len(events)} events, {len(models)} real models, {len(scenarios)} traces)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
