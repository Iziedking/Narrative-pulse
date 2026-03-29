from datetime import datetime, timezone
import math
from config import NARRATIVES


def normalize(value: float, low: float, high: float) -> float:
    if high == low:
        return 0.0
    clamped = max(low, min(high, value))
    return (clamped - low) / (high - low) * 2 - 1  # returns -1 to +1


def compute_rotation_intensity(scores: dict) -> None:
    """Add rotation_intensity (z-score vs mean flow) to each narrative in-place."""
    flows = [d["components"]["flow_signal"] for d in scores.values()]
    if len(flows) < 2:
        for d in scores.values():
            d["rotation_intensity"] = 0.0
            d["cross_narrative_tag"] = None
        return

    mean_flow = sum(flows) / len(flows)
    variance = sum((f - mean_flow) ** 2 for f in flows) / len(flows)
    std_flow = math.sqrt(variance) if variance > 0 else 1.0

    for data in scores.values():
        flow = data["components"]["flow_signal"]
        z = (flow - mean_flow) / std_flow
        data["rotation_intensity"] = round(z, 2)
        if z > 1.5:
            data["cross_narrative_tag"] = "CROSS-NARRATIVE ROTATION IN"
        elif z < -1.5:
            data["cross_narrative_tag"] = "CROSS-NARRATIVE ROTATION OUT"
        else:
            data["cross_narrative_tag"] = None


