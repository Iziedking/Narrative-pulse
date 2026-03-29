"""
Prediction market sentiment collector.

Sources (in priority order):
  1. Nansen CLI: `research pm market-screener` — Polymarket data via Nansen
  2. Polymarket public API — direct fallback

Markets are classified into narratives by scanning question text and tags.
`prediction_signal` per narrative = average YES probability of matching markets.
Returns 0 when no matching markets are found (most markets are geopolitics).
"""
import json
import subprocess
import urllib.request
import urllib.error
import urllib.parse
import shutil
import sys
from config import NARRATIVES

# ── Keyword → narrative mapping for market question/tag classification ─────────
_MARKET_KEYWORDS = {
    "AI": [
        "ai", "artificial intelligence", "chatgpt", "openai", "gpt", "llm",
        "render", "fetch", "bittensor", "tao", "virtual", "agent", "near",
        "worldcoin", "wld", "grass",
    ],
    "DeFi": [
        "defi", "aave", "uniswap", "dex", "lending", "yield", "amm",
        "pendle", "curve", "gmx", "jupiter", "raydium", "ethena",
    ],
    "L2": [
        "layer 2", "l2", "arbitrum", "optimism", "starknet", "zksync",
        "polygon", "base", "scroll", "rollup", "blast",
    ],
    "RWA": [
        "rwa", "real world asset", "tokenized", "ondo", "treasury", "bond",
        "gold", "paxg", "centrifuge",
    ],
    "DePIN": [
        "depin", "helium", "filecoin", "arweave", "akash", "io net",
        "storage", "bandwidth", "infrastructure",
    ],
    "Memecoins": [
        "meme", "memecoin", "doge", "shib", "pepe", "wif", "bonk",
        "dogecoin", "shiba", "brett",
    ],
    "Gaming": [
        "gaming", "gamefi", "axie", "gala", "ronin", "metaverse",
        "play to earn", "nft game", "beam",
    ],
    "LSDs": [
        "lsd", "liquid staking", "lido", "rocket pool", "jito", "restaking",
        "eigenlayer", "ethfi", "steth", "reth",
    ],
    "Perps": [
        "perps", "perpetual", "hyperliquid", "hype", "dydx", "derivatives",
        "leverage", "futures", "snx", "synthetix",
    ],
}

# Crypto-specific tags that indicate a market is about crypto narratives
_CRYPTO_TAGS = {
    "Crypto", "DeFi", "NFT", "Ethereum", "Bitcoin", "Solana", "Altcoins",
    "Layer2", "Layer 2", "Web3", "GameFi", "Memecoins", "Staking",
}


def _classify_market(question: str, tags: list) -> str | None:
    """Return narrative name if the market question/tags match, else None."""
    q = question.lower()
    tag_str = " ".join(t.lower() for t in (tags or []))
    combined = q + " " + tag_str

    for narrative, keywords in _MARKET_KEYWORDS.items():
        for kw in keywords:
            if kw in combined:
                return narrative
    return None


def _nansen_exe() -> str:
    import platform
    if platform.system() == "Windows":
        path = shutil.which("nansen.cmd")
        if path:
            return path
    path = shutil.which("nansen")
    return path or "nansen"


def _fetch_nansen_markets() -> list | None:
    """Fetch Polymarket markets via Nansen CLI."""
    cmd = [_nansen_exe(), "research", "pm", "market-screener", "--limit", "100"]
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=60,
            encoding="utf-8", errors="replace",
        )
        if result.returncode != 0 or not result.stdout.strip():
            return None
        data = json.loads(result.stdout)
        if not data.get("success"):
            return None
        raw = data.get("data", {})
        items = raw.get("data", raw) if isinstance(raw, dict) else raw
        return items if isinstance(items, list) else None
    except (FileNotFoundError, subprocess.TimeoutExpired, json.JSONDecodeError, Exception):
        return None


