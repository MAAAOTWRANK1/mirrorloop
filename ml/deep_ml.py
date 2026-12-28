"""Pillar 2 — Deep ML Diagnostics: Calibration (Brier), PSI Drift & Permutation Importance.

Runs strictly on the chronological held-out test set with zero target leakage.
Exports `ml/artifacts/deep_ml_report.json`.
"""

from __future__ import annotations

import json
import math
import random
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ML_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ML_DIR))

from features import (  # noqa: E402
    FEATURE_NAMES,
    FeatureRow,
    build_temporal_features,
    chronological_split,
    load_privacy_checked_events,
)
from train_eval import (  # noqa: E402
    average_precision,
    fit_logistic_regression,
    predict_logreg,
)


def brier_score(y_true: list[int], y_prob: list[float]) -> float:
    return sum((p - y) ** 2 for y, p in zip(y_true, y_prob, strict=True)) / max(1, len(y_true))


def reliability_curve(
    y_true: list[int],
    y_prob: list[float],
    n_bins: int = 5,
) -> list[dict[str, float | int]]:
    bins: list[list[tuple[int, float]]] = [[] for _ in range(n_bins)]
    for y, p in zip(y_true, y_prob, strict=True):
        idx = min(n_bins - 1, int(p * n_bins))
        bins[idx].append((y, p))
    curve: list[dict[str, float | int]] = []
    for i, bucket in enumerate(bins):
        low = round(i / n_bins, 2)
        high = round((i + 1) / n_bins, 2)
        if not bucket:
            curve.append({"bin": f"{low:.2f}-{high:.2f}", "count": 0, "mean_pred": 0.0, "obs_rate": 0.0})
            continue
        mean_pred = sum(p for _, p in bucket) / len(bucket)
        obs_rate = sum(y for y, _ in bucket) / len(bucket)
        curve.append(
            {
                "bin": f"{low:.2f}-{high:.2f}",
                "count": len(bucket),
                "mean_pred": round(mean_pred, 4),
                "obs_rate": round(obs_rate, 4),
            }
        )
    return curve


def compute_psi(expected: list[float], actual: list[float], n_bins: int = 5) -> float:
    """Population Stability Index (PSI): <0.10 stable, <0.25 moderate, >=0.25 drift."""
    lo = min(min(expected), min(actual))
    hi = max(max(expected), max(actual))
    if math.isclose(lo, hi):
        return 0.0

    def _hist(vals: list[float]) -> list[float]:
        counts = [0] * n_bins
        for v in vals:
            ratio = (v - lo) / (hi - lo)
            idx = min(n_bins - 1, max(0, int(ratio * n_bins)))
            counts[idx] += 1
        eps = 1e-4
        total = len(vals) + eps * n_bins
        return [(c + eps) / total for c in counts]

    e_dist = _hist(expected)
    a_dist = _hist(actual)
    return sum((a - e) * math.log(a / e) for e, a in zip(e_dist, a_dist, strict=True))


def feature_drift_report(train: list[FeatureRow], test: list[FeatureRow]) -> list[dict[str, Any]]:
    report: list[dict[str, Any]] = []
    for j, name in enumerate(FEATURE_NAMES):
        psi = compute_psi([r.x[j] for r in train], [r.x[j] for r in test])
        status = "stable" if psi < 0.10 else "moderate_shift" if psi < 0.25 else "drift_alert"
        report.append({"feature": name, "psi": round(psi, 4), "status": status})
    report.sort(key=lambda item: item["psi"], reverse=True)
    return report


def permutation_importance(
    test: list[FeatureRow],
    weights: list[float],
    bias: float,
    seed: int = 42,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    y_test = [r.y for r in test]
    base_ap = average_precision(y_test, predict_logreg(test, weights, bias))
    importances: list[dict[str, Any]] = []

    for j, name in enumerate(FEATURE_NAMES):
        col = [r.x[j] for r in test]
        drops: list[float] = []
        for _ in range(5):
            shuffled = list(col)
            rng.shuffle(shuffled)
            mutated = [
                FeatureRow(ts=r.ts, x=[shuffled[i] if k == j else r.x[k] for k in range(len(FEATURE_NAMES))], y=r.y)
                for i, r in enumerate(test)
            ]
            mut_ap = average_precision(y_test, predict_logreg(mutated, weights, bias))
            drops.append(base_ap - mut_ap)
        mean_drop = sum(drops) / len(drops)
        importances.append({"feature": name, "pr_auc_drop": round(mean_drop, 4)})

    importances.sort(key=lambda item: item["pr_auc_drop"], reverse=True)
    return importances


def main() -> int:
    data_path = ML_DIR / "synthetic_events.jsonl"
    events = load_privacy_checked_events(data_path)
    dataset = build_temporal_features(events)
    train, _val, test = chronological_split(dataset)

    weights, bias = fit_logistic_regression(train)
    y_test = [r.y for r in test]
    probs = predict_logreg(test, weights, bias)

    drift = feature_drift_report(train, test)
    report: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "brier_score": round(brier_score(y_test, probs), 4),
        "baseline_brier": round(brier_score(y_test, [sum(y_test) / len(y_test)] * len(y_test)), 4),
        "reliability_curve": reliability_curve(y_test, probs, n_bins=5),
        "drift_alerts": sum(1 for item in drift if item["status"] == "drift_alert"),
        "feature_drift": drift,
        "permutation_importance": permutation_importance(test, weights, bias)[:8],
    }

    out = ML_DIR / "artifacts" / "deep_ml_report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
