"""Safe loader and SHAP-lite attribution scorer for `ml/artifacts/model_v1.json`."""

from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.harness.contracts import AgentState

DRIFT_CATEGORIES = frozenset({"social", "video", "browser", "chat"})
RISK_MOODS = frozenset({"bored", "stuck", "tired", "lonely"})

DEFAULT_ARTIFACT_PATH = Path(__file__).resolve().parent / "model_v1.json"
FALLBACK_ARTIFACT_PATH = Path(__file__).resolve().parents[3] / "ml" / "artifacts" / "model_v1.json"


def _sigmoid(z: float) -> float:
    z = max(-30.0, min(30.0, z))
    return 1.0 / (1.0 + math.exp(-z))


@lru_cache(maxsize=1)
def load_model_artifact(path_str: str | None = None) -> dict[str, Any] | None:
    candidates = [Path(path_str)] if path_str else [DEFAULT_ARTIFACT_PATH, FALLBACK_ARTIFACT_PATH]
    for target in candidates:
        if not target.exists():
            continue
        try:
            data = json.loads(target.read_text(encoding="utf-8"))
            if all(k in data for k in ("feature_names", "weights", "bias", "model_version")):
                return data
        except (OSError, json.JSONDecodeError):
            continue
    return None


def state_to_feature_vector(state: AgentState) -> list[float]:
    angle = 2.0 * math.pi * (state.hour_local / 24.0)
    is_night = 1.0 if (state.hour_local >= 23 or state.hour_local <= 5) else 0.0
    is_weekend = 0.0
    sw_norm = min(1.0, state.recent_switches_10m / 15.0)
    dur_norm = min(1.0, (state.active_focus_minutes_today / 60.0) / 15.0)
    cats = state.recent_categories or []
    is_drift = (
        1.0
        if (cats and cats[-1] in DRIFT_CATEGORIES)
        else (1.0 if state.recent_switches_10m >= 6 else 0.0)
    )
    drift_ratio = (
        sum(1 for c in cats if c in DRIFT_CATEGORIES) / len(cats)
        if cats
        else (0.6 if is_drift >= 0.5 else 0.2)
    )
    mood_risk = 1.0 if state.mood_tap in RISK_MOODS else 0.0
    mood_focused = 1.0 if state.mood_tap == "focused" else 0.0
    incog_lag = 1.0 if state.recent_incognito_flag else 0.0
    gap_norm = min(1.0, (state.minutes_since_last_alert or 45) / 120.0)

    return [
        math.sin(angle),
        math.cos(angle),
        is_night,
        is_weekend,
        sw_norm,
        sw_norm,
        dur_norm,
        is_drift,
        drift_ratio,
        mood_risk,
        mood_focused,
        incog_lag,
        gap_norm,
    ]


def score_with_ml_model(state: AgentState) -> dict[str, Any] | None:
    artifact = load_model_artifact()
    if artifact is None:
        return None

    names: list[str] = artifact["feature_names"]
    weights: list[float] = artifact["weights"]
    means: list[float] = artifact.get("feature_means") or [0.0] * len(names)
    bias = float(artifact["bias"])
    vec = state_to_feature_vector(state)
    if len(vec) != len(weights):
        return None

    z = bias + sum(w * x for w, x in zip(weights, vec, strict=True))
    prob = round(_sigmoid(z), 4)

    # SHAP-lite linear attribution: w_i * (x_i - E[x_i])
    contribs = [
        {"feature": name, "contribution": round(w * (x - m), 4)}
        for name, w, x, m in zip(names, weights, vec, means, strict=True)
    ]
    contribs.sort(key=lambda item: abs(item["contribution"]), reverse=True)
    return {
        "ml_probability": prob,
        "ml_threshold": float(artifact.get("recommended_threshold", 0.32)),
        "model_source": f"{artifact['model_type']}@{artifact['model_version']}",
        "top_attributions": contribs[:3],
    }
