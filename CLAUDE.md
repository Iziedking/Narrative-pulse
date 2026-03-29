# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**Narrative Pulse** is a #NansenCLI Challenge submission — a Smart Money Rotation Radar built on Nansen CLI. It detects capital flows between crypto narratives (AI, DeFi, L2, RWA, DePIN, Memecoins, Gaming, LSDs) before price moves. Nansen CLI is the intelligence core (68% of the composite score); CoinGecko, LunarCrush, and Dune are enrichment layers that add price/social context to Nansen's onchain signals.

## Running the System

```bash
# Single run (all data sources)
python main.py

# Preview with mock data (no API calls needed)
python mock_preview.py

# Skip Nansen CLI (faster, no smart money data)
python main.py --skip-nansen

# Skip Telegram alerts
python main.py --skip-telegram

# Output JSON to stdout
python main.py --json

# Daemon mode (runs every 8 hours)
python main.py --daemon

# Start web dashboard (port 3000)
python serve.py
```

**Requirements:** Python 3.9+ and Nansen CLI installed. No pip install needed — zero external dependencies, all stdlib.

## Environment Setup

Copy `.env.example` to `.env` and fill in:
- `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` — required for alerts
- `COINGECKO_API_KEY` — demo key included in `.env.example`
- `DUNE_API_KEY` — optional, demo key included
- `LUNARCRUSH_API_KEY` — optional, free tier key for higher rate limits

## Architecture

### Data Pipeline (`main.py` → `run_cycle()`)
1. **Collectors** run in sequence (Nansen → CoinGecko → LunarCrush → Dune)
2. **Scorer** (`scorer.py`) combines raw data into 7-component composite score per narrative
3. **History** (`history.py`) saves rolling snapshots (last 100) to `data/history.json` and `data/latest.json`
4. **Output** goes to Telegram alerts and/or static HTML (`renderer.py`)

### Collectors (`collectors/`)
Each collector is independent and can be skipped:
- `nansen.py` — wraps the `nansen` CLI via subprocess; runs 10 calls/cycle (5 chains × dex-trades + netflow)
- `coingecko.py` — fetches token prices and category-level market data via HTTP
- `lunarcrush.py` — fetches social volume and sentiment metrics via HTTP; uses `LUNARCRUSH_API_KEY` Bearer token when set
- `dune.py` — optional DEX volume queries via Dune Analytics API

All HTTP requests use Python's stdlib `urllib` — no `requests` library.

### Scoring (`scorer.py`)
7 components with weights (-1.0 to +1.0 output):
| Component | Weight | Source |
|-----------|--------|--------|
| Smart money flow direction | 25% | Nansen |
| Early rotation detection | 25% | Nansen + CoinGecko |
| Price momentum | 12% | CoinGecko |
| Buy/sell pressure ratio | 10% | Nansen |
| Social volume | 10% | LunarCrush |
| Social sentiment | 10% | LunarCrush |
| Unique wallet count | 8% | Nansen |

Signal labels: `STRONG INFLOW` / `INFLOW` / `NEUTRAL` / `OUTFLOW` / `STRONG OUTFLOW`
Rotation tags: `EARLY ROTATION IN` / `SMART EXIT` / `MOMENTUM` / `CAPITULATION`

### Narrative Configuration (`config.py`)
All 8 narratives are defined in `NARRATIVES` dict with:
- `tokens`: dict of `{coingecko_id: symbol}`
- `category`: CoinGecko category ID
- `keywords`: list for token classification
- `color`: hex color for dashboard

To add a new narrative, add an entry to `NARRATIVES` in `config.py`. Signal classification thresholds are also in `config.py`.

### Web Dashboard (`serve.py` + `static/index.html`)
- HTTP server on port 3000, serves `static/index.html`
- API routes: `GET /api/latest` → `data/latest.json`, `GET /api/history` → `data/history.json`
- Frontend is a single-file React SPA with inline JSX compiled via Babel CDN — no build step, no npm

### Signal Accuracy Tracking (`history.py`)
`compute_track_record()` compares past signals against 7-day future prices to validate signal accuracy. Results shown in the dashboard track record section.

## Key Design Constraints
- **Zero external Python dependencies** — do not add pip packages; use stdlib only
- **Single-file React frontend** — keep `static/index.html` self-contained; no npm/build step
- **Mock mode** (`mock_preview.py`) must remain functional as the primary way to test without live API access
