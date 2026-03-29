import subprocess
import json
import sys
import shutil
from config import NARRATIVES, TOKEN_TO_NARRATIVE, NANSEN_CHAINS, NANSEN_SECTOR_MAP

_cli_available: bool | None = None  # cached after first check


def _nansen_exe() -> str:
    """Resolve the nansen executable — on Windows prefer .cmd over the Unix shell script."""
    import platform
    if platform.system() == "Windows":
        # npm global installs create a .cmd wrapper; the bare name is a Unix shell script
        path = shutil.which("nansen.cmd")
        if path:
            return path
    path = shutil.which("nansen")
    return path or "nansen"


def run_nansen_cmd(args: list[str], timeout: int = 60) -> dict | None:
    global _cli_available
    cmd = [_nansen_exe()] + args
    print(f"[nansen] $ nansen {' '.join(args)}")
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout,
            encoding="utf-8", errors="replace",
        )
        _cli_available = True
        if result.returncode != 0:
            stderr = (result.stderr or "").strip()
            print(f"[nansen] command failed: {' '.join(args)}", file=sys.stderr)
            if stderr:
                print(f"[nansen] stderr: {stderr}", file=sys.stderr)
            return None
        if not result.stdout or not result.stdout.strip():
            print(f"[nansen] empty response: {' '.join(args)}", file=sys.stderr)
            return None
        return json.loads(result.stdout)
    except FileNotFoundError:
        if _cli_available is None:  # only print once
            print("[nansen] CLI not found — install: npm install -g nansen-cli", file=sys.stderr)
        _cli_available = False
        return None
    except subprocess.TimeoutExpired:
        print(f"[nansen] timeout: {' '.join(args)}", file=sys.stderr)
        return None
    except json.JSONDecodeError:
        print(f"[nansen] bad json from: {' '.join(args)}", file=sys.stderr)
        return None


def classify_token(token_symbol: str, token_name: str = "", sectors: list = None) -> str | None:
    """Classify a token into a narrative.

    Priority:
      1. Exact symbol match in TOKEN_TO_NARRATIVE (highest confidence)
      2. Nansen token_sectors array via NANSEN_SECTOR_MAP (covers untracked tokens)
      3. Keyword fallback against token name/symbol
    """
    sym = token_symbol.lower().strip()
    if sym in TOKEN_TO_NARRATIVE:
        return TOKEN_TO_NARRATIVE[sym]

    # Sector-based classification (primary for untracked tokens)
    if sectors:
        for sector in sectors:
            mapped = NANSEN_SECTOR_MAP.get(sector)
            if mapped:
                return mapped

    name = token_name.lower().strip()
    for narrative, info in NARRATIVES.items():
        for kw in info["keywords"]:
            if kw in name or kw in sym:
                return narrative
    return None


def collect_smart_money_trades() -> dict:
    narrative_flows = {n: {"buy_volume": 0, "sell_volume": 0, "trade_count": 0, "wallets": set()}
                       for n in NARRATIVES}

    if _cli_available is False:
        return narrative_flows

    for chain in NANSEN_CHAINS:
        resp = run_nansen_cmd([
            "research", "smart-money", "dex-trades",
            "--chain", chain,
            "--timeframe", "24h",
            "--limit", "100",
        ])
        if not resp or not resp.get("success"):
            continue

        # Real response: {"success": true, "data": {"data": [...], "pagination": {...}}}
        raw = resp.get("data", {})
        trades = raw.get("data", raw) if isinstance(raw, dict) else raw
        if not isinstance(trades, list):
            continue

        for trade in trades:
            value = float(trade.get("trade_value_usd", trade.get("value_usd", 0)) or 0)
            wallet = trade.get("trader_address", trade.get("address", ""))

            # Classify the bought token (smart money accumulation)
            bought_sym = trade.get("token_bought_symbol", "")
            sold_sym = trade.get("token_sold_symbol", "")
            bought_sectors = trade.get("token_bought_sectors", trade.get("bought_sectors", []))
            sold_sectors = trade.get("token_sold_sectors", trade.get("sold_sectors", []))
            buy_narrative = classify_token(bought_sym, sectors=bought_sectors)
            sell_narrative = classify_token(sold_sym, sectors=sold_sectors)

            if buy_narrative:
                bucket = narrative_flows[buy_narrative]
                bucket["buy_volume"] += value
                bucket["trade_count"] += 1
                if wallet:
                    bucket["wallets"].add(wallet)

            if sell_narrative and sell_narrative != buy_narrative:
                bucket = narrative_flows[sell_narrative]
                bucket["sell_volume"] += value
                bucket["trade_count"] += 1
                if wallet:
                    bucket["wallets"].add(wallet)

    for n in narrative_flows:
        narrative_flows[n]["wallets"] = len(narrative_flows[n]["wallets"])
    return narrative_flows


