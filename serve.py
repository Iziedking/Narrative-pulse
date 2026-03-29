#!/usr/bin/env python3
"""Serve the dashboard and API data. Run: python serve.py [port]"""
import sys
import os
import json
import urllib.request
import urllib.error
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import ANTHROPIC_API_KEY

DATA_DIR = Path(__file__).parent / "data"
STATIC_DIR = Path(__file__).parent / "static"

ANTHROPIC_MODEL = "claude-sonnet-4-6"
ANTHROPIC_API_URL = "https://api.anthropic.com/v1/messages"

SYSTEM_PROMPT = """You are the Narrative Pulse AI analyst — a crypto-native smart money intelligence assistant embedded in a real-time onchain dashboard.

Your job is to explain crypto narrative rotation signals to users in plain, confident English. Users range from experienced traders to people just learning crypto. Always explain what the numbers actually mean in practical terms.

You have access to live Nansen smart money data, CoinGecko market data, Polymarket prediction markets, and social metrics. When answering:
- Lead with the key insight in one sentence
- Explain what the data actually shows (not just "positive signal" but what that means in practice)
- Be honest about weak vs strong signals — don't hype low-conviction data
- Use plain English, avoid jargon unless you define it
- Keep responses under 200 words unless asked for detail
- When you say "smart money" you mean wallets Nansen tracks as historically profitable/sophisticated traders

Signal scale: -1.0 (strong outflow) to +1.0 (strong inflow). INFLOW means smart money is buying. OUTFLOW means smart money is selling.
Rotation intensity (z-score): how far this narrative is from the average across all narratives. >1.5 = significantly more inflow than peers."""


def _build_context(data: dict) -> str:
    """Convert latest.json into a readable context block for the LLM."""
    ts = data.get("timestamp", "unknown time")
    narratives = data.get("narratives", {})
    rankings = data.get("rankings", [])

    lines = [f"Data timestamp: {ts}", "", "NARRATIVE RANKINGS (by composite score):"]
    for r in rankings:
        n = r["narrative"]
        nd = narratives.get(n, {})
        raw = nd.get("raw", {})
        comps = nd.get("components", {})
        pm = nd.get("prediction_markets", {})
        rot_tag = nd.get("rotation_tag") or ""
        cross_tag = nd.get("cross_narrative_tag") or ""
        rot_int = nd.get("rotation_intensity", 0)

        tags = " | ".join(filter(None, [rot_tag, cross_tag]))

        def fmt(v):
            if abs(v) >= 1_000_000: return f"${v/1_000_000:.1f}M"
            if abs(v) >= 1_000: return f"${v/1_000:.1f}K"
            return f"${v:.0f}"

        lines.append(
            f"\n{n} — score={r['score']:+.3f} ({r['signal']})"
            + (f" [{tags}]" if tags else "")
            + f"\n  rotation_intensity={rot_int:+.2f}σ"
            f"\n  net_flow={fmt(raw.get('net_flow_usd',0))} | "
            f"buys={fmt(raw.get('buy_volume',0))} | sells={fmt(raw.get('sell_volume',0))} | "
            f"trades={raw.get('trade_count',0)} | wallets={raw.get('unique_wallets',0)}"
            f"\n  holdings={fmt(raw.get('holdings_value',0))} | holders={raw.get('holders_count',0)}"
            f"\n  perp_longs={fmt(raw.get('perp_long_volume',0))} | perp_shorts={fmt(raw.get('perp_short_volume',0))}"
            f"\n  price_24h={raw.get('avg_price_change_24h',0):+.2f}% | price_7d={raw.get('avg_price_change_7d',0):+.2f}%"
            f"\n  social_volume={raw.get('social_volume',0):,} | sentiment={raw.get('social_sentiment',0)}"
            f"\n  prediction_markets={pm.get('market_count',0)} markets | YES_prob={pm.get('signal',0):.0%}"
            f"\n  components: flow={comps.get('flow_signal',0):+.2f} | "
            f"early_rotation={comps.get('early_rotation',0):+.2f} | "
            f"holdings={comps.get('holdings_signal',0):+.2f} | "
            f"prediction={comps.get('prediction_signal',0):+.2f} | "
            f"momentum={comps.get('price_momentum',0):+.2f} | "
            f"pressure={comps.get('pressure_signal',0):+.2f} | "
            f"social={comps.get('social_signal',0):+.2f}"
        )

        top_tokens = nd.get("top_tokens", [])[:3]
        if top_tokens:
            tok_str = " | ".join(f"{t['symbol']} ${t.get('price',0):.2f} ({t.get('change_24h',0):+.1f}%)" for t in top_tokens)
            lines.append(f"  top_tokens: {tok_str}")

    return "\n".join(lines)