def _fetch_polymarket_direct() -> list | None:
    """Fetch active Polymarket markets directly via their public API."""
    url = "https://gamma-api.polymarket.com/markets?active=true&closed=false&limit=100&offset=0"
    try:
        req = urllib.request.Request(
            url,
            headers={"Accept": "application/json", "User-Agent": "Mozilla/5.0"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode())
            return data if isinstance(data, list) else None
    except Exception:
        return None


def _parse_nansen_markets(markets: list) -> dict:
    """Parse Nansen pm market-screener response into narrative signals."""
    result = {n: {"yes_probs": [], "volume_24h": 0, "market_count": 0}
              for n in NARRATIVES}

    for m in markets:
        question = m.get("question", m.get("title", ""))
        tags = m.get("tags", [])
        narrative = _classify_market(question, tags)
        if not narrative:
            continue

        # best_bid ≈ current YES probability (0–1)
        prob = float(m.get("last_trade_price", m.get("best_bid", 0)) or 0)
        vol = float(m.get("volume_24hr", m.get("volume_24h", 0)) or 0)

        result[narrative]["yes_probs"].append(prob)
        result[narrative]["volume_24h"] += vol
        result[narrative]["market_count"] += 1

    return _finalize(result)


def _parse_polymarket_markets(markets: list) -> dict:
    """Parse Polymarket API response into narrative signals."""
    result = {n: {"yes_probs": [], "volume_24h": 0, "market_count": 0}
              for n in NARRATIVES}

    for m in markets:
        question = m.get("question", m.get("title", ""))
        # Polymarket tags come as list of strings or list of dicts
        raw_tags = m.get("tags", []) or []
        tags = [t if isinstance(t, str) else t.get("label", "") for t in raw_tags]
        narrative = _classify_market(question, tags)
        if not narrative:
            continue

        # outcomePrices is a JSON string like '["0.72", "0.28"]' — first = YES
        prices_raw = m.get("outcomePrices", "[]")
        try:
            prices = json.loads(prices_raw) if isinstance(prices_raw, str) else prices_raw
            prob = float(prices[0]) if prices else 0
        except (json.JSONDecodeError, IndexError, ValueError):
            prob = 0

        vol = float(m.get("volume24hr", m.get("volume", 0)) or 0)

        result[narrative]["yes_probs"].append(prob)
        result[narrative]["volume_24h"] += vol
        result[narrative]["market_count"] += 1

    return _finalize(result)


def _finalize(result: dict) -> dict:
    """Convert raw accumulators to prediction_signal (avg YES prob, 0–1)."""
    combined = {}
    for narrative, data in result.items():
        probs = data["yes_probs"]
        combined[narrative] = {
            "prediction_signal": round(sum(probs) / len(probs), 3) if probs else 0,
            "market_count": data["market_count"],
            "volume_24h": data["volume_24h"],
            "top_markets": [],  # populated below if needed
        }
    return combined


def collect() -> dict:
    print("[prediction_market] fetching prediction market data...")
    empty = {n: {"prediction_signal": 0, "market_count": 0, "volume_24h": 0} for n in NARRATIVES}

    # Try Nansen CLI first
    markets = _fetch_nansen_markets()
    if markets:
        result = _parse_nansen_markets(markets)
        active = sum(1 for v in result.values() if v["market_count"] > 0)
        print(f"[prediction_market] done (Nansen). {active} narratives with prediction markets")
        return result

    # Fallback: direct Polymarket API
    markets = _fetch_polymarket_direct()
    if markets:
        result = _parse_polymarket_markets(markets)
        active = sum(1 for v in result.values() if v["market_count"] > 0)
        print(f"[prediction_market] done (Polymarket). {active} narratives with prediction markets")
        return result

    print("[prediction_market] no market data available (using 0 signal)")
    return empty


if __name__ == "__main__":
    data = collect()
    print(json.dumps(data, indent=2))
