#!/usr/bin/env python3
"""
API Diagnostic -- run this to verify each data source is live and returning real data.
Usage: python test_apis.py
"""
import sys, os, json, subprocess, time, urllib.request, urllib.error, urllib.parse
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import COINGECKO_API_KEY, LUNARCRUSH_API_KEY, DATA_DIR

PASS = "[PASS]"
FAIL = "[FAIL]"
WARN = "[WARN]"

# ─────────────────────────────────────────────
# 1. COINGECKO
# ─────────────────────────────────────────────
def test_coingecko():
    print("\n── CoinGecko ──────────────────────────────")
    key_hint = ("key=..."+COINGECKO_API_KEY[-4:]) if COINGECKO_API_KEY else "no key (rate limited)"
    print(f"  API key: {key_hint}")

    # Ping
    url = "https://api.gecko.dev/api/v3/ping" if not COINGECKO_API_KEY else \
          "https://pro-api.coingecko.com/api/v3/ping"
    # Always use demo endpoint
    url = "https://api.coingecko.com/api/v3/ping"
    headers = {"Accept": "application/json"}
    if COINGECKO_API_KEY:
        headers["x-cg-demo-api-key"] = COINGECKO_API_KEY
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.loads(r.read())
        print(f"  {PASS} Ping: {data}")
    except Exception as e:
        print(f"  {FAIL} Ping failed: {e}")
        return

    # Fetch HYPE real price
    url = "https://api.coingecko.com/api/v3/coins/markets"
    params = urllib.parse.urlencode({
        "vs_currency": "usd",
        "ids": "hyperliquid,render-token,bitcoin",
        "order": "market_cap_desc",
        "per_page": "3",
        "page": "1",
        "sparkline": "false",
        "price_change_percentage": "24h,7d",
    })
    try:
        req = urllib.request.Request(f"{url}?{params}", headers=headers)
        with urllib.request.urlopen(req, timeout=15) as r:
            coins = json.loads(r.read())
        for c in coins:
            chg = c.get("price_change_percentage_24h_in_currency", 0) or 0
            print(f"  {PASS} {c['symbol'].upper():8s}  ${c['current_price']:>12,.4f}  24h: {chg:+.2f}%")
    except urllib.error.HTTPError as e:
        if e.code == 429:
            print(f"  {WARN} Rate limited (429) — key may be invalid or quota exceeded")
        else:
            print(f"  {FAIL} HTTP {e.code}")
    except Exception as e:
        print(f"  {FAIL} Error: {e}")


# ─────────────────────────────────────────────
# 2. LUNARCRUSH
# ─────────────────────────────────────────────
def test_lunarcrush():
    print("\n── LunarCrush ─────────────────────────────")
    if not LUNARCRUSH_API_KEY:
        print(f"  {WARN} No LUNARCRUSH_API_KEY in .env — social data will be zero")
        return
    key_hint = "..."+LUNARCRUSH_API_KEY[-6:]
    print(f"  API key: {key_hint}")

    headers = {
        "Accept": "application/json",
        "Authorization": f"Bearer {LUNARCRUSH_API_KEY}",
    }

    # Test via curl (bypasses Cloudflare TLS fingerprinting)
    print("\n  Testing via curl (Cloudflare bypass):")
    url_v3 = "https://lunarcrush.com/api4/public/coins/list/v2?sort=social_volume_24h&limit=10"
    cmd = [
        "curl", "-s", "--max-time", "20",
        "-H", "Accept: application/json",
        "-H", "Accept-Language: en-US,en;q=0.9",
        "-A", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "-H", f"Authorization: Bearer {LUNARCRUSH_API_KEY}",
        url_v3
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=25)
        if not res.stdout.strip():
            print(f"  {FAIL} Empty response (curl stderr: {res.stderr[:100]})")
        else:
            data = json.loads(res.stdout)
            coins = data.get("data", [])
            if coins:
                print(f"  {PASS} Got {len(coins)} coins via curl")
                for c in coins[:3]:
                    sym = (c.get("symbol") or "?").upper()
                    gal = c.get("galaxy_score", 0)
                    svol = c.get("social_volume_24h", c.get("social_volume", 0))
                    sent = c.get("sentiment", 0)
                    print(f"       {sym:8s}  galaxy={gal}  social_24h={svol:,}  sentiment={sent}")
            else:
                print(f"  {WARN} Empty data: {res.stdout[:300]}")
    except FileNotFoundError:
        print(f"  {WARN} curl not found — install curl: winget install curl.curl")
    except json.JSONDecodeError:
        print(f"  {FAIL} Bad JSON: {res.stdout[:300]}")
    except Exception as e:
        print(f"  {FAIL} {e}")


