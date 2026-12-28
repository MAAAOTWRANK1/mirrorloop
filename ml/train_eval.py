"""Week 7: Multi-model benchmark & alert-budget tuning on strict chronological split.

Benchmarks 3 causal models predicting `next_event_risk_window` (zero future leakage):
1. Heuristic rule baseline (mirror_rules-equivalent)
2. L2-regularized Logistic Regression (pure Python, reproducible everywhere)
3. LightGBM (if installed) OR AdaBoost Decision Stumps (pure Python ensemble)

Tunes thresholds strictly on the validation set under a real alert budget
(default: <= 2.0 false alarms/day), evaluates on held-out chronological test set,
and exports:
- `ml/artifacts/model_v1.json` (loaded directly by the Agent Harness!)
- `ml/artifacts/model_comparison.json` (loaded by the Next.js Dashboard!)
"""

from __future__ import annotations

import json
import math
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
    run_data_quality_checks,
)


def _sigmoid(z: float) -> float:
    z = max(-30.0, min(30.0, z))
    return 1.0 / (1.0 + math.exp(-z))


def _rule_baseline_scores(rows: list[FeatureRow]) -> list[float]:
    idx = {name: i for i, name in enumerate(FEATURE_NAMES)}
    scores: list[float] = []
    for r in rows:
        s = 0.05
        if r.x[idx["is_night"]] >= 0.5:
            s += 0.25
        sw = r.x[idx["switch_count_norm"]] * 15.0
        if sw >= 8:
            s += 0.30
        elif sw >= 5:
            s += 0.15
        if r.x[idx["incognito_lag3_any"]] >= 0.5:
            s += 0.20
        if r.x[idx["mood_risk_flag"]] >= 0.5:
            s += 0.20
        scores.append(min(1.0, round(s, 4)))
    return scores


def fit_logistic_regression(
    train: list[FeatureRow],
    lr: float = 0.35,
    epochs: int = 180,
    l2: float = 0.015,
) -> tuple[list[float], float]:
    dim = len(FEATURE_NAMES)
    weights = [0.0] * dim
    bias = 0.0
    n = max(1, len(train))

    for _ in range(epochs):
        grad_w = [0.0] * dim
        grad_b = 0.0
        for row in train:
            z = bias + sum(w * x for w, x in zip(weights, row.x, strict=True))
            err = _sigmoid(z) - row.y
            grad_b += err
            for j in range(dim):
                grad_w[j] += err * row.x[j]
        bias -= lr * (grad_b / n)
        for j in range(dim):
            weights[j] -= lr * ((grad_w[j] / n) + l2 * weights[j])
    return weights, bias


def predict_logreg(rows: list[FeatureRow], weights: list[float], bias: float) -> list[float]:
    return [
        _sigmoid(bias + sum(w * x for w, x in zip(weights, r.x, strict=True)))
        for r in rows
    ]


