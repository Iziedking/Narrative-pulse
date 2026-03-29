import json
from datetime import datetime, timezone
from pathlib import Path
from config import DATA_DIR, NARRATIVES


def fmt_usd(val: float) -> str:
    if abs(val) >= 1_000_000_000:
        return f"${val/1_000_000_000:.1f}B"
    if abs(val) >= 1_000_000:
        return f"${val/1_000_000:.1f}M"
    if abs(val) >= 1_000:
        return f"${val/1_000:.1f}K"
    return f"${val:.0f}"


def score_to_hsl(score: float) -> str:
    if score > 0:
        h = 145
        s = min(80, int(score * 80))
        l = max(15, 30 - int(score * 15))
    elif score < 0:
        h = 0
        s = min(80, int(abs(score) * 80))
        l = max(15, 30 - int(abs(score) * 15))
    else:
        h = 0
        s = 0
        l = 20
    return f"hsl({h}, {s}%, {l}%)"


def generate_dashboard(scored_data: dict, history: list[dict]):
    narratives = scored_data.get("narratives", {})
    rankings = scored_data.get("rankings", [])
    track = scored_data.get("track_record", {})
    ts = scored_data.get("timestamp", datetime.now(timezone.utc).isoformat())

    narrative_cards = ""
    for item in rankings:
        name = item["narrative"]
        d = narratives[name]
        score = d["composite_score"]
        signal = d["signal"]
        tag = d.get("rotation_tag")
        color = NARRATIVES[name]["color"]
        raw = d.get("raw", {})

        bg_color = score_to_hsl(score)

        signal_class = "signal-inflow" if "INFLOW" in signal else "signal-outflow" if "OUTFLOW" in signal else "signal-neutral"

        tag_html = f'<span class="rotation-tag tag-{tag.lower().replace(" ", "-")}">{tag}</span>' if tag else ""

        price_24h = raw.get("avg_price_change_24h", 0)
        price_7d = raw.get("avg_price_change_7d", 0)
        net_flow = raw.get("net_flow_usd", 0)
        wallets = raw.get("unique_wallets", 0)
        trades = raw.get("trade_count", 0)

        price_24h_class = "positive" if price_24h > 0 else "negative" if price_24h < 0 else ""
        price_7d_class = "positive" if price_7d > 0 else "negative" if price_7d < 0 else ""
        flow_class = "positive" if net_flow > 0 else "negative" if net_flow < 0 else ""

        top_tokens_html = ""
        for t in d.get("top_tokens", [])[:3]:
            tc = "positive" if t.get("change_24h", 0) > 0 else "negative"
            top_tokens_html += f'''<div class="token-row">
                <span class="token-sym">{t.get("symbol", "")}</span>
                <span class="token-price">${t.get("price", 0):,.2f}</span>
                <span class="token-change {tc}">{t.get("change_24h", 0):+.1f}%</span>
            </div>'''

        # Score component mini-bars
        components = d.get("components", {})
        comp_labels = [
            ("flow_signal",      "Smart Money"),
            ("early_rotation",   "Early Rotat."),
            ("pressure_signal",  "Buy Pressure"),
            ("price_momentum",   "Price Mom."),
            ("social_signal",    "Social"),
            ("sentiment_signal", "Sentiment"),
            ("wallet_signal",    "Wallets"),
        ]
        comp_html = '<div class="card-components">'
        for key, label in comp_labels:
            val = components.get(key, 0)
            pct = abs(val) * 50  # 0–50% from center
            fill_class = "pos" if val >= 0 else "neg"
            val_class = "positive" if val >= 0 else "negative"
            comp_html += f'<div class="comp-row"><span class="comp-label">{label}</span><div class="comp-track"><div class="comp-center-line"></div><div class="comp-fill {fill_class}" style="width:{pct:.0f}%"></div></div><span class="comp-val {val_class}">{val:+.2f}</span></div>'
        comp_html += '</div>'

        # Social metrics mini-section
        social_vol = raw.get("social_volume", 0)
        sentiment_val = raw.get("social_sentiment", 0)
        galaxy = raw.get("galaxy_score", 0)
        social_html = ""
        if social_vol > 0 or galaxy > 0:
            social_html = '<div class="card-social">'
            if galaxy > 0:
                galaxy_pct = min(galaxy, 100)
                social_html += f'<div class="social-row"><span class="social-label">Galaxy</span><div class="social-track"><div class="social-fill" style="width:{galaxy_pct:.0f}%"></div></div><span class="social-val">{galaxy:.0f}</span></div>'
            if sentiment_val > 0:
                sent_pct = (sentiment_val / 5) * 100
                sent_color = "#22c55e" if sentiment_val >= 3.5 else "#ef4444" if sentiment_val < 2.5 else "#f59e0b"
                social_html += f'<div class="social-row"><span class="social-label">Sentiment</span><div class="social-track"><div class="sentiment-fill" style="width:{sent_pct:.0f}%;background:{sent_color}"></div></div><span class="social-val">{sentiment_val:.1f}</span></div>'
            if social_vol > 0:
                vol_k = social_vol / 1000
                social_html += f'<div class="social-row"><span class="social-label">Mentions</span><span class="social-vol">{vol_k:.0f}K</span></div>'
            social_html += '</div>'

        narrative_cards += f'''
        <div class="narrative-card" style="--card-accent: {color}; --card-bg: {bg_color}">
            <div class="card-header">
                <div class="card-title-row">
                    <h3 class="card-name">{name}</h3>
                    <span class="card-score {signal_class}">{score:+.2f}</span>
                </div>
                <div class="card-signal-row">
                    <span class="signal-badge {signal_class}">{signal}</span>
                    {tag_html}
                </div>
            </div>
            <div class="card-metrics">
                <div class="metric">
                    <span class="metric-label">Net Flow</span>
                    <span class="metric-value {flow_class}">{fmt_usd(net_flow)}</span>
                </div>
                <div class="metric">
                    <span class="metric-label">24h</span>
                    <span class="metric-value {price_24h_class}">{price_24h:+.1f}%</span>
                </div>
                <div class="metric">
                    <span class="metric-label">7d</span>
                    <span class="metric-value {price_7d_class}">{price_7d:+.1f}%</span>
                </div>
                <div class="metric">
                    <span class="metric-label">Wallets</span>
                    <span class="metric-value">{wallets}</span>
                </div>
            </div>
            {comp_html}
            {social_html}
            <div class="card-tokens">
                {top_tokens_html}
            </div>
        </div>'''

    ranking_rows = ""
    for i, item in enumerate(rankings):
        name = item["narrative"]
        d = narratives[name]
        score = d["composite_score"]
        signal_class = "positive" if score > 0 else "negative" if score < 0 else ""
        bar_width = int(abs(score) * 100)
        bar_class = "bar-positive" if score > 0 else "bar-negative"
        ranking_rows += f'''
        <div class="rank-row">
            <span class="rank-num">#{i+1}</span>
            <span class="rank-name">{name}</span>
            <div class="rank-bar-container">
                <div class="rank-bar {bar_class}" style="width: {bar_width}%"></div>
            </div>
            <span class="rank-score {signal_class}">{score:+.2f}</span>
        </div>'''

    history_rows = ""
    snap_count = len(history)
    if snap_count >= 2:
        for record in track.get("records", [])[-10:]:
            correct_class = "correct" if record["correct"] else "wrong"
            icon = "✓" if record["correct"] else "✗"
            history_rows += f'''
            <div class="history-row {correct_class}">
                <span class="hist-icon">{icon}</span>
                <span class="hist-narrative">{record["narrative"]}</span>
                <span class="hist-signal">{record["signal"]}</span>
                <span class="hist-price">{record["price_at_signal"]:+.1f}% → {record["price_now_7d"]:+.1f}%</span>
            </div>'''

    accuracy = track.get("accuracy", 0)
    total_signals = track.get("total_signals", 0)

    track_section = ""
    if total_signals > 0:
        track_section = f'''
        <section class="track-record">
            <h2>Signal Track Record</h2>
            <div class="track-stats">
                <div class="track-stat">
                    <span class="stat-num">{total_signals}</span>
                    <span class="stat-label">Signals</span>
                </div>
                <div class="track-stat">
                    <span class="stat-num">{track.get("correct", 0)}</span>
                    <span class="stat-label">Correct</span>
                </div>
                <div class="track-stat">
                    <span class="stat-num">{accuracy}%</span>
                    <span class="stat-label">Accuracy</span>
                </div>
            </div>
            <div class="history-list">{history_rows}</div>
        </section>'''
    else:
        track_section = '''
        <section class="track-record">
            <h2>Signal Track Record</h2>
            <p class="track-pending">Collecting data — track record will appear after 2+ cycles</p>
        </section>'''

    display_time = ts[:19].replace("T", " ") + " UTC"

    html = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Narrative Pulse — Smart Money Rotation Radar</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600;700&family=Outfit:wght@300;400;600;700;800&display=swap" rel="stylesheet">
