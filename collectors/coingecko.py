import time
import json
import urllib.request
import urllib.error
import urllib.parse
from config import NARRATIVES, COINGECKO_BASE, COINGECKO_API_KEY


def _get(endpoint: str, params: dict = None, max_retries: int = 3) -> dict | list | None:
    url = f"{COINGECKO_BASE}{endpoint}"
    if params:
        url += "?" + urllib.parse.urlencode(params)

    headers = {"Accept": "application/json"}
    if COINGECKO_API_KEY:
        headers["x-cg-demo-api-key"] = COINGECKO_API_KEY

    req = urllib.request.Request(url, headers=headers)
    for attempt in range(max_retries):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            if e.code == 429:
                wait = 60 if attempt == 0 else 120
                print(f"[coingecko] rate limited, waiting {wait}s... (attempt {attempt+1}/{max_retries})")
                time.sleep(wait)
                continue
            print(f"[coingecko] HTTP {e.code}: {endpoint}")
            return None
        except Exception as e:
            if attempt < max_retries - 1:
                print(f"[coingecko] error (retry {attempt+1}): {e}")
                time.sleep(5)
                continue
            print(f"[coingecko] error: {e}")
            return None
    return None


def collect_categories() -> dict:
    data = _get("/coins/categories", {"order": "market_cap_desc"})
    if not data or not isinstance(data, list):
        return {}

    cat_lookup = {}
    for cat in data:
        cat_lookup[cat.get("id", "")] = {
            "name": cat.get("name", ""),
            "market_cap": cat.get("market_cap", 0),
            "market_cap_change_24h": cat.get("market_cap_change_percentage_24h", 0),
            "volume_24h": cat.get("total_volume", 0),
            "top_coins": [c for c in (cat.get("top_3_coins", []) or []) if c],
        }

    result = {}
    for narrative, info in NARRATIVES.items():
        cg_cat = info.get("coingecko_category", "")
        if cg_cat in cat_lookup:
            result[narrative] = cat_lookup[cg_cat]
        else:
            result[narrative] = {
                "name": narrative,
                "market_cap": 0,
                "market_cap_change_24h": 0,
                "volume_24h": 0,
                "top_coins": [],
            }
    return result


def collect_token_prices() -> dict:
    result = {}

    for narrative, info in NARRATIVES.items():
        token_ids = list(info["tokens"].keys())
        if not token_ids:
            continue

        batch_size = 50
        narrative_tokens = []

        for i in range(0, len(token_ids), batch_size):
            batch = token_ids[i:i + batch_size]
            ids_str = ",".join(batch)

            data = _get("/coins/markets", {
                "vs_currency": "usd",
                "ids": ids_str,
                "order": "market_cap_desc",
                "per_page": str(len(batch)),
                "page": "1",
                "sparkline": "false",
                "price_change_percentage": "1h,24h,7d",
            })
            time.sleep(2)

            if not data or not isinstance(data, list):
                continue

            for coin in data:
                narrative_tokens.append({
                    "id": coin.get("id", ""),
                    "symbol": coin.get("symbol", "").upper(),
                    "name": coin.get("name", ""),
                    "price": coin.get("current_price", 0) or 0,
                    "market_cap": coin.get("market_cap", 0) or 0,
                    "volume_24h": coin.get("total_volume", 0) or 0,
                    "change_1h": coin.get("price_change_percentage_1h_in_currency", 0) or 0,
                    "change_24h": coin.get("price_change_percentage_24h_in_currency", 0) or 0,
                    "change_7d": coin.get("price_change_percentage_7d_in_currency", 0) or 0,
                })

        if narrative_tokens:
            avg_24h = sum(t["change_24h"] or 0 for t in narrative_tokens) / len(narrative_tokens)
            avg_7d = sum(t["change_7d"] or 0 for t in narrative_tokens) / len(narrative_tokens)
            total_vol = sum(t["volume_24h"] or 0 for t in narrative_tokens)
        else:
            avg_24h = avg_7d = total_vol = 0

        result[narrative] = {
            "tokens": sorted(narrative_tokens, key=lambda x: x["market_cap"], reverse=True),
            "avg_price_change_24h": round(avg_24h, 2),
            "avg_price_change_7d": round(avg_7d, 2),
            "total_volume_24h": total_vol,
        }

    return result


def collect() -> dict:
    print("[coingecko] collecting category + token data...")
    categories = collect_categories()
    tokens = collect_token_prices()

    combined = {}
    for narrative in NARRATIVES:
        cat = categories.get(narrative, {})
        tok = tokens.get(narrative, {})
        combined[narrative] = {
            "category_market_cap": cat.get("market_cap", 0),
            "category_market_cap_change_24h": cat.get("market_cap_change_24h", 0),
            "category_volume_24h": cat.get("volume_24h", 0),
            "avg_price_change_24h": tok.get("avg_price_change_24h", 0),
            "avg_price_change_7d": tok.get("avg_price_change_7d", 0),
            "total_token_volume_24h": tok.get("total_volume_24h", 0),
            "top_tokens": tok.get("tokens", [])[:5],
        }

    print(f"[coingecko] done. {len(combined)} narratives collected")
    return combined


if __name__ == "__main__":
    data = collect()
    print(json.dumps(data, indent=2, default=str))