def fit_adaboost_stumps(
    train: list[FeatureRow],
    n_estimators: int = 18,
) -> list[dict[str, float | int]]:
    """Lightweight pure-Python AdaBoost over 1-feature decision stumps."""
    n = len(train)
    dim = len(FEATURE_NAMES)
    y_signed = [1.0 if r.y == 1 else -1.0 for r in train]
    sample_w = [1.0 / n] * n
    stumps: list[dict[str, float | int]] = []

    # Candidate quantile-style thresholds per feature
    thresholds_per_feat: list[list[float]] = []
    for j in range(dim):
        vals = sorted({round(r.x[j], 3) for r in train})
        if len(vals) <= 6:
            thresholds_per_feat.append(vals)
        else:
            step = max(1, len(vals) // 6)
            thresholds_per_feat.append(vals[::step])

    for _ in range(n_estimators):
        best_err = 1.0
        best_feat = 0
        best_th = 0.0
        best_pol = 1

        for j in range(dim):
            for th in thresholds_per_feat[j]:
                for pol in (1, -1):
                    err = 0.0
                    for i, row in enumerate(train):
                        pred = 1.0 if (row.x[j] >= th if pol == 1 else row.x[j] < th) else -1.0
                        if pred != y_signed[i]:
                            err += sample_w[i]
                    if err < best_err:
                        best_err = err
                        best_feat = j
                        best_th = th
                        best_pol = pol

        err_clamped = max(1e-6, min(0.4999, best_err))
        alpha = 0.5 * math.log((1.0 - err_clamped) / err_clamped)
        stumps.append({"feature_idx": best_feat, "threshold": best_th, "polarity": best_pol, "alpha": round(alpha, 5)})

        total_w = 0.0
        for i, row in enumerate(train):
            pred = 1.0 if (row.x[best_feat] >= best_th if best_pol == 1 else row.x[best_feat] < best_th) else -1.0
            sample_w[i] *= math.exp(-alpha * y_signed[i] * pred)
            total_w += sample_w[i]
        sample_w = [w / max(1e-12, total_w) for w in sample_w]

    return stumps


def predict_adaboost_stumps(rows: list[FeatureRow], stumps: list[dict[str, float | int]]) -> list[float]:
    total_alpha = sum(float(s["alpha"]) for s in stumps) or 1.0
    probs: list[float] = []
    for row in rows:
        margin = 0.0
        for s in stumps:
            j = int(s["feature_idx"])
            th = float(s["threshold"])
            pol = int(s["polarity"])
            alpha = float(s["alpha"])
            pred = 1.0 if (row.x[j] >= th if pol == 1 else row.x[j] < th) else -1.0
            margin += alpha * pred
        probs.append(_sigmoid(3.0 * (margin / total_alpha)))
    return probs


def _try_lightgbm(
    train: list[FeatureRow],
    val: list[FeatureRow],
    test: list[FeatureRow],
) -> tuple[str, list[float], list[float]] | None:
    try:
        import lightgbm as lgb  # type: ignore[import-not-found]
        import numpy as np  # type: ignore[import-not-found]
    except ImportError:
        return None

    x_train = np.array([r.x for r in train], dtype=float)
    y_train = np.array([r.y for r in train], dtype=int)
    x_val = np.array([r.x for r in val], dtype=float)
    x_test = np.array([r.x for r in test], dtype=float)

    clf = lgb.LGBMClassifier(
        n_estimators=120,
        learning_rate=0.05,
        max_depth=4,
        num_leaves=15,
        random_state=42,
        verbose=-1,
    )
    clf.fit(x_train, y_train)
    return (
        "lightgbm",
        clf.predict_proba(x_val)[:, 1].tolist(),
        clf.predict_proba(x_test)[:, 1].tolist(),
    )


def average_precision(y_true: list[int], y_score: list[float]) -> float:
    paired = sorted(zip(y_score, y_true, strict=True), key=lambda p: p[0], reverse=True)
    total_pos = sum(y_true)
    if total_pos == 0:
        return 0.0
    tp = 0
    ap_sum = 0.0
    for idx, (_, label) in enumerate(paired, start=1):
        if label == 1:
            tp += 1
            ap_sum += tp / idx
    return ap_sum / total_pos


def roc_auc(y_true: list[int], y_score: list[float]) -> float:
    pos = [s for s, y in zip(y_score, y_true, strict=True) if y == 1]
    neg = [s for s, y in zip(y_score, y_true, strict=True) if y == 0]
    if not pos or not neg:
        return 0.5
    wins = 0.0
    for p in pos:
        for n in neg:
            if p > n:
                wins += 1.0
            elif p == n:
                wins += 0.5
    return wins / (len(pos) * len(neg))


def metrics_at_threshold(
    y_true: list[int],
    y_score: list[float],
    threshold: float,
    span_days: float,
) -> dict[str, float]:
    tp = sum(1 for y, s in zip(y_true, y_score, strict=True) if y == 1 and s >= threshold)
    fp = sum(1 for y, s in zip(y_true, y_score, strict=True) if y == 0 and s >= threshold)
    fn = sum(1 for y, s in zip(y_true, y_score, strict=True) if y == 1 and s < threshold)
    precision = tp / max(1, tp + fp)
    recall = tp / max(1, tp + fn)
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    return {
        "threshold": round(threshold, 2),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "false_alarms_per_day": round(fp / max(1.0, span_days), 2),
    }


def tune_threshold_with_alert_budget(
    y_val: list[int],
    val_scores: list[float],
    val_days: float,
    max_false_alarms_per_day: float = 2.0,
) -> tuple[float, float]:
    """Return (best_f1_threshold, alert_budget_threshold) tuned ONLY on validation."""
    best_f1_th = 0.30
    best_f1 = -1.0
    budget_th = 0.85
    best_budget_recall = -1.0

    for step in range(10, 96, 2):
        th = step / 100.0
        m = metrics_at_threshold(y_val, val_scores, th, val_days)
        if m["f1"] > best_f1:
            best_f1 = m["f1"]
            best_f1_th = th
        if m["false_alarms_per_day"] <= max_false_alarms_per_day and m["recall"] >= best_budget_recall:
            if m["recall"] > best_budget_recall or th > budget_th:
                best_budget_recall = m["recall"]
                budget_th = th

    return best_f1_th, budget_th


def evaluate_model(
    name: str,
    notes: str,
    y_val: list[int],
    val_scores: list[float],
    y_test: list[int],
    test_scores: list[float],
    val_days: float,
    test_days: float,
    alert_budget: float = 2.0,
) -> dict[str, Any]:
    f1_th, budget_th = tune_threshold_with_alert_budget(y_val, val_scores, val_days, alert_budget)
    return {
        "model": name,
        "notes": notes,
        "pr_auc": round(average_precision(y_test, test_scores), 4),
        "roc_auc": round(roc_auc(y_test, test_scores), 4),
        "unconstrained_f1": metrics_at_threshold(y_test, test_scores, f1_th, test_days),
        "alert_budget": metrics_at_threshold(y_test, test_scores, budget_th, test_days),
    }


def main() -> int:
    data_path = ML_DIR / "synthetic_events.jsonl"
    if not data_path.exists():
        print(f"Missing {data_path}. Run python ml/generate_synthetic.py first.", file=sys.stderr)
        return 1

    events = load_privacy_checked_events(data_path)
    dataset = build_temporal_features(events)
    train, val, test = chronological_split(dataset)
    dq = run_data_quality_checks(train, val, test)
    if not dq["passed"]:
        print(json.dumps({"data_quality": dq}, indent=2), file=sys.stderr)
        return 1

    y_val = [r.y for r in val]
    y_test = [r.y for r in test]
    val_days = max(1.0, (val[-1].ts - val[0].ts).total_seconds() / 86400.0)
    test_days = max(1.0, (test[-1].ts - test[0].ts).total_seconds() / 86400.0)
    alert_budget = 2.0

    # 1. Rule Baseline
    rule_val = _rule_baseline_scores(val)
    rule_test = _rule_baseline_scores(test)

    # 2. L2 Logistic Regression
    lr_weights, lr_bias = fit_logistic_regression(train)
    lr_val = predict_logreg(val, lr_weights, lr_bias)
    lr_test = predict_logreg(test, lr_weights, lr_bias)

    # 3. LightGBM (if installed) else pure-Python AdaBoost Decision Stumps
    lgb_out = _try_lightgbm(train, val, test)
    if lgb_out is not None:
        ens_name, ens_val, ens_test = lgb_out
        ens_notes = "Gradient-boosted trees (installed LightGBM)"
    else:
        stumps = fit_adaboost_stumps(train)
        ens_name = "adaboost_stumps_pure_python"
        ens_val = predict_adaboost_stumps(val, stumps)
        ens_test = predict_adaboost_stumps(test, stumps)
        ens_notes = "18-stump boosted ensemble (zero-dep fallback)"

    comparison = [
        evaluate_model(
            "rule_baseline",
            "Heuristic baseline (no training)",
            y_val,
            rule_val,
            y_test,
            rule_test,
            val_days,
            test_days,
            alert_budget,
        ),
        evaluate_model(
            "logistic_regression_l2",
            "Causal L2 logistic regression (deployed in harness)",
            y_val,
            lr_val,
            y_test,
            lr_test,
            val_days,
            test_days,
            alert_budget,
        ),
        evaluate_model(
            ens_name,
            ens_notes,
            y_val,
            ens_val,
            y_test,
            ens_test,
            val_days,
            test_days,
            alert_budget,
        ),
    ]

    lr_budget_th = comparison[1]["alert_budget"]["threshold"]
    feature_means = [
        round(sum(r.x[j] for r in train) / len(train), 5) for j in range(len(FEATURE_NAMES))
    ]
    top_features = sorted(
        zip(FEATURE_NAMES, [round(w, 4) for w in lr_weights], strict=True),
        key=lambda item: abs(item[1]),
        reverse=True,
    )[:5]

    model_artifact: dict[str, Any] = {
        "model_version": "v1.0.0",
        "model_type": "logistic_regression_l2",
        "target": "next_event_risk_window",
        "trained_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "feature_names": FEATURE_NAMES,
        "feature_means": feature_means,
        "weights": [round(w, 6) for w in lr_weights],
        "bias": round(lr_bias, 6),
        "alert_budget_max_fp_per_day": alert_budget,
        "recommended_threshold": lr_budget_th,
        "test_pr_auc": comparison[1]["pr_auc"],
        "test_roc_auc": comparison[1]["roc_auc"],
        "top_weighted_features": [{"feature": name, "weight": w} for name, w in top_features],
    }

    comparison_artifact: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "target": "next_event_risk_window",
        "alert_budget_max_fp_per_day": alert_budget,
        "data_quality": dq,
        "models": comparison,
    }

    artifacts_dir = ML_DIR / "artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    (artifacts_dir / "model_v1.json").write_text(json.dumps(model_artifact, indent=2), encoding="utf-8")
    (artifacts_dir / "model_comparison.json").write_text(json.dumps(comparison_artifact, indent=2), encoding="utf-8")
    # Keep eval_report.json updated for backwards compatibility
    (artifacts_dir / "eval_report.json").write_text(json.dumps(comparison_artifact, indent=2), encoding="utf-8")

    print(json.dumps(comparison_artifact, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
