# Narrative Pulse

Smart Money Rotation Radar — built with [Nansen CLI](https://agents.nansen.ai) for the [#NansenCLI Challenge](https://x.com/nansen_ai).

Detects where smart money is rotating between crypto narratives before price follows. Nansen CLI is the intelligence core — 5 commands, 8 chains, every cycle. CoinGecko, LunarCrush, and Polymarket add price, social, and prediction context to the onchain signal.


## Nansen CLI — 5 Commands, 8 Chains

Every cycle runs 26 CLI calls across four data types:

**DEX trades** — buy/sell pressure and unique wallet count per narrative, across 8 chains:
```bash
nansen research smart-money dex-trades --chain <chain> --timeframe 24h --limit 100
```

**Netflow** — net capital movement by token, the primary flow direction signal, 8 chains:
```bash
nansen research smart-money netflow --chain <chain> --timeframe 24h --limit 50
```

**Holdings** — what smart money is currently holding (existing conviction, not just today's trades), 8 chains:
```bash
nansen research smart-money holdings --chain <chain> --limit 50
```

**Perp trades** — Hyperliquid perpetual positioning, long/short breakdown:
```bash
nansen research smart-money perp-trades --limit 50
```

**Prediction market screener** — Polymarket probability for narrative-relevant questions:
```bash
nansen research pm market-screener --limit 100
```


## Signal Logic

The core signal fires when Nansen shows net inflow into a narrative while price is still flat or falling. That gap between what smart wallets are doing and what the market has priced in is the edge.

```
Smart money net inflow (Nansen) + price still flat    ->  EARLY ROTATION IN
Smart money outflow (Nansen)    + price still rising  ->  SMART EXIT
Smart money outflow > 1.5 std devs vs peers          ->  CROSS-NARRATIVE ROTATION OUT
```

Cross-narrative rotation is a second-pass signal: a z-score of each narrative's flow against the mean across all 9. A narrative pulling flow at +2.5 std devs above average while others are flat is a different signal than a narrative with a positive score in isolation.


## Composite Score

9 components, output range -1.0 to +1.0. Nansen CLI powers 64% of the score.

| Weight | Component | Source |
|--------|-----------|--------|
| 22% | Smart money flow direction | Nansen netflow |
| 22% | Early rotation detection | Nansen netflow + CoinGecko |
| 8%  | Buy/sell pressure ratio | Nansen dex-trades |
| 4%  | Unique smart wallet count | Nansen dex-trades |
| 8%  | Smart money holdings conviction | Nansen holdings |
| 8%  | Prediction market signal | Nansen pm + Polymarket |
| 10% | Price momentum | CoinGecko |
| 10% | Social volume | LunarCrush |
| 8%  | Social sentiment | LunarCrush |

Token classification uses Nansen's native `token_sectors` field — every DEX trade and netflow item carries sector tags that map directly to narrative buckets, so untracked tokens are still classified correctly without hardcoded lists.


## Narratives Tracked

9 narratives across 8 chains (ethereum, solana, base, arbitrum, bnb, polygon, optimism, avalanche):

| Narrative | Key Tokens |
|-----------|-----------|
| AI | RENDER, TAO, FET, WLD, VIRTUAL, NEAR |
| DeFi | AAVE, UNI, PENDLE, GMX, JUP, MORPHO |
| L2 | ARB, OP, STRK, POL, MNT, ZK |
| RWA | ONDO, OM, CFG, USUAL, PAXG |
| DePIN | HNT, FIL, AR, AKT, IO |
| Memecoins | DOGE, SHIB, PEPE, WIF, BONK |
| Gaming | AXS, GALA, BEAM, PIXEL, RON |
| LSDs | LDO, RPL, JTO, EIGEN, ETHFI |
| Perps | HYPE, DYDX, SNX, GMX, DRIFT |


## Setup

```bash
# Install Nansen CLI
npm install -g nansen-cli
nansen login --api-key YOUR_NANSEN_KEY

# Clone and configure
git clone https://github.com/YOUR_USER/narrative-pulse.git
cd narrative-pulse
cp .env.example .env
# Fill in .env — see .env.example for all keys
```

No pip installs. Pure Python stdlib: `urllib`, `json`, `subprocess`, `http.server`.


## Usage

```bash
# Preview with mock data (no API calls needed)
python mock_preview.py
python serve.py        # http://localhost:3000

# Single run with all live data sources
python main.py

# Skip Nansen CLI
python main.py --skip-nansen --skip-telegram

# Daemon mode — runs every 8 hours
python main.py --daemon

# Output JSON to stdout
python main.py --json
```

The dashboard has an AI Analyst chat (requires `ANTHROPIC_API_KEY` in `.env`) — ask questions like "Is now a good time to rotate into RWA?" and get a breakdown of the signal data.


## Architecture

```
Nansen CLI (26 calls/cycle)
├─ dex-trades x 8 chains    ->  buy/sell pressure, wallet count
├─ netflow x 8 chains       ->  net flow direction (primary signal)
├─ holdings x 8 chains      ->  existing conviction / position size
├─ perp-trades x 1          ->  Hyperliquid long/short positioning
└─ pm market-screener x 1   ->  Polymarket prediction signal
         |
         v
    scorer.py  <-  CoinGecko (price context, category market cap)
         |     <-  LunarCrush (social volume + sentiment)
         |     <-  Dune (DEX volume cross-check, optional)
         |
    history.py                rolling 100 snapshots
    telegram.py               alerts on signal change
    serve.py + index.html     live dashboard + AI analyst chat
```


## Nansen CLI Credit Usage

| Command | Chains | Calls/Cycle | Credits |
|---------|--------|-------------|---------|
| smart-money dex-trades | 8 | 8 | ~8 |
| smart-money netflow | 8 | 8 | ~8 |
| smart-money holdings | 8 | 8 | ~8 |
| smart-money perp-trades | 1 | 1 | ~1 |
| research pm market-screener | 1 | 1 | ~1 |
| **Total** | | **26/cycle** | **~26** |

At 3 cycles/day (8h daemon): ~78 credits/day.


## License

MIT — built for the #NansenCLI Challenge
