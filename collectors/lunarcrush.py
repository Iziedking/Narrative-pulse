"""
Social metrics collector.

Priority:
  1. LunarCrush v4 API (paid, real social volume + galaxy score)
  2. CoinGecko trending + volume proxy (free, meaningful social signal)

LunarCrush free tier blocked all endpoints as of 2026.
Use Individual plan ($9.99/mo) to unlock real social data.
"""
import json
import time
import subprocess
import urllib.request
import urllib.error
import urllib.parse
from config import NARRATIVES, LUNARCRUSH_API_KEY, COINGECKO_API_KEY, COINGECKO_BASE


# ─── LunarCrush (paid tier) ──────────────────────────────────────────────────

LC_BASE = "https://lunarcrush.com/api4/public"


def _lc_get(path: str, params: dict = None) -> dict | None:
    """Call LunarCrush API via curl (bypasses Cloudflare TLS fingerprinting)."""
    url = f"{LC_BASE}{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)

    cmd = [
        "curl", "-s", "--max-time", "30",
        "-H", "Accept: application/json",
        "-H", "Accept-Language: en-US,en;q=0.9",
        "-A", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "-H", f"Authorization: Bearer {LUNARCRUSH_API_KEY}",
        url,
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=35)
        if not result.stdout.strip():
            return None
        data = json.loads(result.stdout)
        # Free tier returns an error object
        if "error" in data:
            return None
        return data
    except (FileNotFoundError, subprocess.TimeoutExpired, json.JSONDecodeError, Exception):
        return None


def _collect_lunarcrush() -> dict | None:
    """Try LunarCrush paid API. Returns None if unavailable."""
    if not LUNARCRUSH_API_KEY:
        return None

    data = _lc_get("/coins/list/v2", {"sort": "social_volume_24h", "limit": "300"})
    if not data or "data" not in data:
        return None

    coins = data["data"] if isinstance(data["data"], list) else []
    if not coins:
        return None

    symbol_to_narrative = {}
    for narrative, info in NARRATIVES.items():
        for cg_id, symbol in info["tokens"].items():
            symbol_to_narrative[symbol.upper()] = narrative

    result = {n: {
        "social_volume": 0, "sentiment": 0, "galaxy_score": 0,
        "alt_rank": 0, "token_count": 0, "top_social_tokens": [],
    } for n in NARRATIVES}

    for coin in coins:
        sym = (coin.get("symbol") or "").upper()
        narrative = symbol_to_narrative.get(sym)
        if not narrative:
            continue
        bucket = result[narrative]
        svol = int(coin.get("social_volume_24h", coin.get("social_volume", 0)) or 0)
        galaxy = float(coin.get("galaxy_score", 0) or 0)
        alt = int(coin.get("alt_rank", 0) or 0)
        sent = float(coin.get("sentiment", coin.get("average_sentiment", 0)) or 0)

        bucket["social_volume"] += svol
        n = bucket["token_count"]
        if galaxy > 0:
            bucket["galaxy_score"] = (bucket["galaxy_score"] * n + galaxy) / (n + 1)
        if sent > 0:
            bucket["sentiment"] = (bucket["sentiment"] * n + sent) / (n + 1)
        if alt > 0:
            bucket["alt_rank"] = (bucket["alt_rank"] * n + alt) / (n + 1)
        bucket["token_count"] += 1
        bucket["top_social_tokens"].append({
            "symbol": sym, "social_volume": svol,
            "galaxy_score": galaxy, "sentiment": sent,
        })

    for n in result:
        result[n]["top_social_tokens"].sort(key=lambda x: x["social_volume"], reverse=True)
        result[n]["top_social_tokens"] = result[n]["top_social_tokens"][:3]
        result[n]["galaxy_score"] = round(result[n]["galaxy_score"], 1)
        result[n]["sentiment"] = round(result[n]["sentiment"], 2)
        result[n]["alt_rank"] = round(result[n]["alt_rank"])

    return result


# ─── CoinGecko Trending Proxy (free fallback) ────────────────────────────────

def _cg_get(endpoint: str, params: dict = None) -> dict | list | None:
    url = f"{COINGECKO_BASE}{endpoint}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    headers = {"Accept": "application/json"}
    if COINGECKO_API_KEY:
        headers["x-cg-demo-api-key"] = COINGECKO_API_KEY
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode())
    except Exception:
        return None


