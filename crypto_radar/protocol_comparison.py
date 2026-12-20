"""Side-by-side comparison of manually researched protocol observations.

APR, APY and TVL remain separate metrics. Rows are descriptive research records,
not protocol rankings, safety assessments or investment recommendations.
"""
from __future__ import annotations

from datetime import date, datetime
import math

from crypto_radar.opportunities import validate_opportunity_card
from crypto_radar.research_scorecard import build_protocol_research_scorecard


def _latest_per_day(records: list[dict], value_key: str) -> list[dict]:
    latest = {}
    for row in records:
        try:
            day = date.fromisoformat(str(row["observed_on"])[:10])
            value = row[value_key]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                continue
        except (KeyError, TypeError, ValueError):
            continue
        key = day.isoformat()
        stamp = str(row.get("observed_at", ""))
        if key not in latest or stamp >= str(latest[key].get("observed_at", "")):
            latest[key] = {**row, "observed_on": key}
    return [latest[key] for key in sorted(latest)]


def build_protocol_comparison(
    cards: list[dict],
    apr_observations: list[dict] | None = None,
    apy_observations: list[dict] | None = None,
    pool_snapshots: list[dict] | None = None,
    today: date | None = None,
) -> list[dict]:
    """Build one comparable research row per opportunity card."""
    if not isinstance(cards, list) or len(cards) > 50:
        raise ValueError("Comparison supports up to 50 research cards.")
    apr_observations = [] if apr_observations is None else apr_observations
    apy_observations = [] if apy_observations is None else apy_observations
    pool_snapshots = [] if pool_snapshots is None else pool_snapshots
    if not all(isinstance(value, list) for value in (apr_observations, apy_observations, pool_snapshots)):
        raise ValueError("Observation and snapshot inputs must be lists.")
    today = today or date.today()
    score_by_identity = {
        (row["Opportunity"], row["Protocol"]): row
        for row in build_protocol_research_scorecard(cards, apr_observations, today)
    }
    output = []
    for raw in cards:
        card = validate_opportunity_card(raw)
        def matches(row: dict) -> bool:
            return (
                isinstance(row, dict)
                and row.get("card_name") == card["name"]
                and row.get("protocol") == card["protocol"]
                and row.get("asset") == card["asset"]
                and row.get("method") == card["method_id"]
            )
        apr = _latest_per_day([r for r in apr_observations if matches(r)], "apr_pct")
        apy = _latest_per_day([r for r in apy_observations if matches(r)], "apy_pct")
        latest_apr = apr[-1] if apr else None
        previous_apr = apr[-2] if len(apr) > 1 else None
        latest_apy = apy[-1] if apy else None
        previous_apy = apy[-2] if len(apy) > 1 else None
        snapshots = [
            row for row in pool_snapshots
            if isinstance(row, dict)
            and row.get("protocol") == card["protocol"]
            and row.get("chain") == card["chain"]
            and row.get("symbol") == card["asset"]
        ]
        snapshots.sort(key=lambda row: str(row.get("observed_at", "")))
        latest_snapshot = snapshots[-1] if snapshots else None
        try:
            tvl = float(latest_snapshot["tvl_usd"]) if latest_snapshot and latest_snapshot.get("tvl_usd") is not None else None
            if tvl is not None and (not math.isfinite(tvl) or tvl < 0):
                tvl = None
        except (TypeError, ValueError):
            tvl = None
        score = score_by_identity[(card["name"], card["protocol"])]
        output.append({
            "Opportunity": card["name"],
            "Protocol": card["protocol"],
            "Mechanism": card["method_id"],
            "Asset": card["asset"],
            "Network": card["chain"],
            "Documentation score": score["Documentation score"],
            "Documentation status": score["Status"],
            "Latest APR (%)": latest_apr["apr_pct"] if latest_apr else None,
            "APR date": latest_apr["observed_on"] if latest_apr else "",
            "APR change (pp)": (
                latest_apr["apr_pct"] - previous_apr["apr_pct"]
                if latest_apr and previous_apr else None
            ),
            "APR observations": len(apr),
            "Latest APY (%)": latest_apy["apy_pct"] if latest_apy else None,
            "APY date": latest_apy["observed_on"] if latest_apy else "",
            "APY change (pp)": (
                latest_apy["apy_pct"] - previous_apy["apy_pct"]
                if latest_apy and previous_apy else None
            ),
            "APY observations": len(apy),
            "Latest TVL (USD)": tvl,
            "TVL observed at": str(latest_snapshot.get("observed_at", "")) if latest_snapshot else "",
            "Source checked on": card["checked_on"],
            "Research gaps": score["Missing research"],
        })
    return output
