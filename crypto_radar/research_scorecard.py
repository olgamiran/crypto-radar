"""Documentation-completeness scorecards for manually researched yield opportunities.

Scores measure how much research context is recorded, never protocol safety,
solvency, legitimacy, or investment merit.
"""
from __future__ import annotations

from datetime import date

from crypto_radar.opportunities import validate_opportunity_card

_WEIGHTS = {
    "identity": 10,
    "method_asset": 10,
    "chain": 10,
    "source": 15,
    "freshness": 10,
    "reward_source": 10,
    "withdrawal_terms": 15,
    "risk_notes": 15,
    "rate_evidence": 5,
}


def _observation_matches(card: dict, observation: dict) -> bool:
    return (
        isinstance(observation, dict)
        and observation.get("card_name") == card["name"]
        and observation.get("protocol") == card["protocol"]
        and observation.get("asset") == card["asset"]
        and observation.get("method") == card["method_id"]
    )


def build_protocol_research_scorecard(
    cards: list[dict],
    apr_observations: list[dict] | None = None,
    today: date | None = None,
) -> list[dict]:
    """Score documented research coverage (0–100), not the underlying protocol."""
    if not isinstance(cards, list) or len(cards) > 50:
        raise ValueError("Scorecard supports up to 50 research cards.")
    if apr_observations is None:
        apr_observations = []
    if not isinstance(apr_observations, list):
        raise ValueError("APR observations must be a list.")
    today = today or date.today()
    rows = []
    for raw in cards:
        card = validate_opportunity_card(raw)
        checked = date.fromisoformat(card["checked_on"])
        age_days = (today - checked).days
        matched = [item for item in apr_observations if _observation_matches(card, item)]
        valid_dates = []
        for item in matched:
            try:
                valid_dates.append(date.fromisoformat(item["observed_on"]))
            except (KeyError, TypeError, ValueError):
                continue
        latest_observation = max(valid_dates).isoformat() if valid_dates else ""
        points = {
            "identity": _WEIGHTS["identity"] if card["name"] and card["protocol"] else 0,
            "method_asset": _WEIGHTS["method_asset"] if card["method_id"] and card["asset"] else 0,
            "chain": _WEIGHTS["chain"] if card["chain"] else 0,
            "source": _WEIGHTS["source"] if card["source_url"] else 0,
            "freshness": (
                10 if age_days <= 30 else 6 if age_days <= 90
                else 3 if age_days <= 180 else 0
            ),
            "reward_source": _WEIGHTS["reward_source"] if card["reward_source"] else 0,
            "withdrawal_terms": _WEIGHTS["withdrawal_terms"] if card["withdrawal_terms"] else 0,
            "risk_notes": _WEIGHTS["risk_notes"] if card["risk_notes"] else 0,
            "rate_evidence": _WEIGHTS["rate_evidence"] if (
                card["observed_apr_pct"] is not None or valid_dates
            ) else 0,
        }
        missing = []
        for key, label in (
            ("chain", "Network / chain"),
            ("reward_source", "Reward source"),
            ("withdrawal_terms", "Withdrawal / lock-up terms"),
            ("risk_notes", "Risks and unknowns"),
        ):
            if not card[key]:
                missing.append(label)
        if age_days > 90:
            missing.append("Refresh the source and verification date")
        if not card["source_url"]:
            missing.append("Primary source URL")
        if card["observed_apr_pct"] is None and not valid_dates:
            missing.append("Observed rate or dated APR history (optional evidence)")
        if not valid_dates:
            missing.append("Dated APR history (optional; no history recorded)")
        score = sum(points.values())
        rows.append({
            "Opportunity": card["name"],
            "Protocol": card["protocol"],
            "Asset": card["asset"],
            "Mechanism": card["method_id"],
            "Documentation score": score,
            "Status": "Well documented" if score >= 80 else "Partially documented" if score >= 50 else "Sparse documentation",
            "Source age (days)": age_days,
            "APR observations": len(valid_dates),
            "Latest APR observation": latest_observation,
            "Missing research": "; ".join(missing),
            "Score breakdown": points,
        })
    return rows
