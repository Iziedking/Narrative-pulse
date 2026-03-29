import json
from datetime import datetime, timezone
from pathlib import Path
from config import DATA_DIR

HISTORY_FILE = DATA_DIR / "history.json"
LATEST_FILE = DATA_DIR / "latest.json"


def load_history() -> list[dict]:
    if HISTORY_FILE.exists():
        try:
            return json.loads(HISTORY_FILE.read_text())
        except json.JSONDecodeError:
            return []
    return []


def save_snapshot(scored_data: dict):
    history = load_history()
    history.append(scored_data)

    if len(history) > 100:
        history = history[-100:]

    HISTORY_FILE.write_text(json.dumps(history, indent=2))
    LATEST_FILE.write_text(json.dumps(scored_data, indent=2))


def compute_track_record(history: list[dict]) -> list[dict]:
    if len(history) < 2:
        return []

    current = history[-1]
    current_narratives = current.get("narratives", {})

    seen = set()
    records = []

    # Walk from oldest to newest, but skip duplicate (narrative, signal_date) pairs
    for i in range(len(history) - 1):
        past = history[i]
        past_ts = past.get("timestamp", "")
        # Use just the hour-level precision to deduplicate snapshots within the same run
        past_ts_key = past_ts[:13]
        past_narratives = past.get("narratives", {})

        for narrative, past_data in past_narratives.items():
            dedup_key = (narrative, past_ts_key)
            if dedup_key in seen:
                continue
            seen.add(dedup_key)

            current_data = current_narratives.get(narrative, {})
            if not current_data:
                continue

            past_signal = past_data.get("signal", "NEUTRAL")
            past_price = past_data.get("raw", {}).get("avg_price_change_24h", 0)
            current_price_7d = current_data.get("raw", {}).get("avg_price_change_7d", 0)

            if "INFLOW" in past_signal:
                predicted_direction = "up"
                correct = current_price_7d > past_price
            elif "OUTFLOW" in past_signal:
                predicted_direction = "down"
                correct = current_price_7d < past_price
            else:
                continue

            records.append({
                "narrative": narrative,
                "signal_date": past_ts,
                "signal": past_signal,
                "predicted": predicted_direction,
                "price_at_signal": past_price,
                "price_now_7d": current_price_7d,
                "correct": correct,
            })

    return records


def get_accuracy_stats(history: list[dict]) -> dict:
    records = compute_track_record(history)
    if not records:
        return {"total_signals": 0, "correct": 0, "accuracy": 0, "records": []}

    correct = sum(1 for r in records if r["correct"])
    return {
        "total_signals": len(records),
        "correct": correct,
        "accuracy": round(correct / len(records) * 100, 1) if records else 0,
        "records": records[-20:],
    }