def _collect_cg_social_proxy() -> dict:
    """
    Build social metrics from CoinGecko trending + volume data.
    Trending coins get high social_volume proxy. Volume spikes indicate activity.
    """
    symbol_to_narrative = {}
    for narrative, info in NARRATIVES.items():
        for cg_id, symbol in info["tokens"].items():
            symbol_to_narrative[symbol.upper()] = narrative

    result = {n: {
        "social_volume": 0, "sentiment": 2.5, "galaxy_score": 0,
        "alt_rank": 0, "token_count": 0, "top_social_tokens": [],
        "source": "coingecko_proxy",
    } for n in NARRATIVES}

    # 1. Trending coins (high social signal)
    trending_data = _cg_get("/search/trending")
    trending_set = {}
    if trending_data and "coins" in trending_data:
        for rank, entry in enumerate(trending_data.get("coins", []), 1):
            item = entry.get("item", {})
            sym = (item.get("symbol") or "").upper()
            mcap_rank = item.get("market_cap_rank") or 9999
            # Score: top trending = highest social volume proxy
            # Rank 1 = 100K social vol proxy, rank 7 = ~40K
            social_proxy = int(100_000 * (1 - (rank - 1) / 7))
            # Galaxy proxy: invert mcap rank (lower rank = more established = higher galaxy)
            galaxy_proxy = max(10, 80 - min(mcap_rank, 500) // 10)
            trending_set[sym] = {
                "social_volume": social_proxy,
                "galaxy_score": galaxy_proxy,
                "sentiment": 3.8,  # trending = positive sentiment
            }

    # 2. Volume spike detection from markets data (top 250 by volume)
    markets = _cg_get("/coins/markets", {
        "vs_currency": "usd",
        "order": "volume_desc",
        "per_page": "250",
        "page": "1",
        "sparkline": "false",
        "price_change_percentage": "24h",
    })

    coin_scores = {}
    if markets and isinstance(markets, list):
        max_vol = max((c.get("total_volume", 0) or 0 for c in markets), default=1)
        for coin in markets:
            sym = (coin.get("symbol") or "").upper()
            vol = float(coin.get("total_volume", 0) or 0)
            chg = abs(float(coin.get("price_change_percentage_24h", 0) or 0))
            mcap = float(coin.get("market_cap", 0) or 0)
            mcap_rank = coin.get("market_cap_rank") or 9999

            # Social volume proxy: normalized volume + price movement bonus
            vol_norm = vol / max_vol
            activity_bonus = min(chg / 10, 1.0)  # movement = people talking
            social_proxy = int((vol_norm * 0.7 + activity_bonus * 0.3) * 80_000)

            # Sentiment: positive price = positive sentiment
            raw_chg = float(coin.get("price_change_percentage_24h", 0) or 0)
            sentiment = 3.0 + min(raw_chg / 10, 1.5)  # 1.5 to 4.5 range
            sentiment = max(1.0, min(5.0, sentiment))

            # Galaxy proxy
            galaxy = max(10, 70 - min(mcap_rank, 500) // 8)

            coin_scores[sym] = {
                "social_volume": social_proxy,
                "galaxy_score": galaxy,
                "sentiment": round(sentiment, 1),
            }

    # Merge: trending overrides volume proxy for trending coins
    merged = {**coin_scores}
    for sym, tdata in trending_set.items():
        if sym in merged:
            # Boost social volume if already has volume data
            merged[sym]["social_volume"] = max(merged[sym]["social_volume"], tdata["social_volume"])
            merged[sym]["galaxy_score"] = max(merged[sym].get("galaxy_score", 0), tdata["galaxy_score"])
            merged[sym]["sentiment"] = round((merged[sym]["sentiment"] + tdata["sentiment"]) / 2, 1)
        else:
            merged[sym] = tdata

    # Assign to narratives
    for sym, scores in merged.items():
        narrative = symbol_to_narrative.get(sym)
        if not narrative:
            continue
        bucket = result[narrative]
        svol = scores["social_volume"]
        galaxy = scores["galaxy_score"]
        sent = scores["sentiment"]

        bucket["social_volume"] += svol
        n = bucket["token_count"]
        bucket["galaxy_score"] = (bucket["galaxy_score"] * n + galaxy) / (n + 1) if n > 0 else galaxy
        bucket["sentiment"] = (bucket["sentiment"] * n + sent) / (n + 1) if n > 0 else sent
        bucket["token_count"] += 1
        bucket["top_social_tokens"].append({
            "symbol": sym, "social_volume": svol,
            "galaxy_score": galaxy, "sentiment": sent,
        })

    for n in result:
        result[n]["top_social_tokens"].sort(key=lambda x: x["social_volume"], reverse=True)
        result[n]["top_social_tokens"] = result[n]["top_social_tokens"][:3]
        result[n]["galaxy_score"] = round(result[n]["galaxy_score"], 1)
        result[n]["sentiment"] = round(result[n]["sentiment"], 2)

    return result


# ─── Public entry point ───────────────────────────────────────────────────────

def collect() -> dict:
    print("[lunarcrush] collecting social metrics...")

    # Try paid LunarCrush first
    if LUNARCRUSH_API_KEY:
        result = _collect_lunarcrush()
        if result:
            active = sum(1 for v in result.values() if v["token_count"] > 0)
            print(f"[lunarcrush] done (LunarCrush API). {active} narratives with social data")
            return result
        print("[lunarcrush] LunarCrush API unavailable (free tier or key issue) — using CoinGecko proxy")

    # Fallback: CoinGecko trending + volume proxy
    result = _collect_cg_social_proxy()
    active = sum(1 for v in result.values() if v["token_count"] > 0)
    print(f"[lunarcrush] done (CoinGecko proxy). {active} narratives with social signals")
    return result


if __name__ == "__main__":
    data = collect()
    print(json.dumps(data, indent=2, default=str))