# ─────────────────────────────────────────────
# 3. NANSEN CLI
# ─────────────────────────────────────────────
def test_nansen():
    print("\n── Nansen CLI ─────────────────────────────")
    try:
        result = subprocess.run(["nansen", "--version"], capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            print(f"  {PASS} Installed: {result.stdout.strip() or result.stderr.strip()}")
        else:
            print(f"  {FAIL} Nansen CLI error: {result.stderr.strip()}")
            return
    except FileNotFoundError:
        print(f"  {FAIL} `nansen` command not found — CLI not installed")
        print("       Install: npm install -g nansen-cli && nansen login --api-key YOUR_KEY")
        return
    except Exception as e:
        print(f"  {FAIL} {e}")
        return

    # Test one real call
    print("  Testing dex-trades (ethereum, 24h)...")
    try:
        result = subprocess.run(
            ["nansen", "research", "smart-money", "dex-trades",
             "--chain", "ethereum", "--timeframe", "24h", "--limit", "5"],
            capture_output=True, text=True, timeout=60
        )
        if result.returncode != 0:
            print(f"  {FAIL} Command failed: {result.stderr.strip()[:300]}")
            return
        data = json.loads(result.stdout)
        trades = data.get("data", [])
        if isinstance(trades, dict):
            trades = trades.get("trades", trades.get("items", []))
        print(f"  {PASS} Got {len(trades)} smart money trades from ethereum")
        if trades:
            t = trades[0]
            sym = t.get("token_symbol", t.get("symbol", "?"))
            val = t.get("value_usd", t.get("amount_usd", 0))
            print(f"       Top trade: {sym}  ${float(val or 0):,.0f}")
    except json.JSONDecodeError:
        print(f"  {FAIL} Nansen returned non-JSON (auth issue?): {result.stdout[:200]}")
    except Exception as e:
        print(f"  {FAIL} {e}")


# ─────────────────────────────────────────────
# 4. LATEST DATA FILE
# ─────────────────────────────────────────────
def check_latest():
    print("\n── Latest Data File ───────────────────────")
    f = DATA_DIR / "latest.json"
    if not f.exists():
        print(f"  {WARN} data/latest.json not found — no run has completed yet")
        return
    try:
        d = json.loads(f.read_text())
        ts = d.get("timestamp", "unknown")
        narratives = d.get("narratives", {})
        print(f"  Last run: {ts}")
        print(f"  Narratives with data: {len(narratives)}")
        # Show HYPE price from stored data
        perps = narratives.get("Perps", {})
        top = perps.get("top_tokens", [])
        if top:
            hype = next((t for t in top if t.get("symbol") == "HYPE"), None)
            if hype:
                print(f"  HYPE in stored data: ${hype.get('price', 0):,.2f}  "
                      f"24h: {hype.get('change_24h', 0):+.1f}%")
        else:
            print(f"  Perps top_tokens: empty (data came from mock or Nansen-only run)")
    except Exception as e:
        print(f"  {FAIL} Could not read latest.json: {e}")


# ─────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 50)
    print("  Narrative Pulse — API Diagnostic")
    print("=" * 50)

    test_coingecko()
    test_lunarcrush()
    test_nansen()
    check_latest()

    print("\n" + "=" * 50)
    print("To populate dashboard with LIVE data run:")
    print("  python main.py --skip-nansen --skip-telegram")
    print("  (skips Nansen, hits CoinGecko + LunarCrush live)")
    print()
    print("For full run with Nansen smart money data:")
    print("  python main.py --skip-telegram")
    print("=" * 50)
