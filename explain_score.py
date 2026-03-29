#!/usr/bin/env python3
"""Print a plain-English breakdown of what drives each narrative's score."""
import json, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

with open("data/latest.json") as f:
    d = json.load(f)

WEIGHTS = {
    "flow_signal":        0.22,
    "early_rotation":     0.22,
    "holdings_signal":    0.08,
    "prediction_signal":  0.08,
    "price_momentum":     0.10,
    "pressure_signal":    0.08,
    "social_signal":      0.10,
    "sentiment_signal":   0.08,
    "wallet_signal":      0.04,
}

def fmt(v):
    if abs(v) >= 1_000_000:
        return f"${v/1_000_000:.1f}M"
    if abs(v) >= 1_000:
        return f"${v/1_000:.1f}K"
    return f"${v:.0f}"

print("=" * 70)
print("ALL NARRATIVES — RAW NANSEN SIGNAL (live data)")
print("=" * 70)
print(f"  {'Narrative':12s}  {'Net Flow':>10s}  {'Buys':>9s}  {'Sells':>9s}  {'Trades':>6s}  {'Holdings':>10s}")
for name, data in sorted(d["narratives"].items(), key=lambda x: x[1]["composite_score"], reverse=True):
    r = data["raw"]
    print(f"  {name:12s}  {fmt(r['net_flow_usd']):>10s}  {fmt(r['buy_volume']):>9s}  {fmt(r['sell_volume']):>9s}  {r['trade_count']:>6d}  {fmt(r['holdings_value']):>10s}")

print()
print("=" * 70)
print("AI SCORE BREAKDOWN — what is +0.362?")
print("=" * 70)

ai = d["narratives"]["AI"]
raw = ai["raw"]
comps = ai["components"]

print(f"\n  COMPOSITE: {ai['composite_score']:+.3f}  |  Signal: {ai['signal']}")
print(f"  Rotation intensity: {ai['rotation_intensity']:+.2f} sigma vs all narratives")
print(f"  Cross-narrative tag: {ai.get('cross_narrative_tag') or 'none'}")

print(f"\n  {'Component':24s}  {'Value':>7s}  {'Weight':>6s}  {'Points':>8s}  What it represents")
print(f"  {'-'*24}  {'-'*7}  {'-'*6}  {'-'*8}  {'-'*30}")
for k, w in WEIGHTS.items():
    v = comps.get(k, 0)
    pts = v * w
    print(f"  {k:24s}  {v:>+7.3f}   {int(w*100):3d}%   {pts:>+8.4f}")

print(f"\n  RAW DATA BEHIND THOSE COMPONENTS:")
buy = raw["buy_volume"]
sell = raw["sell_volume"]
total_trade = buy + sell
ratio = buy / total_trade * 100 if total_trade > 0 else 0
print(f"    flow_signal=+1.000  =>  net_flow={fmt(raw['net_flow_usd'])} (highest of all 9 narratives,")
print(f"                            even though absolute number is small — it's relative)")
print(f"    early_rotation=+0.8 =>  SM flowing in while price is {raw['avg_price_change_24h']:+.2f}%")
print(f"                            (Nansen pattern: buy before price reacts)")
print(f"    holdings={fmt(raw['holdings_value'])}  holders={raw['holders_count']} wallets")
print(f"    holdings_signal NEG =>  AI holdings < max-holdings narrative when normalized")
print(f"    prediction_signal   =>  Polymarket YES probability = {raw['prediction_prob']:.0%}")
print(f"                            ({raw['prediction_markets']} markets — currently BEARISH on AI)")
print(f"    price momentum NEG  =>  {raw['avg_price_change_24h']:+.2f}% (24h)  {raw['avg_price_change_7d']:+.2f}% (7d)")
print(f"    pressure_signal     =>  {ratio:.0f}% of AI DEX trades were BUYS ({raw['trade_count']} trades total)")
print(f"    social (CoinGecko proxy): volume={raw['social_volume']:,}  sentiment={raw['social_sentiment']}")
print(f"    unique_wallets={raw['unique_wallets']}  (capped at 20 for full score)")

print(f"\n  HONEST ASSESSMENT:")
print(f"    - flow_signal and early_rotation together = +0.352 of the +0.362 score")
print(f"    - Both are driven by net_flow={fmt(raw['net_flow_usd'])} — a SMALL absolute number")
print(f"    - It scores +1.0 only because all other narratives have lower/negative flows")
print(f"    - Everything else (prediction, holdings, price, social) is slightly negative")
print(f"    - This is a WEAK inflow signal — real confidence needs consistent data across cycles")

print()
print("=" * 70)
print("WHAT WOULD MAKE A STRONG SIGNAL?")
print("=" * 70)
print("  - net_flow in $100K-$10M range (not $7K)")
print("  - Multiple chains reporting consistent inflow (not just 1)")
print("  - holdings_value growing cycle over cycle")
print("  - Polymarket probability > 70% on AI-specific markets")
print("  - price_momentum aligning (SM usually leads price by 1-3 days)")
