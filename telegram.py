import json
import urllib.request
import urllib.error
from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID


def send_message(text: str, parse_mode: str = "HTML") -> bool:
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("[telegram] no bot token or chat id configured, skipping")
        return False

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = json.dumps({
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": parse_mode,
        "disable_web_page_preview": True,
    }).encode()

    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status == 200
    except Exception as e:
        print(f"[telegram] send failed: {e}")
        return False


def format_alert(scored_data: dict) -> str:
    narratives = scored_data.get("narratives", {})
    rankings = scored_data.get("rankings", [])
    ts = scored_data.get("timestamp", "")[:16].replace("T", " ")

    signal_emoji = {
        "STRONG INFLOW": "🟢🟢",
        "INFLOW": "🟢",
        "NEUTRAL": "⚪",
        "OUTFLOW": "🔴",
        "STRONG OUTFLOW": "🔴🔴",
    }

    rotation_emoji = {
        "EARLY ROTATION IN": "⚡",
        "SMART EXIT": "🚪",
        "MOMENTUM": "🚀",
        "CAPITULATION": "💀",
    }

    lines = [
        "<b>📡 NARRATIVE PULSE</b>",
        f"<i>{ts} UTC</i>",
        "",
        "<b>Smart Money Flow by Narrative</b>",
    ]

    for item in rankings:
        name = item["narrative"]
        data = narratives[name]
        emoji = signal_emoji.get(data["signal"], "⚪")
        score = data["composite_score"]
        price_24h = data["raw"]["avg_price_change_24h"]
        tag = data.get("rotation_tag")
        tag_str = f" {rotation_emoji.get(tag, '')} <b>{tag}</b>" if tag else ""

        lines.append(
            f"{emoji} <b>{name}</b>  {score:+.2f}  |  24h: {price_24h:+.1f}%{tag_str}"
        )

    early_rotations = [
        (n, d) for n, d in narratives.items()
        if d.get("rotation_tag") == "EARLY ROTATION IN"
    ]
    if early_rotations:
        lines.append("")
        lines.append("⚡ <b>Early Rotation Detected:</b>")
        for name, data in early_rotations:
            flow = data["raw"]["net_flow_usd"]
            price = data["raw"]["avg_price_change_24h"]
            lines.append(
                f"  → <b>{name}</b>: Smart money flowing in (${flow:,.0f}) while price flat ({price:+.1f}%)"
            )
            top = data.get("top_tokens", [])[:2]
            if top:
                movers = ", ".join(t["symbol"] for t in top)
                lines.append(f"     Top tokens: {movers}")

    smart_exits = [
        (n, d) for n, d in narratives.items()
        if d.get("rotation_tag") == "SMART EXIT"
    ]
    if smart_exits:
        lines.append("")
        lines.append("🚪 <b>Smart Money Exiting:</b>")
        for name, data in smart_exits:
            flow = data["raw"]["net_flow_usd"]
            price = data["raw"]["avg_price_change_24h"]
            lines.append(
                f"  → <b>{name}</b>: Outflow (${abs(flow):,.0f}) while price still up ({price:+.1f}%)"
            )
            top = data.get("top_tokens", [])[:2]
            if top:
                movers = ", ".join(t["symbol"] for t in top)
                lines.append(f"     Tokens at risk: {movers}")

    lines.append("")
    lines.append("<i>Powered by Nansen CLI + CoinGecko + LunarCrush</i>")
    lines.append("<i>#NansenCLI #NarrativePulse</i>")

    return "\n".join(lines)


def send_alert(scored_data: dict) -> bool:
    text = format_alert(scored_data)
    return send_message(text)