def _call_claude(question: str, context: str) -> str:
    if not ANTHROPIC_API_KEY:
        return "Anthropic API key not configured. Add ANTHROPIC_API_KEY to your .env file."

    payload = json.dumps({
        "model": ANTHROPIC_MODEL,
        "max_tokens": 512,
        "system": SYSTEM_PROMPT,
        "messages": [
            {
                "role": "user",
                "content": f"Here is the current Narrative Pulse dashboard data:\n\n{context}\n\n---\n\nUser question: {question}"
            }
        ]
    }).encode("utf-8")

    req = urllib.request.Request(
        ANTHROPIC_API_URL,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "x-api-key": ANTHROPIC_API_KEY,
            "anthropic-version": "2023-06-01",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read().decode())
            return result["content"][0]["text"]
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        return f"API error {e.code}: {body[:200]}"
    except Exception as e:
        return f"Error calling Claude: {e}"


class DashboardHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self.serve_file(STATIC_DIR / "index.html", "text/html")
        elif self.path == "/api/latest":
            self.serve_file(DATA_DIR / "latest.json", "application/json")
        elif self.path == "/api/history":
            self.serve_file(DATA_DIR / "history.json", "application/json")
        elif self.path.startswith("/static/"):
            self.serve_file(STATIC_DIR / self.path[8:])
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path == "/api/ask":
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length)
            try:
                payload = json.loads(body.decode("utf-8"))
                question = (payload.get("question") or "").strip()
                focused_on = (payload.get("focused_on") or "").strip()  # narrative user has open
            except Exception:
                self.send_json({"error": "bad request"}, 400)
                return

            if not question:
                self.send_json({"error": "question is required"}, 400)
                return

            # Load latest data
            latest_path = DATA_DIR / "latest.json"
            if not latest_path.exists():
                self.send_json({"answer": "No dashboard data yet. Run a data cycle first."})
                return

            data = json.loads(latest_path.read_text(encoding="utf-8"))
            context = _build_context(data)

            # Append which narrative the user is looking at, if any
            if focused_on:
                question = f"[User is currently viewing the {focused_on} narrative detail panel]\n\n{question}"

            answer = _call_claude(question, context)
            self.send_json({"answer": answer})
        else:
            self.send_error(404)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def serve_file(self, path: Path, content_type: str = None):
        if not path.exists():
            self.send_error(404)
            return
        data = path.read_bytes()
        ct = content_type or (
            "application/javascript" if str(path).endswith(".js") else
            "text/css" if str(path).endswith(".css") else
            "text/html" if str(path).endswith(".html") else
            "application/json" if str(path).endswith(".json") else
            "application/octet-stream"
        )
        self.send_response(200)
        self.send_header("Content-Type", ct)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, obj: dict, code: int = 200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        if args and str(args[0]) not in ("200", "204"):
            print(f"[serve] {args[0]} {self.path}")


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
    STATIC_DIR.mkdir(exist_ok=True)
    DATA_DIR.mkdir(exist_ok=True)

    has_key = bool(ANTHROPIC_API_KEY)
    print(f"[serve] Narrative Pulse at http://localhost:{port}")
    print(f"[serve] AI analyst: {'enabled (Claude {ANTHROPIC_MODEL})'.format(ANTHROPIC_MODEL=ANTHROPIC_MODEL) if has_key else 'disabled — set ANTHROPIC_API_KEY in .env'}")

    server = HTTPServer(("0.0.0.0", port), DashboardHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[serve] stopped")


if __name__ == "__main__":
    main()
