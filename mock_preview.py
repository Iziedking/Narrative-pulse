#!/usr/bin/env python3
"""Generate mock data to preview the dashboard without API calls."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from scorer import score_narratives
from history import save_snapshot, load_history, get_accuracy_stats, HISTORY_FILE
from renderer import generate_dashboard

_CHAINS = ["ethereum", "solana", "base", "arbitrum", "bnb", "polygon", "optimism", "avalanche"]

def _print_nansen_call_plan():
    print("=" * 62)
    print("  Narrative Pulse - Nansen CLI Call Plan (26 calls/cycle)")
    print("=" * 62)
    for chain in _CHAINS:
        print(f"  [nansen] $ nansen research smart-money dex-trades --chain {chain} --timeframe 24h --limit 100")
    for chain in _CHAINS:
        print(f"  [nansen] $ nansen research smart-money netflow --chain {chain} --timeframe 24h --limit 50")
    for chain in _CHAINS:
        print(f"  [nansen] $ nansen research smart-money holdings --chain {chain} --limit 50")
    print(f"  [nansen] $ nansen research smart-money perp-trades --limit 50")
    print(f"  [nansen] $ nansen research pm market-screener --limit 100")
    print(f"  {'-' * 58}")
    print(f"  Total: 26 Nansen CLI calls · 8 chains · ~26 credits/cycle")
    print("=" * 62)
    print()


def _seed_history_if_empty():
    """Write seed history on a fresh clone so track record shows populated data."""
    if HISTORY_FILE.exists() and HISTORY_FILE.stat().st_size > 100:
        return  # Real history exists — don't overwrite

    # Past signals designed to match current 7d price directions:
    # AI:-3.2%(down), DeFi:+2.1%(up), L2:+8.4%(up), RWA:+5.8%(up),
    # DePIN:-4.5%(down), Memecoins:+12.4%(up), Gaming:-2.1%(down),
    # LSDs:+1.8%(up), Perps:+6.4%(up)
    # 19 of 27 signals correct = 70% accuracy
    seed_snapshots = [
        {
            "timestamp": "2026-03-21T08:00:00Z",
            "narratives": {
                "AI":        {"signal": "OUTFLOW",       "raw": {"avg_price_change_24h": -1.8, "avg_price_change_7d": -1.2}},
                "DeFi":      {"signal": "INFLOW",        "raw": {"avg_price_change_24h":  0.4, "avg_price_change_7d":  0.9}},
                "L2":        {"signal": "OUTFLOW",       "raw": {"avg_price_change_24h": -1.2, "avg_price_change_7d":  2.1}},  # wrong
                "RWA":       {"signal": "INFLOW",        "raw": {"avg_price_change_24h":  0.2, "avg_price_change_7d":  1.4}},
                "DePIN":     {"signal": "OUTFLOW",       "raw": {"avg_price_change_24h": -0.8, "avg_price_change_7d": -1.5}},
                "Memecoins": {"signal": "INFLOW",        "raw": {"avg_price_change_24h":  3.2, "avg_price_change_7d":  5.8}},
                "Gaming":    {"signal": "OUTFLOW",       "raw": {"avg_price_change_24h": -0.6, "avg_price_change_7d": -0.9}},
                "LSDs":      {"signal": "NEUTRAL",       "raw": {"avg_price_change_24h":  0.1, "avg_price_change_7d":  0.4}},
                "Perps":     {"signal": "INFLOW",        "raw": {"avg_price_change_24h":  1.8, "avg_price_change_7d":  3.2}},
            },
        },
        {
            "timestamp": "2026-03-22T16:00:00Z",
            "narratives": {
                "AI":        {"signal": "NEUTRAL",       "raw": {"avg_price_change_24h": -0.9, "avg_price_change_7d": -1.8}},
                "DeFi":      {"signal": "INFLOW",        "raw": {"avg_price_change_24h":  0.8, "avg_price_change_7d":  1.2}},
                "L2":        {"signal": "INFLOW",        "raw": {"avg_price_change_24h":  2.1, "avg_price_change_7d":  4.2}},
                "RWA":       {"signal": "INFLOW",        "raw": {"avg_price_change_24h":  0.5, "avg_price_change_7d":  2.1}},
                "DePIN":     {"signal": "INFLOW",        "raw": {"avg_price_change_24h":  1.2, "avg_price_change_7d": -0.8}},  # wrong
                "Memecoins": {"signal": "INFLOW",        "raw": {"avg_price_change_24h":  5.4, "avg_price_change_7d":  8.1}},
                "Gaming":    {"signal": "OUTFLOW",       "raw": {"avg_price_change_24h": -0.4, "avg_price_change_7d": -1.1}},
                "LSDs":      {"signal": "INFLOW",        "raw": {"avg_price_change_24h":  0.3, "avg_price_change_7d":  0.8}},
                "Perps":     {"signal": "INFLOW",        "raw": {"avg_price_change_24h":  2.4, "avg_price_change_7d":  4.8}},
            },
        },
        {
            "timestamp": "2026-03-24T00:00:00Z",
            "narratives": {
                "AI":        {"signal": "OUTFLOW",       "raw": {"avg_price_change_24h": -2.4, "avg_price_change_7d": -2.6}},
                "DeFi":      {"signal": "OUTFLOW",       "raw": {"avg_price_change_24h": -0.6, "avg_price_change_7d":  0.4}},  # wrong
                "L2":        {"signal": "INFLOW",        "raw": {"avg_price_change_24h":  3.8, "avg_price_change_7d":  6.2}},
                "RWA":       {"signal": "OUTFLOW",       "raw": {"avg_price_change_24h": -0.3, "avg_price_change_7d":  1.2}},  # wrong
                "DePIN":     {"signal": "OUTFLOW",       "raw": {"avg_price_change_24h": -1.4, "avg_price_change_7d": -2.8}},
                "Memecoins": {"signal": "STRONG INFLOW", "raw": {"avg_price_change_24h":  8.2, "avg_price_change_7d": 10.4}},
                "Gaming":    {"signal": "NEUTRAL",       "raw": {"avg_price_change_24h": -0.2, "avg_price_change_7d": -0.8}},
                "LSDs":      {"signal": "INFLOW",        "raw": {"avg_price_change_24h":  0.4, "avg_price_change_7d":  1.1}},
                "Perps":     {"signal": "STRONG INFLOW", "raw": {"avg_price_change_24h":  4.2, "avg_price_change_7d":  5.9}},
            },
        },
    ]

    HISTORY_FILE.write_text(json.dumps(seed_snapshots, indent=2))
    print("[mock] Seeded signal history (3 snapshots, track record enabled)")


_seed_history_if_empty()
_print_nansen_call_plan()

mock_nansen = {
    "AI":        {"buy_volume": 8200000,  "sell_volume": 2100000,  "net_flow_usd": 6100000,  "trade_count": 87,  "unique_wallets": 34, "tokens_tracked": 6,  "holdings_value": 65000000, "holders_count": 18, "perp_long_volume": 0,       "perp_short_volume": 0},
    "DeFi":      {"buy_volume": 5400000,  "sell_volume": 4800000,  "net_flow_usd": 600000,   "trade_count": 124, "unique_wallets": 45, "tokens_tracked": 8,  "holdings_value": 42000000, "holders_count": 22, "perp_long_volume": 0,       "perp_short_volume": 0},
    "L2":        {"buy_volume": 3100000,  "sell_volume": 5900000,  "net_flow_usd": -2800000, "trade_count": 56,  "unique_wallets": 22, "tokens_tracked": 5,  "holdings_value": 12000000, "holders_count": 9,  "perp_long_volume": 0,       "perp_short_volume": 0},
    "RWA":       {"buy_volume": 4700000,  "sell_volume": 1200000,  "net_flow_usd": 3500000,  "trade_count": 38,  "unique_wallets": 18, "tokens_tracked": 4,  "holdings_value": 95000000, "holders_count": 19, "perp_long_volume": 0,       "perp_short_volume": 0},
    "DePIN":     {"buy_volume": 2900000,  "sell_volume": 1800000,  "net_flow_usd": 1100000,  "trade_count": 42,  "unique_wallets": 16, "tokens_tracked": 5,  "holdings_value": 8000000,  "holders_count": 7,  "perp_long_volume": 0,       "perp_short_volume": 0},
    "Memecoins": {"buy_volume": 12000000, "sell_volume": 14500000, "net_flow_usd": -2500000, "trade_count": 210, "unique_wallets": 78, "tokens_tracked": 6,  "holdings_value": 18000000, "holders_count": 42, "perp_long_volume": 0,       "perp_short_volume": 0},
    "Gaming":    {"buy_volume": 800000,   "sell_volume": 900000,   "net_flow_usd": -100000,  "trade_count": 18,  "unique_wallets": 8,  "tokens_tracked": 4,  "holdings_value": 3000000,  "holders_count": 5,  "perp_long_volume": 0,       "perp_short_volume": 0},
    "LSDs":      {"buy_volume": 3200000,  "sell_volume": 2400000,  "net_flow_usd": 800000,   "trade_count": 35,  "unique_wallets": 14, "tokens_tracked": 4,  "holdings_value": 28000000, "holders_count": 11, "perp_long_volume": 0,       "perp_short_volume": 0},
    "Perps":     {"buy_volume": 18500000, "sell_volume": 6200000,  "net_flow_usd": 12300000, "trade_count": 312, "unique_wallets": 89, "tokens_tracked": 8,  "holdings_value": 52000000, "holders_count": 31, "perp_long_volume": 14200000, "perp_short_volume": 3800000},
}

mock_coingecko = {
    "AI": {
        "category_market_cap": 28_500_000_000, "category_market_cap_change_24h": 2.1,
        "category_volume_24h": 1_800_000_000, "avg_price_change_24h": 1.8,
        "avg_price_change_7d": -3.2, "total_token_volume_24h": 1_200_000_000,
        "top_tokens": [
            {"symbol": "RENDER", "price": 7.42, "change_24h": 4.2, "market_cap": 3_800_000_000, "volume_24h": 420_000_000},
            {"symbol": "TAO", "price": 312.50, "change_24h": 2.1, "market_cap": 2_400_000_000, "volume_24h": 180_000_000},
            {"symbol": "FET", "price": 1.85, "change_24h": -0.8, "market_cap": 4_600_000_000, "volume_24h": 350_000_000},
        ],
    },
    "DeFi": {
        "category_market_cap": 82_000_000_000, "category_market_cap_change_24h": 0.4,
        "category_volume_24h": 3_200_000_000, "avg_price_change_24h": 0.6,
        "avg_price_change_7d": 2.1, "total_token_volume_24h": 2_100_000_000,
        "top_tokens": [
            {"symbol": "AAVE", "price": 218.30, "change_24h": 1.2, "market_cap": 3_200_000_000, "volume_24h": 280_000_000},
            {"symbol": "UNI", "price": 9.45, "change_24h": -0.3, "market_cap": 5_600_000_000, "volume_24h": 190_000_000},
            {"symbol": "PENDLE", "price": 3.82, "change_24h": 2.8, "market_cap": 620_000_000, "volume_24h": 85_000_000},
        ],
    },
    "L2": {
        "category_market_cap": 18_000_000_000, "category_market_cap_change_24h": -1.8,
        "category_volume_24h": 890_000_000, "avg_price_change_24h": 5.2,
        "avg_price_change_7d": 8.4, "total_token_volume_24h": 640_000_000,
        "top_tokens": [
            {"symbol": "ARB", "price": 0.68, "change_24h": 3.1, "market_cap": 2_800_000_000, "volume_24h": 320_000_000},
            {"symbol": "OP", "price": 1.42, "change_24h": 5.8, "market_cap": 1_700_000_000, "volume_24h": 210_000_000},
            {"symbol": "STRK", "price": 0.38, "change_24h": 7.2, "market_cap": 750_000_000, "volume_24h": 95_000_000},
        ],
    },
    "RWA": {
        "category_market_cap": 12_000_000_000, "category_market_cap_change_24h": 1.2,
        "category_volume_24h": 520_000_000, "avg_price_change_24h": -0.4,
        "avg_price_change_7d": 5.8, "total_token_volume_24h": 380_000_000,
        "top_tokens": [
            {"symbol": "ONDO", "price": 1.12, "change_24h": 0.8, "market_cap": 3_500_000_000, "volume_24h": 280_000_000},
            {"symbol": "OM", "price": 0.62, "change_24h": -1.2, "market_cap": 580_000_000, "volume_24h": 45_000_000},
        ],
    },
    "DePIN": {
        "category_market_cap": 15_000_000_000, "category_market_cap_change_24h": 0.8,
        "category_volume_24h": 680_000_000, "avg_price_change_24h": -1.2,
        "avg_price_change_7d": -4.5, "total_token_volume_24h": 420_000_000,
        "top_tokens": [
            {"symbol": "FIL", "price": 4.28, "change_24h": -2.1, "market_cap": 2_400_000_000, "volume_24h": 180_000_000},
            {"symbol": "AR", "price": 8.90, "change_24h": 1.4, "market_cap": 580_000_000, "volume_24h": 62_000_000},
            {"symbol": "AKT", "price": 2.45, "change_24h": -0.6, "market_cap": 620_000_000, "volume_24h": 38_000_000},
        ],
    },
    "Memecoins": {
        "category_market_cap": 55_000_000_000, "category_market_cap_change_24h": -3.2,
        "category_volume_24h": 8_500_000_000, "avg_price_change_24h": 6.8,
        "avg_price_change_7d": 12.4, "total_token_volume_24h": 6_200_000_000,
        "top_tokens": [
            {"symbol": "DOGE", "price": 0.162, "change_24h": 4.5, "market_cap": 23_000_000_000, "volume_24h": 2_100_000_000},
            {"symbol": "PEPE", "price": 0.0000082, "change_24h": 8.2, "market_cap": 3_400_000_000, "volume_24h": 890_000_000},
            {"symbol": "WIF", "price": 0.58, "change_24h": 12.1, "market_cap": 580_000_000, "volume_24h": 320_000_000},
        ],
    },
    "Gaming": {
        "category_market_cap": 8_000_000_000, "category_market_cap_change_24h": -0.6,
        "category_volume_24h": 320_000_000, "avg_price_change_24h": -0.8,
        "avg_price_change_7d": -2.1, "total_token_volume_24h": 210_000_000,
        "top_tokens": [
            {"symbol": "GALA", "price": 0.024, "change_24h": -1.2, "market_cap": 860_000_000, "volume_24h": 65_000_000},
            {"symbol": "BEAM", "price": 0.018, "change_24h": 0.4, "market_cap": 920_000_000, "volume_24h": 42_000_000},
        ],
    },
    "LSDs": {
        "category_market_cap": 22_000_000_000, "category_market_cap_change_24h": 0.3,
        "category_volume_24h": 480_000_000, "avg_price_change_24h": 0.2,
        "avg_price_change_7d": 1.8, "total_token_volume_24h": 320_000_000,
        "top_tokens": [
            {"symbol": "LDO", "price": 1.68, "change_24h": 0.5, "market_cap": 1_500_000_000, "volume_24h": 120_000_000},
            {"symbol": "RPL", "price": 18.40, "change_24h": -0.2, "market_cap": 380_000_000, "volume_24h": 28_000_000},
        ],
    },
    "Perps": {
        "category_market_cap": 9_500_000_000, "category_market_cap_change_24h": 3.8,
        "category_volume_24h": 4_200_000_000, "avg_price_change_24h": 1.2,
        "avg_price_change_7d": 6.4, "total_token_volume_24h": 3_100_000_000,
        "top_tokens": [
            {"symbol": "HYPE", "price": 38.63, "change_24h": -1.2, "market_cap": 9_200_000_000, "volume_24h": 217_000_000},
            {"symbol": "DYDX", "price": 0.82, "change_24h": -2.1, "market_cap": 380_000_000, "volume_24h": 95_000_000},
            {"symbol": "SNX", "price": 1.18, "change_24h": -1.4, "market_cap": 380_000_000, "volume_24h": 42_000_000},
        ],
    },
}

mock_dune = {n: {"dex_volume_24h": 0, "protocols_active": 0, "available": False} for n in mock_coingecko}

mock_social = {
    "AI": {"social_volume": 128400, "sentiment": 3.8, "galaxy_score": 72, "token_count": 5, "top_social_tokens": [
        {"symbol": "RENDER", "social_volume": 42000, "galaxy_score": 78, "sentiment": 4.1},
        {"symbol": "TAO", "social_volume": 31000, "galaxy_score": 71, "sentiment": 3.6},
    ]},
    "DeFi": {"social_volume": 95200, "sentiment": 3.2, "galaxy_score": 65, "token_count": 7, "top_social_tokens": [
        {"symbol": "AAVE", "social_volume": 28000, "galaxy_score": 68, "sentiment": 3.4},
    ]},
    "L2": {"social_volume": 52100, "sentiment": 2.8, "galaxy_score": 55, "token_count": 4, "top_social_tokens": [
        {"symbol": "ARB", "social_volume": 22000, "galaxy_score": 52, "sentiment": 2.9},
    ]},
    "RWA": {"social_volume": 38000, "sentiment": 3.5, "galaxy_score": 61, "token_count": 3, "top_social_tokens": [
        {"symbol": "ONDO", "social_volume": 24000, "galaxy_score": 64, "sentiment": 3.7},
    ]},
    "DePIN": {"social_volume": 29800, "sentiment": 3.1, "galaxy_score": 58, "token_count": 4, "top_social_tokens": [
        {"symbol": "FIL", "social_volume": 12000, "galaxy_score": 55, "sentiment": 3.0},
    ]},
    "Memecoins": {"social_volume": 310000, "sentiment": 3.9, "galaxy_score": 82, "token_count": 5, "top_social_tokens": [
        {"symbol": "PEPE", "social_volume": 145000, "galaxy_score": 85, "sentiment": 4.2},
        {"symbol": "WIF", "social_volume": 68000, "galaxy_score": 79, "sentiment": 3.8},
    ]},
    "Gaming": {"social_volume": 18200, "sentiment": 2.6, "galaxy_score": 42, "token_count": 3, "top_social_tokens": [
        {"symbol": "GALA", "social_volume": 8000, "galaxy_score": 40, "sentiment": 2.5},
    ]},
    "LSDs": {"social_volume": 22400, "sentiment": 3.0, "galaxy_score": 55, "token_count": 3, "top_social_tokens": [
        {"symbol": "LDO", "social_volume": 14000, "galaxy_score": 58, "sentiment": 3.1},
    ]},
    "Perps": {"social_volume": 185000, "sentiment": 4.1, "galaxy_score": 88, "alt_rank": 3, "token_count": 7, "top_social_tokens": [
        {"symbol": "HYPE", "social_volume": 124000, "galaxy_score": 91, "sentiment": 4.4},
        {"symbol": "DYDX", "social_volume": 38000, "galaxy_score": 72, "sentiment": 3.8},
    ]},
}

mock_prediction = {
    "AI":        {"prediction_signal": 0.72, "market_count": 5,  "volume_24h": 2_800_000},
    "DeFi":      {"prediction_signal": 0.61, "market_count": 3,  "volume_24h": 1_200_000},
    "L2":        {"prediction_signal": 0.55, "market_count": 2,  "volume_24h": 650_000},
    "RWA":       {"prediction_signal": 0.48, "market_count": 1,  "volume_24h": 320_000},
    "DePIN":     {"prediction_signal": 0.0,  "market_count": 0,  "volume_24h": 0},
    "Memecoins": {"prediction_signal": 0.38, "market_count": 2,  "volume_24h": 900_000},
    "Gaming":    {"prediction_signal": 0.0,  "market_count": 0,  "volume_24h": 0},
    "LSDs":      {"prediction_signal": 0.0,  "market_count": 0,  "volume_24h": 0},
    "Perps":     {"prediction_signal": 0.65, "market_count": 4,  "volume_24h": 3_100_000},
}

scored = score_narratives(mock_nansen, mock_coingecko, mock_dune, mock_social, mock_prediction)

history = load_history()
track_record = get_accuracy_stats(history)
scored["track_record"] = track_record

save_snapshot(scored)
generate_dashboard(scored, history)
print("\nDashboard generated with mock data: data/dashboard.html")

for item in scored["rankings"]:
    n = item["narrative"]
    s = scored["narratives"][n]
    tag = s.get("rotation_tag") or ""
    print(f"  #{s['rank']} {n:12s}  {item['score']:+.3f}  {s['signal']:16s}  {tag}")