def collect_smart_money_netflow() -> dict:
    narrative_netflow = {n: {"net_flow_usd": 0, "tokens_tracked": 0}
                         for n in NARRATIVES}

    if _cli_available is False:
        return narrative_netflow

    for chain in NANSEN_CHAINS:
        resp = run_nansen_cmd([
            "research", "smart-money", "netflow",
            "--chain", chain,
            "--timeframe", "24h",
            "--limit", "50",
        ])
        if not resp or not resp.get("success"):
            continue

        # Real response: {"success": true, "data": {"data": [...], "pagination": {...}}}
        raw = resp.get("data", {})
        items = raw.get("data", raw) if isinstance(raw, dict) else raw
        if not isinstance(items, list):
            continue

        for item in items:
            symbol = item.get("token_symbol", item.get("symbol", ""))
            sectors = item.get("token_sectors", [])
            narrative = classify_token(symbol, sectors=sectors)
            if not narrative:
                continue

            # Real field: net_flow_24h_usd
            net = float(item.get("net_flow_24h_usd", item.get("net_flow_usd", 0)) or 0)
            narrative_netflow[narrative]["net_flow_usd"] += net
            narrative_netflow[narrative]["tokens_tracked"] += 1

    return narrative_netflow


def collect_smart_money_holdings() -> dict:
    """Collect what smart money is currently holding (position-level conviction signal)."""
    narrative_holdings = {n: {"holdings_value": 0, "holders_count": 0}
                          for n in NARRATIVES}

    if _cli_available is False:
        return narrative_holdings

    for chain in NANSEN_CHAINS:
        resp = run_nansen_cmd([
            "research", "smart-money", "holdings",
            "--chain", chain,
            "--limit", "50",
        ])
        if not resp or not resp.get("success"):
            continue

        raw = resp.get("data", {})
        items = raw.get("data", raw) if isinstance(raw, dict) else raw
        if not isinstance(items, list):
            continue

        for item in items:
            symbol = item.get("token_symbol", item.get("symbol", ""))
            sectors = item.get("token_sectors", [])
            narrative = classify_token(symbol, sectors=sectors)
            if not narrative:
                continue

            value = float(item.get("value_usd", item.get("holdings_usd", 0)) or 0)
            holders = int(item.get("holders_count", item.get("holder_count", 0)) or 0)
            narrative_holdings[narrative]["holdings_value"] += value
            narrative_holdings[narrative]["holders_count"] = max(
                narrative_holdings[narrative]["holders_count"], holders
            )

    return narrative_holdings


def collect_smart_money_perp_trades() -> dict:
    """Collect smart money Hyperliquid perp positioning (most real-time signal)."""
    narrative_perps = {n: {"perp_long_volume": 0, "perp_short_volume": 0, "perp_trade_count": 0}
                       for n in NARRATIVES}

    if _cli_available is False:
        return narrative_perps

    resp = run_nansen_cmd([
        "research", "smart-money", "perp-trades",
        "--limit", "50",
    ])
    if not resp or not resp.get("success"):
        return narrative_perps

    raw = resp.get("data", {})
    trades = raw.get("data", raw) if isinstance(raw, dict) else raw
    if not isinstance(trades, list):
        return narrative_perps

    for trade in trades:
        symbol = trade.get("token_symbol", trade.get("symbol", ""))
        sectors = trade.get("token_sectors", [])
        narrative = classify_token(symbol, sectors=sectors)
        if not narrative:
            # perp tokens often belong to Perps narrative regardless of underlying
            # e.g. trading HYPE perps → Perps, trading BTC/ETH perps → skip
            if symbol.upper() in ("BTC", "ETH", "SOL", "BNB"):
                continue
            narrative = "Perps"  # default for unclassified perp trades

        value = float(trade.get("value_usd", trade.get("notional_usd", 0)) or 0)
        side = (trade.get("side", "") or "").lower()
        action = (trade.get("action", "") or "").lower()

        # Only count Open positions (not closes) to measure accumulation
        if action in ("close",):
            continue

        if "long" in side:
            narrative_perps[narrative]["perp_long_volume"] += value
        elif "short" in side:
            narrative_perps[narrative]["perp_short_volume"] += value
        else:
            narrative_perps[narrative]["perp_long_volume"] += value  # default to long

        narrative_perps[narrative]["perp_trade_count"] += 1

    return narrative_perps


def collect() -> dict:
    print("[nansen] collecting smart money data...")
    trades = collect_smart_money_trades()
    netflow = collect_smart_money_netflow()
    holdings = collect_smart_money_holdings()
    perps = collect_smart_money_perp_trades()

    combined = {}
    for narrative in NARRATIVES:
        t = trades.get(narrative, {})
        n = netflow.get(narrative, {})
        h = holdings.get(narrative, {})
        p = perps.get(narrative, {})

        buy = t.get("buy_volume", 0)
        sell = t.get("sell_volume", 0)
        net_from_trades = buy - sell
        net_from_netflow = n.get("net_flow_usd", 0)

        # Prefer netflow (more accurate) over trade-derived net
        net_flow = net_from_netflow if net_from_netflow != 0 else net_from_trades

        combined[narrative] = {
            "buy_volume": buy,
            "sell_volume": sell,
            "net_flow_usd": net_flow,
            "trade_count": t.get("trade_count", 0),
            "unique_wallets": t.get("wallets", 0),
            "tokens_tracked": n.get("tokens_tracked", 0),
            "holdings_value": h.get("holdings_value", 0),
            "holders_count": h.get("holders_count", 0),
            "perp_long_volume": p.get("perp_long_volume", 0),
            "perp_short_volume": p.get("perp_short_volume", 0),
            "perp_trade_count": p.get("perp_trade_count", 0),
        }

    active = sum(1 for v in combined.values() if v["trade_count"] > 0 or v["holdings_value"] > 0)
    print(f"[nansen] done. narratives with data: {active}")
    return combined


if __name__ == "__main__":
    data = collect()
    print(json.dumps(data, indent=2))