def score_narratives(
    nansen_data: dict,
    coingecko_data: dict,
    dune_data: dict,
    social_data: dict = None,
    prediction_data: dict = None,
) -> dict:
    scores = {}
    social_data = social_data or {}
    prediction_data = prediction_data or {}

    all_net_flows = [v.get("net_flow_usd", 0) for v in nansen_data.values()]
    max_flow = max(abs(f) for f in all_net_flows) if all_net_flows and max(abs(f) for f in all_net_flows) > 0 else 1

    all_social_vols = [v.get("social_volume", 0) for v in social_data.values()] if social_data else [0]
    max_social = max(all_social_vols) if all_social_vols and max(all_social_vols) > 0 else 1

    all_holdings = [v.get("holdings_value", 0) for v in nansen_data.values()]
    max_holdings = max(all_holdings) if all_holdings and max(all_holdings) > 0 else 1

    for narrative in NARRATIVES:
        ns = nansen_data.get(narrative, {})
        cg = coingecko_data.get(narrative, {})
        dn = dune_data.get(narrative, {})
        sc = social_data.get(narrative, {})
        pm = prediction_data.get(narrative, {})

        net_flow = ns.get("net_flow_usd", 0)
        buy_vol = ns.get("buy_volume", 0)
        sell_vol = ns.get("sell_volume", 0)
        trade_count = ns.get("trade_count", 0)
        unique_wallets = ns.get("unique_wallets", 0)
        holdings_value = ns.get("holdings_value", 0)
        holders_count = ns.get("holders_count", 0)
        perp_long = ns.get("perp_long_volume", 0)
        perp_short = ns.get("perp_short_volume", 0)

        price_24h = cg.get("avg_price_change_24h", 0)
        price_7d = cg.get("avg_price_change_7d", 0)
        cat_mcap_change = cg.get("category_market_cap_change_24h", 0)
        cg_volume = cg.get("total_token_volume_24h", 0)

        dune_volume = dn.get("dex_volume_24h", 0)

        # --- Signal Components (each -1 to +1) ---

        flow_signal = normalize(net_flow, -max_flow, max_flow) if max_flow > 0 else 0

        buy_ratio = (buy_vol / (buy_vol + sell_vol)) if (buy_vol + sell_vol) > 0 else 0.5
        pressure_signal = (buy_ratio - 0.5) * 2

        wallet_signal = min(unique_wallets / 20, 1.0) if unique_wallets > 0 else 0

        # Smart money holdings conviction — normalized vs max across all narratives
        holdings_signal = normalize(holdings_value, 0, max_holdings) if max_holdings > 0 else 0

        # Blend 24h (60%) and 7d (40%) momentum for more robust signal
        momentum_24h = normalize(price_24h, -15, 15)
        momentum_7d = normalize(price_7d, -30, 30)
        price_momentum = (momentum_24h * 0.6) + (momentum_7d * 0.4)

        # Social signal: blend volume (40%), galaxy score (35%), alt rank (25%)
        social_volume = sc.get("social_volume", 0)
        social_sentiment = sc.get("sentiment", 0)
        galaxy = sc.get("galaxy_score", 0)
        alt_rank = sc.get("alt_rank", 0)

        social_vol_norm = normalize(social_volume, 0, max_social) if max_social > 0 else 0
        galaxy_norm = normalize(galaxy, 0, 100) if galaxy > 0 else 0
        altrank_norm = normalize(10000 - alt_rank, 0, 10000) if alt_rank > 0 else 0

        if galaxy > 0 or alt_rank > 0:
            social_signal = (social_vol_norm * 0.40) + (galaxy_norm * 0.35) + (altrank_norm * 0.25)
        else:
            social_signal = social_vol_norm

        sentiment_signal = normalize(social_sentiment, 1, 5) if social_sentiment > 0 else 0

        # Prediction market signal: avg YES probability mapped from [0,1] to [-1,+1]
        # 0.5 = neutral, >0.5 = bullish, <0.5 = bearish
        pred_prob = pm.get("prediction_signal", 0)
        prediction_signal = (pred_prob - 0.5) * 2 if pred_prob > 0 else 0

        # Early rotation: use volatility-adjusted threshold (min 3%, scales with 7d move)
        volatility_threshold = max(abs(price_7d) * 0.3, 3.0)
        smart_exit_threshold = max(abs(price_7d) * 0.2, 3.0)

        if flow_signal > 0.2 and price_24h < volatility_threshold:
            early_rotation = 0.8   # smart money flowing in before price catches up
        elif flow_signal > 0.2 and price_24h > volatility_threshold * 3:
            early_rotation = -0.2  # flowing in but price already moved — chasing
        elif flow_signal < -0.2 and price_24h > smart_exit_threshold:
            early_rotation = -0.8  # smart money exiting while price still elevated
        elif flow_signal < -0.2 and price_24h < -volatility_threshold:
            early_rotation = 0.1   # capitulation — potential reversal signal
        else:
            early_rotation = 0

        # Updated weights: 8 components, total 100%
        composite = (
            flow_signal      * 0.22 +
            early_rotation   * 0.22 +
            pressure_signal  * 0.08 +
            holdings_signal  * 0.08 +
            price_momentum   * 0.10 +
            prediction_signal * 0.08 +
            social_signal    * 0.10 +
            sentiment_signal * 0.08 +
            wallet_signal    * 0.04
        )
        composite = max(-1.0, min(1.0, composite))

        if composite >= 0.5:
            signal = "STRONG INFLOW"
            label = "Smart money is accumulating hard"
        elif composite >= 0.2:
            signal = "INFLOW"
            label = "Net positive smart money activity"
        elif composite <= -0.5:
            signal = "STRONG OUTFLOW"
            label = "Smart money is exiting"
        elif composite <= -0.2:
            signal = "OUTFLOW"
            label = "Net negative smart money activity"
        else:
            signal = "NEUTRAL"
            label = "No strong directional signal"

        # Early rotation detection (the money signal)
        if flow_signal > 0.3 and -5 < price_24h < volatility_threshold:
            rotation_tag = "EARLY ROTATION IN"
        elif flow_signal < -0.3 and price_24h > smart_exit_threshold:
            rotation_tag = "SMART EXIT"
        elif flow_signal > 0.3 and price_24h > volatility_threshold * 3:
            rotation_tag = "MOMENTUM"
        elif flow_signal < -0.2 and price_24h < -volatility_threshold:
            rotation_tag = "CAPITULATION"
        else:
            rotation_tag = None

        scores[narrative] = {
            "composite_score": round(composite, 3),
            "signal": signal,
            "signal_label": label,
            "rotation_tag": rotation_tag,
            "rotation_intensity": 0.0,      # filled by compute_rotation_intensity()
            "cross_narrative_tag": None,    # filled by compute_rotation_intensity()
            "components": {
                "flow_signal": round(flow_signal, 3),
                "early_rotation": round(early_rotation, 3),
                "pressure_signal": round(pressure_signal, 3),
                "holdings_signal": round(holdings_signal, 3),
                "price_momentum": round(price_momentum, 3),
                "prediction_signal": round(prediction_signal, 3),
                "social_signal": round(social_signal, 3),
                "sentiment_signal": round(sentiment_signal, 3),
                "wallet_signal": round(wallet_signal, 3),
            },
            "raw": {
                "net_flow_usd": net_flow,
                "buy_volume": buy_vol,
                "sell_volume": sell_vol,
                "trade_count": trade_count,
                "unique_wallets": unique_wallets,
                "holdings_value": holdings_value,
                "holders_count": holders_count,
                "perp_long_volume": perp_long,
                "perp_short_volume": perp_short,
                "avg_price_change_24h": price_24h,
                "avg_price_change_7d": price_7d,
                "category_market_cap_change_24h": cat_mcap_change,
                "category_volume_24h": cg_volume,
                "dex_volume_24h": dune_volume,
                "social_volume": social_volume,
                "social_sentiment": round(social_sentiment, 2),
                "galaxy_score": round(galaxy, 1),
                "alt_rank": alt_rank,
                "prediction_prob": round(pred_prob, 3),
                "prediction_markets": pm.get("market_count", 0),
            },
            "top_tokens": cg.get("top_tokens", []),
            "top_social_tokens": sc.get("top_social_tokens", []),
            "prediction_markets": {
                "signal": round(pred_prob, 3),
                "market_count": pm.get("market_count", 0),
                "volume_24h": pm.get("volume_24h", 0),
            },
        }

    # Cross-narrative rotation intensity (z-score based)
    compute_rotation_intensity(scores)

    ranked = sorted(scores.items(), key=lambda x: x[1]["composite_score"], reverse=True)
    for i, (name, data) in enumerate(ranked):
        data["rank"] = i + 1

    return {
        "narratives": scores,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "rankings": [{"narrative": name, "score": data["composite_score"], "signal": data["signal"]}
                     for name, data in ranked],
    }
