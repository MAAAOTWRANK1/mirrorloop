"""Generate realistic synthetic privacy-safe behavioral telemetry (JSONL).

Used for local dev, ML prototyping, and the public recruiter Demo Mode so real
personal logs are never exposed.
"""

from __future__ import annotations

import argparse
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

CATEGORIES = ["coding", "study", "browser", "social", "video", "chat", "other"]


def generate_events(days: int = 30, seed: int = 42) -> list[dict]:
    rng = random.Random(seed)
    start = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) - timedelta(days=days)
    events: list[dict] = []

    for day in range(days):
        daily_fatigue = 0.0
        small_win_logged = False
        for hour in range(24):
            is_night = hour >= 23 or hour <= 5
            if 1 <= hour <= 6 and rng.random() < 0.85:
                continue  # asleep most nights

            # Simulate 2-4 bucketed windows per active hour
            for _ in range(rng.randint(2, 4)):
                minute = rng.randint(0, 59)
                ts = start + timedelta(days=day, hours=hour, minutes=minute)

                if is_night:
                    category = rng.choices(["browser", "social", "video", "chat"], weights=[4, 3, 2, 1])[0]
                    switch_count = rng.randint(4, 14)
                    mood = rng.choices(["bored", "lonely", "tired", None], weights=[3, 3, 3, 2])[0]
                    incognito = rng.random() < 0.28
                elif 9 <= hour <= 17:
                    if daily_fatigue > 0.7 or rng.random() < 0.25:
                        category = rng.choices(["social", "video", "browser", "chat"], weights=[3, 3, 2, 2])[0]
                        switch_count = rng.randint(5, 12)
                        mood = rng.choices(["stuck", "tired", "bored", None], weights=[4, 3, 2, 2])[0]
                        incognito = rng.random() < 0.06
                    else:
                        category = rng.choices(["coding", "study", "browser"], weights=[5, 3, 1])[0]
                        switch_count = rng.randint(0, 4)
                        mood = rng.choices(["focused", None], weights=[2, 3])[0]
                        daily_fatigue += 0.05
                        incognito = False
                else:
                    category = rng.choices(CATEGORIES, weights=[2, 1, 2, 3, 3, 2, 1])[0]
                    switch_count = rng.randint(2, 9)
                    mood = rng.choices(["bored", "tired", "focused", None], weights=[2, 2, 1, 4])[0]
                    incognito = rng.random() < 0.10

                event_tag = None
                if incognito and rng.random() < 0.35:
                    event_tag = "slip_reset"
                elif switch_count >= 9 and rng.random() < 0.25:
                    event_tag = "urge"
                elif not small_win_logged and category in ("coding", "study") and 10 <= hour <= 20:
                    event_tag = "small_win_done"
                    small_win_logged = True

                events.append(
                    {
                        "device_type": "android" if (is_night or rng.random() < 0.65) else "desktop_chrome",
                        "ts_bucket": ts.isoformat().replace("+00:00", "Z"),
                        "app_category": category,
                        "switch_count": switch_count,
                        "duration_sec": rng.randint(60, 900),
                        "is_night": is_night,
                        "is_incognito_session": incognito,
                        "mood_tap": mood,
                        "event_tag": event_tag,
                    }
                )
    return events


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate synthetic MirrorLoop telemetry.")
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parent / "synthetic_events.jsonl",
    )
    args = parser.parse_args()

    events = generate_events(days=args.days, seed=args.seed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as fh:
        for ev in events:
            fh.write(json.dumps(ev) + "\n")

    night_ratio = sum(1 for e in events if e["is_night"]) / len(events)
    incognito_count = sum(1 for e in events if e["is_incognito_session"])
    wins = sum(1 for e in events if e["event_tag"] == "small_win_done")
    print(
        json.dumps(
            {
                "output": str(args.output),
                "days": args.days,
                "events": len(events),
                "night_ratio": round(night_ratio, 3),
                "incognito_signals": incognito_count,
                "small_wins": wins,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
