import json
import time
import urllib.request
import urllib.error
from config import DUNE_API_KEY, NARRATIVES

DUNE_API_BASE = "https://api.dune.com/api/v1"

KNOWN_DEFI_PROTOCOLS = {
    "uniswap": "DeFi", "aave": "DeFi", "curve": "DeFi", "compound": "DeFi",
    "sushiswap": "DeFi", "balancer": "DeFi", "gmx": "DeFi", "pancakeswap": "DeFi",
    "jupiter": "DeFi", "raydium": "DeFi", "1inch": "DeFi", "dydx": "DeFi",
    "lido": "LSDs", "rocket pool": "LSDs", "jito": "LSDs", "marinade": "LSDs",
    "the sandbox": "Gaming", "axie": "Gaming", "gala": "Gaming", "illuvium": "Gaming",
    "filecoin": "DePIN", "arweave": "DePIN", "helium": "DePIN", "akash": "DePIN",
    "arbitrum": "L2", "optimism": "L2", "polygon": "L2", "starknet": "L2", "zksync": "L2",
}


def _dune_get(path: str) -> dict | None:
    if not DUNE_API_KEY:
        return None

    url = f"{DUNE_API_BASE}{path}"
    headers = {"X-Dune-API-Key": DUNE_API_KEY}
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        if e.code != 404:  # 404 = query doesn't exist, expected for public query IDs
            print(f"[dune] HTTP {e.code}: {path}")
        return None
    except Exception as e:
        print(f"[dune] error: {e}")
        return None


def execute_and_wait(query_id: int, max_wait: int = 120) -> list | None:
    if not DUNE_API_KEY:
        return None

    exec_resp = _dune_get(f"/query/{query_id}/execute")
    if not exec_resp:
        return None
    execution_id = exec_resp.get("execution_id")
    if not execution_id:
        results = _dune_get(f"/query/{query_id}/results")
        if results:
            return results.get("result", {}).get("rows", [])
        return None

    elapsed = 0
    while elapsed < max_wait:
        time.sleep(5)
        elapsed += 5
        status = _dune_get(f"/execution/{execution_id}/status")
        if not status:
            continue
        state = status.get("state", "")
        if state == "QUERY_STATE_COMPLETED":
            results = _dune_get(f"/execution/{execution_id}/results")
            if results:
                return results.get("result", {}).get("rows", [])
            return None
        elif state in ("QUERY_STATE_FAILED", "QUERY_STATE_CANCELLED"):
            print(f"[dune] query {query_id} failed: {state}")
            return None

    print(f"[dune] query {query_id} timed out after {max_wait}s")
    return None


def get_cached_results(query_id: int) -> list | None:
    results = _dune_get(f"/query/{query_id}/results")
    if not results:
        return None
    return results.get("result", {}).get("rows", [])


def collect_dex_volume() -> dict:
    narrative_volume = {n: {"dex_volume_24h": 0, "protocols_active": 0}
                        for n in NARRATIVES}

    # Query 3458025 is a popular public DEX volume tracker
    # We try cached results first to save execution credits
    rows = get_cached_results(3458025)
    if not rows:
        rows = get_cached_results(2030664)
    if not rows:
        return narrative_volume

    for row in rows:
        project = (row.get("project", "") or "").lower()
        volume = float(row.get("volume", row.get("usd_volume", row.get("total_volume", 0))) or 0)

        for protocol, narrative in KNOWN_DEFI_PROTOCOLS.items():
            if protocol in project:
                narrative_volume[narrative]["dex_volume_24h"] += volume
                narrative_volume[narrative]["protocols_active"] += 1
                break

    return narrative_volume


def collect() -> dict:
    print("[dune] collecting DEX volume data...")
    if not DUNE_API_KEY:
        print("[dune] no API key, returning empty data (will rely on coingecko volume)")
        return {n: {"dex_volume_24h": 0, "protocols_active": 0, "available": False}
                for n in NARRATIVES}

    volume = collect_dex_volume()
    for n in volume:
        volume[n]["available"] = True
    print(f"[dune] done.")
    return volume


if __name__ == "__main__":
    data = collect()
    print(json.dumps(data, indent=2))
