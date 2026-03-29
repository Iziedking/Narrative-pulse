import os
from pathlib import Path

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)


def _load_dotenv():
    """Load .env file into os.environ using stdlib only (no python-dotenv needed)."""
    env_file = BASE_DIR / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        # Don't overwrite real env vars — process env takes priority
        if key and key not in os.environ:
            os.environ[key] = val


_load_dotenv()

COINGECKO_API_KEY = os.getenv("COINGECKO_API_KEY", "")
COINGECKO_BASE = "https://api.coingecko.com/api/v3"
DUNE_API_KEY = os.getenv("DUNE_API_KEY", "")
LUNARCRUSH_API_KEY = os.getenv("LUNARCRUSH_API_KEY", "")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

CYCLE_HOURS = 8

NARRATIVES = {
    "AI": {
        "color": "#8B5CF6",
        "tokens": {
            "fetch-ai": "FET",
            "render-token": "RENDER",
            "bittensor": "TAO",
            "ocean-protocol": "OCEAN",
            "arkham": "ARKM",
            "worldcoin-wld": "WLD",
            "virtuals-protocol": "VIRTUAL",
            "grass": "GRASS",
            "near": "NEAR",
            "autonolas": "OLAS",
            "nosana": "NOS",
            "aioz-network": "AIOZ",
            "phala-network": "PHA",
            "kip-protocol": "KIP",
        },
        "coingecko_category": "artificial-intelligence",
        "keywords": ["ai", "artificial intelligence", "machine learning", "gpu", "agent", "llm"],
    },
    "DeFi": {
        "color": "#3B82F6",
        "tokens": {
            "aave": "AAVE",
            "uniswap": "UNI",
            "maker": "MKR",
            "lido-dao": "LDO",
            "pendle": "PENDLE",
            "compound-governance-token": "COMP",
            "curve-dao-token": "CRV",
            "gmx": "GMX",
            "jupiter-exchange-solana": "JUP",
            "raydium": "RAY",
            "ethena": "ENA",
            "morpho": "MORPHO",
            "cow-protocol": "COW",
            "balancer": "BAL",
        },
        "coingecko_category": "decentralized-finance-defi",
        "keywords": ["defi", "lending", "dex", "yield", "amm", "liquidity"],
    },
    "L2": {
        "color": "#F59E0B",
        "tokens": {
            "arbitrum": "ARB",
            "optimism": "OP",
            "starknet": "STRK",
            "polygon-ecosystem-token": "POL",
            "mantle": "MNT",
            "immutable-x": "IMX",
            "metis-token": "METIS",
            "zksync": "ZK",
            "scroll": "SCR",
            "taiko": "TAIKO",
            "manta-network": "MANTA",
            "blast": "BLAST",
            "mode-network": "MODE",
        },
        "coingecko_category": "layer-2",
        "keywords": ["l2", "layer 2", "rollup", "scaling", "zk", "optimistic"],
    },
    "RWA": {
        "color": "#10B981",
        "tokens": {
            "ondo-finance": "ONDO",
            "mantra-dao": "OM",
            "centrifuge": "CFG",
            "usual-protocol": "USUAL",
            "realio-network": "RIO",
            "clearpool": "CPOOL",
            "truefi": "TRU",
            "pax-gold": "PAXG",
            "goldfinch": "GFI",
        },
        "coingecko_category": "real-world-assets-rwa",
        "keywords": ["rwa", "real world", "tokenized", "treasury", "yield", "bond"],
    },
    "DePIN": {
        "color": "#EC4899",
        "tokens": {
            "helium": "HNT",
            "filecoin": "FIL",
            "arweave": "AR",
            "akash-network": "AKT",
            "io-net": "IO",
            "grass": "GRASS",
            "iotex": "IOTX",
            "powerledger": "POWR",
            "siacoin": "SC",
            "storj": "STORJ",
            "world-mobile-token": "WMT",
            "deeper-network": "DPR",
        },
        "coingecko_category": "decentralized-physical-infrastructure-network-depin",
        "keywords": ["depin", "infrastructure", "network", "storage", "bandwidth", "compute"],
    },
    "Memecoins": {
        "color": "#F97316",
        "tokens": {
            "dogecoin": "DOGE",
            "shiba-inu": "SHIB",
            "pepe": "PEPE",
            "dogwifcoin": "WIF",
            "bonk": "BONK",
            "brett": "BRETT",
            "popcat": "POPCAT",
            "mog-coin": "MOG",
            "spx6900": "SPX",
            "neiro-ethereum": "NEIRO",
            "turbo": "TURBO",
            "simon-s-cat": "CAT",
            "act-i-the-ai-prophecy": "ACT",
        },
        "coingecko_category": "meme-token",
        "keywords": ["meme", "memecoin", "doge", "cat", "dog"],
    },
    "Gaming": {
        "color": "#06B6D4",
        "tokens": {
            "axie-infinity": "AXS",
            "gala": "GALA",
            "beam-2": "BEAM",
            "pixels": "PIXEL",
            "xai-blockchain": "XAI",
            "ronin": "RON",
            "superverse": "SUPER",
            "echelon-prime": "PRIME",
            "apecoin": "APE",
            "yield-guild-games": "YGG",
            "alien-worlds": "TLM",
            "treasure": "MAGIC",
        },
        "coingecko_category": "gaming",
        "keywords": ["gaming", "gamefi", "metaverse", "play", "nft game"],
    },
    "LSDs": {
        "color": "#A855F7",
        "tokens": {
            "lido-dao": "LDO",
            "rocket-pool": "RPL",
            "frax-share": "FXS",
            "jito-governance-token": "JTO",
            "marinade": "MNDE",
            "eigenlayer": "EIGEN",
            "ether-fi": "ETHFI",
            "ankr": "ANKR",
            "ssv-network": "SSV",
            "stafi": "FIS",
            "puffer-finance": "PUFFER",
            "renzo": "REZ",
            "swell-network": "SWELL",
        },
        "coingecko_category": "liquid-staking-tokens",
        "keywords": ["liquid staking", "lsd", "staking derivative", "restaking", "eigenlayer"],
    },
    "Perps": {
        "color": "#EF4444",
        "tokens": {
            "hyperliquid": "HYPE",
            "dydx": "DYDX",
            "gmx": "GMX",
            "havven": "SNX",
            "vertex-protocol": "VRTX",
            "gains-network": "GNS",
            "perpetual-protocol": "PERP",
            "drift-protocol": "DRIFT",
            "zeta-markets": "ZETA",
            "apollox": "APX",
            "level-finance": "LVL",
            "kwenta": "KWENTA",
        },
        "coingecko_category": "decentralized-derivatives",
        "keywords": ["perps", "perpetual", "derivatives", "leverage", "hyperliquid", "dydx"],
    },
}