<style>
* {{ margin: 0; padding: 0; box-sizing: border-box; }}

body {{
    background: #08090e;
    color: #c8ccd4;
    font-family: 'Outfit', sans-serif;
    min-height: 100vh;
    overflow-x: hidden;
}}

.grain {{
    position: fixed; top: 0; left: 0; width: 100%; height: 100%;
    background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)' opacity='0.03'/%3E%3C/svg%3E");
    pointer-events: none; z-index: 9999;
}}

.container {{
    max-width: 1400px;
    margin: 0 auto;
    padding: 40px 24px;
}}

header {{
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    margin-bottom: 48px;
    flex-wrap: wrap;
    gap: 16px;
}}

.brand {{
    display: flex;
    flex-direction: column;
    gap: 4px;
}}

.brand h1 {{
    font-size: 32px;
    font-weight: 800;
    color: #f0f2f5;
    letter-spacing: -0.5px;
    line-height: 1;
}}

.brand h1 .accent {{
    background: linear-gradient(135deg, #22c55e, #06b6d4);
    -webkit-background-clip: text;
    background-clip: text;
    -webkit-text-fill-color: transparent;
}}

.brand .tagline {{
    font-size: 14px;
    color: #6b7280;
    font-weight: 400;
}}

.header-meta {{
    text-align: right;
    font-family: 'JetBrains Mono', monospace;
    font-size: 12px;
    color: #6b7280;
}}

.header-meta .live-dot {{
    display: inline-block;
    width: 6px; height: 6px;
    background: #22c55e;
    border-radius: 50%;
    margin-right: 6px;
    animation: pulse 2s infinite;
}}

@keyframes pulse {{
    0%, 100% {{ opacity: 1; }}
    50% {{ opacity: 0.3; }}
}}

.section-title {{
    font-size: 13px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 1.5px;
    color: #6b7280;
    margin-bottom: 20px;
}}

.grid {{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
    gap: 16px;
    margin-bottom: 48px;
}}

.narrative-card {{
    background: var(--card-bg, #111318);
    border: 1px solid #1e2028;
    border-radius: 12px;
    padding: 20px;
    transition: border-color 0.2s, transform 0.2s;
    border-left: 3px solid var(--card-accent, #555);
}}

.narrative-card:hover {{
    border-color: var(--card-accent);
    transform: translateY(-2px);
}}

.card-header {{ margin-bottom: 16px; }}

.card-title-row {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 8px;
}}

.card-name {{
    font-size: 18px;
    font-weight: 700;
    color: #f0f2f5;
}}

.card-score {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 18px;
    font-weight: 700;
}}

.card-signal-row {{
    display: flex;
    gap: 8px;
    align-items: center;
    flex-wrap: wrap;
}}

.signal-badge {{
    font-size: 11px;
    font-weight: 600;
    padding: 3px 10px;
    border-radius: 100px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}}

.signal-inflow {{ color: #22c55e; }}
.signal-badge.signal-inflow {{ background: rgba(34, 197, 94, 0.12); color: #22c55e; }}
.signal-outflow {{ color: #ef4444; }}
.signal-badge.signal-outflow {{ background: rgba(239, 68, 68, 0.12); color: #ef4444; }}
.signal-neutral {{ color: #6b7280; }}
.signal-badge.signal-neutral {{ background: rgba(107, 114, 128, 0.12); color: #6b7280; }}

.rotation-tag {{
    font-size: 10px;
    font-weight: 700;
    padding: 3px 8px;
    border-radius: 4px;
    text-transform: uppercase;
    letter-spacing: 0.8px;
    animation: tag-glow 2s infinite;
}}

.tag-early-rotation-in {{
    background: rgba(250, 204, 21, 0.15);
    color: #facc15;
    border: 1px solid rgba(250, 204, 21, 0.3);
}}

.tag-smart-exit {{
    background: rgba(239, 68, 68, 0.15);
    color: #f87171;
    border: 1px solid rgba(239, 68, 68, 0.3);
}}

.tag-momentum {{
    background: rgba(34, 197, 94, 0.15);
    color: #4ade80;
    border: 1px solid rgba(34, 197, 94, 0.3);
}}

.tag-capitulation {{
    background: rgba(168, 85, 247, 0.15);
    color: #c084fc;
    border: 1px solid rgba(168, 85, 247, 0.3);
}}

@keyframes tag-glow {{
    0%, 100% {{ opacity: 1; }}
    50% {{ opacity: 0.7; }}
}}

.card-metrics {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 8px;
    margin-bottom: 14px;
}}

.metric {{
    display: flex;
    flex-direction: column;
    gap: 2px;
}}

.metric-label {{
    font-size: 10px;
    color: #6b7280;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}}

.metric-value {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 13px;
    font-weight: 600;
    color: #c8ccd4;
}}

.positive {{ color: #22c55e !important; }}
.negative {{ color: #ef4444 !important; }}

.card-tokens {{
    border-top: 1px solid #1e2028;
    padding-top: 10px;
    display: flex;
    flex-direction: column;
    gap: 4px;
}}

.token-row {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 12px;
}}

.token-sym {{
    font-family: 'JetBrains Mono', monospace;
    font-weight: 600;
    color: #9ca3af;
    width: 60px;
}}

.token-price {{
    font-family: 'JetBrains Mono', monospace;
    color: #c8ccd4;
    flex: 1;
    text-align: right;
    margin-right: 12px;
}}

.token-change {{
    font-family: 'JetBrains Mono', monospace;
    font-weight: 600;
    width: 65px;
    text-align: right;
}}

.rankings {{
    margin-bottom: 48px;
}}

.rank-row {{
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 10px 0;
    border-bottom: 1px solid #13151a;
}}

.rank-num {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 12px;
    color: #6b7280;
    width: 30px;
}}

.rank-name {{
    font-weight: 600;
    width: 100px;
    color: #e5e7eb;
    font-size: 14px;
}}

.rank-bar-container {{
    flex: 1;
    height: 8px;
    background: #13151a;
    border-radius: 4px;
    overflow: hidden;
}}

.rank-bar {{
    height: 100%;
    border-radius: 4px;
    transition: width 0.6s ease;
}}

.bar-positive {{ background: linear-gradient(90deg, #22c55e, #16a34a); }}
.bar-negative {{ background: linear-gradient(90deg, #ef4444, #dc2626); }}

.rank-score {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 14px;
    font-weight: 700;
    width: 60px;
    text-align: right;
}}

.track-record {{
    margin-bottom: 48px;
}}

.track-record h2 {{
    font-size: 13px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 1.5px;
    color: #6b7280;
    margin-bottom: 20px;
}}

.track-stats {{
    display: flex;
    gap: 32px;
    margin-bottom: 20px;
}}

.track-stat {{
    display: flex;
    flex-direction: column;
    gap: 2px;
}}

.stat-num {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 28px;
    font-weight: 700;
    color: #f0f2f5;
}}

.stat-label {{
    font-size: 12px;
    color: #6b7280;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}}

.track-pending {{
    color: #4b5563;
    font-style: italic;
    font-size: 14px;
}}

.history-list {{
    display: flex;
    flex-direction: column;
    gap: 4px;
}}

.history-row {{
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 6px 12px;
    border-radius: 6px;
    font-size: 13px;
}}

.history-row.correct {{ background: rgba(34, 197, 94, 0.06); }}
.history-row.wrong {{ background: rgba(239, 68, 68, 0.06); }}

.hist-icon {{
    font-weight: 700;
    width: 16px;
}}

.correct .hist-icon {{ color: #22c55e; }}
.wrong .hist-icon {{ color: #ef4444; }}

.hist-narrative {{
    font-weight: 600;
    width: 90px;
    color: #e5e7eb;
}}

.hist-signal {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 11px;
    width: 120px;
    color: #9ca3af;
}}

.hist-price {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 12px;
    color: #9ca3af;
}}

footer {{
    text-align: center;
    padding: 32px 0;
    border-top: 1px solid #13151a;
    color: #4b5563;
    font-size: 12px;
}}

footer a {{
    color: #6b7280;
    text-decoration: none;
}}

footer a:hover {{ color: #22c55e; }}

.card-components {{
    border-top: 1px solid #1e2028;
    padding-top: 8px;
    margin-bottom: 8px;
    display: flex;
    flex-direction: column;
    gap: 3px;
}}
.comp-row {{
    display: flex;
    align-items: center;
    gap: 5px;
}}
.comp-label {{
    font-size: 9px;
    text-transform: uppercase;
    letter-spacing: 0.4px;
    color: #4b5563;
    width: 76px;
    flex-shrink: 0;
}}
.comp-track {{
    flex: 1;
    height: 4px;
    background: #1a1d24;
    border-radius: 2px;
    position: relative;
    overflow: hidden;
}}
.comp-center-line {{
    position: absolute;
    left: 50%;
    top: 0;
    width: 1px;
    height: 100%;
    background: #2d3340;
}}
.comp-fill {{
    position: absolute;
    height: 100%;
    border-radius: 2px;
    top: 0;
}}
.comp-fill.pos {{ left: 50%; background: #22c55e; }}
.comp-fill.neg {{ right: 50%; background: #ef4444; }}
.comp-val {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 9px;
    width: 34px;
    text-align: right;
    flex-shrink: 0;
}}

.card-social {{
    border-top: 1px solid #1e2028;
    padding-top: 8px;
    margin-bottom: 8px;
    display: flex;
    flex-direction: column;
    gap: 3px;
}}
.social-row {{
    display: flex;
    align-items: center;
    gap: 5px;
}}
.social-label {{
    font-size: 9px;
    text-transform: uppercase;
    letter-spacing: 0.4px;
    color: #4b5563;
    width: 58px;
    flex-shrink: 0;
}}
.social-track {{
    flex: 1;
    height: 4px;
    background: #1a1d24;
    border-radius: 2px;
    overflow: hidden;
}}
.social-fill {{
    height: 100%;
    border-radius: 2px;
    background: linear-gradient(90deg, #6366f1, #8b5cf6);
}}
.sentiment-fill {{
    height: 100%;
    border-radius: 2px;
}}
.social-val {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 9px;
    width: 30px;
    text-align: right;
    color: #9ca3af;
    flex-shrink: 0;
}}
.social-vol {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 9px;
    color: #6b7280;
}}

@media (max-width: 768px) {{
    .container {{ padding: 20px 16px; }}
    .grid {{ grid-template-columns: 1fr; }}
    .card-metrics {{ grid-template-columns: repeat(2, 1fr); }}
    header {{ flex-direction: column; }}
    .header-meta {{ text-align: left; }}
    .brand h1 {{ font-size: 24px; }}
}}
</style>
</head>
<body>
<div class="grain"></div>
<div class="container">
    <header>
        <div class="brand">
            <h1>Narrative <span class="accent">Pulse</span></h1>
            <span class="tagline">Smart Money Rotation Radar — Where capital flows before price follows</span>
        </div>
        <div class="header-meta">
            <div><span class="live-dot"></span>Last updated: {display_time}</div>
            <div>Cycles: {len(history) + 1} | Sources: Nansen CLI · CoinGecko · LunarCrush</div>
        </div>
    </header>

    <div class="section-title">Narrative Heatmap — Ranked by Smart Money Flow</div>
    <div class="grid">
        {narrative_cards}
    </div>

    <div class="section-title">Flow Rankings</div>
    <div class="rankings">
        {ranking_rows}
    </div>

    {track_section}

    <footer>
        Narrative Pulse — Powered by
        <a href="https://github.com/nansen-ai/nansen-cli" target="_blank">Nansen CLI</a> ·
        <a href="https://www.coingecko.com/en/api" target="_blank">CoinGecko</a> ·
        <a href="https://lunarcrush.com/developers/api/introduction" target="_blank">LunarCrush</a>
        &nbsp;·&nbsp; #NansenCLI Challenge
    </footer>
</div>
</body>
</html>'''

    out_path = DATA_DIR / "dashboard.html"
    out_path.write_text(html, encoding="utf-8")
    print(f"[renderer] dashboard written to {out_path}")
    return out_path
