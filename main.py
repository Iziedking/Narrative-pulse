#!/usr/bin/env python3
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import json
import time
import logging
import argparse
from datetime import datetime, timezone

from collectors import nansen, coingecko, dune, lunarcrush
from collectors import prediction_market
from scorer import score_narratives
from history import save_snapshot, load_history, get_accuracy_stats
from telegram import send_alert
from renderer import generate_dashboard
from config import CYCLE_HOURS, DATA_DIR, NARRATIVES

# File logging — persists across cycles for debugging
logging.basicConfig(
    filename=str(DATA_DIR / "run.log"),
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger(__name__)


def _validate_collector(data: dict, required_keys: set, name: str) -> bool:
    if not data:
        log.error("[%s] collect() returned empty data", name)
        return False
    missing = [n for n, v in data.items() if not required_keys.issubset(v.keys())]
    if missing:
        log.warning("[%s] narratives missing keys: %s", name, missing)
    return True


def run_cycle(skip_nansen=False, skip_telegram=False):
    start = time.time()
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    print(f"\n{'='*60}")
    print(f"  NARRATIVE PULSE — cycle starting at {ts}")
    print(f"{'='*60}\n")
    log.info("cycle start — %s", ts)

    narrative_names = list(NARRATIVES.keys())

    if skip_nansen:
        print("[main] skipping nansen (--skip-nansen flag)")
        log.info("skipping nansen")
        nansen_data = {n: {"buy_volume": 0, "sell_volume": 0, "net_flow_usd": 0,
                           "trade_count": 0, "unique_wallets": 0, "tokens_tracked": 0,
                           "holdings_value": 0, "holders_count": 0,
                           "perp_long_volume": 0, "perp_short_volume": 0, "perp_trade_count": 0}
                       for n in narrative_names}
    else:
        nansen_data = nansen.collect()
        _validate_collector(nansen_data, {"buy_volume", "sell_volume", "net_flow_usd"}, "nansen")

    coingecko_data = coingecko.collect()
    _validate_collector(coingecko_data, {"avg_price_change_24h", "avg_price_change_7d"}, "coingecko")

    dune_data = dune.collect()

    social_data = lunarcrush.collect()
    _validate_collector(social_data, {"social_volume", "sentiment"}, "lunarcrush")

    prediction_data = prediction_market.collect()

    print("\n[main] scoring narratives...")
    scored = score_narratives(nansen_data, coingecko_data, dune_data, social_data, prediction_data)

    history = load_history()
    track_record = get_accuracy_stats(history)
    scored["track_record"] = track_record

    save_snapshot(scored)

    print("[main] generating dashboard...")
    generate_dashboard(scored, history)

    if not skip_telegram:
        print("[main] sending telegram alert...")
        sent = send_alert(scored)
        if sent:
            print("[main] telegram alert sent")
            log.info("telegram alert sent")
        else:
            print("[main] telegram alert skipped or failed")
            log.warning("telegram alert failed or skipped")

    elapsed = time.time() - start
    print(f"\n[main] cycle complete in {elapsed:.1f}s")
    print(f"[main] dashboard: data/dashboard.html")
    log.info("cycle complete in %.1fs", elapsed)

    print(f"\n  Top rotations:")
    for item in scored["rankings"][:3]:
        n = item["narrative"]
        s = scored["narratives"][n]
        tag = s.get("rotation_tag", "")
        tag_str = f" [{tag}]" if tag else ""
        print(f"    {item['narrative']}: {item['score']:+.3f} {item['signal']}{tag_str}")

    return scored


def daemon_mode():
    print(f"[daemon] running every {CYCLE_HOURS}h. Ctrl+C to stop.\n")
    while True:
        try:
            run_cycle()
        except Exception as e:
            print(f"[daemon] cycle error: {e}")
            log.error("cycle error: %s", e)
        print(f"\n[daemon] sleeping {CYCLE_HOURS}h until next cycle...\n")
        time.sleep(CYCLE_HOURS * 3600)


def main():
    parser = argparse.ArgumentParser(description="Narrative Pulse — Smart Money Rotation Radar")
    parser.add_argument("--daemon", action="store_true", help=f"Run continuously every {CYCLE_HOURS}h")
    parser.add_argument("--skip-nansen", action="store_true", help="Skip Nansen calls (test with CoinGecko only)")
    parser.add_argument("--skip-telegram", action="store_true", help="Skip Telegram notification")
    parser.add_argument("--json", action="store_true", help="Print scored JSON to stdout")
    args = parser.parse_args()

    if args.daemon:
        daemon_mode()
    else:
        scored = run_cycle(skip_nansen=args.skip_nansen, skip_telegram=args.skip_telegram)
        if args.json:
            print(json.dumps(scored, indent=2, default=str))


if __name__ == "__main__":
    main()