ALL_TOKEN_IDS = []
TOKEN_TO_NARRATIVE = {}
for narrative, info in NARRATIVES.items():
    for cg_id, symbol in info["tokens"].items():
        if cg_id not in ALL_TOKEN_IDS:
            ALL_TOKEN_IDS.append(cg_id)
        TOKEN_TO_NARRATIVE[cg_id] = narrative
        TOKEN_TO_NARRATIVE[symbol.lower()] = narrative

# Wrapped token aliases — map to same narrative as underlying
TOKEN_TO_NARRATIVE.update({
    "wtao": "AI",    # Wrapped TAO → AI
    "wrender": "AI", # Wrapped RENDER
    "wfet": "AI",    # Wrapped FET
    # skip generic wrapped tokens (wbtc, weth, wbnb) — not narrative-specific
})

NANSEN_CHAINS = ["ethereum", "solana", "base", "arbitrum", "bnb", "polygon", "optimism", "avalanche"]

# Maps Nansen token_sectors values → narrative keys
# This is the primary classification for tokens not in TOKEN_TO_NARRATIVE
NANSEN_SECTOR_MAP = {
    "Artificial Intelligence": "AI",
    "AI Agents": "AI",
    "AI Infrastructure": "AI",
    "Scaling & Connectivity": "L2",
    "Layer 2": "L2",
    "DeFi Lending (Money Markets)": "DeFi",
    "Decentralised Exchanges": "DeFi",
    "Yield Farming Protocols": "DeFi",
    "DeFi": "DeFi",
    "Decentralized Finance": "DeFi",
    "Memecoins": "Memecoins",
    "Meme": "Memecoins",
    "GameFi": "Gaming",
    "Gaming": "Gaming",
    "Metaverse": "Gaming",
    "Perps, Options and Derivatives": "Perps",
    "Perpetuals": "Perps",
    "Derivatives": "Perps",
    "RWAs": "RWA",
    "Real-World Assets": "RWA",
    "Liquid Staking": "LSDs",
    "Liquid Staking Tokens": "LSDs",
    "Restaking": "LSDs",
    "Decentralized Physical Infrastructure": "DePIN",
    "DePIN": "DePIN",
    "Infrastructure": "DePIN",
}

SIGNAL_THRESHOLDS = {
    "strong_inflow": 0.7,
    "moderate_inflow": 0.4,
    "neutral_low": -0.3,
    "neutral_high": 0.3,
    "moderate_outflow": -0.4,
    "strong_outflow": -0.7,
}
