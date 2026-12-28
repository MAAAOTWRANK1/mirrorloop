import sys
from pathlib import Path

import pytest

ML_DIR = Path(__file__).resolve().parent.parent.parent / "ml"
sys.path.insert(0, str(ML_DIR))

from features import (  # noqa: E402
    build_temporal_features,
    chronological_split,
    load_privacy_checked_events,
    run_data_quality_checks,
)


def test_privacy_rejects_raw_url(tmp_path: Path) -> None:
    bad_file = tmp_path / "bad.jsonl"
    bad_file.write_text(
        '{"ts_bucket":"2027-01-01T00:00:00Z","url":"https://x.com"}\n', encoding="utf-8"
    )
    with pytest.raises(ValueError, match="Privacy violation"):
        load_privacy_checked_events(bad_file)


def test_temporal_pipeline_zero_leakage() -> None:
    sample_events = [
        {
            "ts_bucket": f"2027-01-01T{h:02d}:00:00Z",
            "app_category": "coding" if h % 2 == 0 else "social",
            "switch_count": h % 10,
            "duration_sec": 300,
            "is_night": h >= 23 or h <= 5,
            "is_incognito_session": h == 23,
            "mood_tap": "focused" if h < 18 else "tired",
            "event_tag": "urge" if h == 22 else None,
        }
        for h in range(24)
    ]
    rows = build_temporal_features(sample_events)
    assert len(rows) == 23
    train, val, test = chronological_split(rows)
    dq = run_data_quality_checks(train, val, test)
    assert dq["passed"] is True
    assert dq["chronological_split_ok"] is True
    assert -1.0 <= rows[0].x[0] <= 1.0  # hour_sin
    assert -1.0 <= rows[0].x[1] <= 1.0  # hour_cos
