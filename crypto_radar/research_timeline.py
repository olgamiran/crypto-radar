"""Unified, descriptive timeline of dated protocol research observations."""
from __future__ import annotations

from datetime import date, datetime, timezone
import math

MAX_TIMELINE_ROWS = 3000


def _date_value(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = date.fromisoformat(value[:10])
    except ValueError:
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00")).date()
        except ValueError:
            return None
    return parsed.isoformat()


def build_research_timeline(
    cards: list[dict],
    apr_observations: list[dict] | None = None,
    apy_observations: list[dict] | None = None,
    pool_events: list[dict] | None = None,
) -> list[dict]:
    """Combine source-check dates, APR/APY observations, and recorded pool alerts.

    Metrics remain separate; this is a chronological index, not a yield ranking.
    """
    if not isinstance(cards, list) or len(cards) > 50:
        raise ValueError("Timeline supports up to 50 research cards.")
    apr_observations = [] if apr_observations is None else apr_observations
    apy_observations = [] if apy_observations is None else apy_observations
    pool_events = [] if pool_events is None else pool_events
    if not all(isinstance(value, list) for value in (apr_observations, apy_observations, pool_events)):
        raise ValueError("Timeline inputs must be lists.")
    rows = []
    for card in cards:
        if not isinstance(card, dict):
            continue
        checked = _date_value(card.get("checked_on"))
        if checked:
            rows.append({
                "date": checked, "event": "Source checked", "protocol": str(card.get("protocol", "")),
                "opportunity": str(card.get("name", "")), "asset": str(card.get("asset", "")),
                "metric": "Research metadata", "value": None, "change": None,
                "details": "Source verification date recorded on the research card.",
                "source": str(card.get("source_url", "")), "event_id": f"card:{card.get('name', '')}:{checked}",
            })
    for item in apr_observations:
        if not isinstance(item, dict):
            continue
        day = _date_value(item.get("observed_on"))
        value = item.get("apr_pct")
        if not day or isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            continue
        rows.append({
            "date": day, "event": "APR observation", "protocol": str(item.get("protocol", "")),
            "opportunity": str(item.get("card_name", "")), "asset": str(item.get("asset", "")),
            "metric": "APR (%)", "value": float(value), "change": None,
            "details": str(item.get("notes", "")), "source": str(item.get("source_url", "")),
            "event_id": f"apr:{item.get('card_name', '')}:{day}:{item.get('observed_at', '')}",
        })
    for item in apy_observations:
        if not isinstance(item, dict):
            continue
        day = _date_value(item.get("observed_on"))
        value = item.get("apy_pct")
        if not day or isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            continue
        rows.append({
            "date": day, "event": "APY observation", "protocol": str(item.get("protocol", "")),
            "opportunity": str(item.get("card_name", "")), "asset": str(item.get("asset", "")),
            "metric": "APY (%)", "value": float(value), "change": None,
            "details": "Provider-reported historical APY observation.",
            "source": str(item.get("source_url", "")),
            "event_id": f"apy:{item.get('pool_id', '')}:{day}:{value}",
        })
    for item in pool_events:
        if not isinstance(item, dict):
            continue
        day = _date_value(item.get("observed_at"))
        if not day:
            continue
        event_type = str(item.get("type", "Pool change"))
        if event_type not in {"APY decrease", "TVL decrease"}:
            continue
        rows.append({
            "date": day, "event": event_type, "protocol": str(item.get("pool", "")),
            "opportunity": str(item.get("pool_id", "")), "asset": "",
            "metric": "APY change (pp)" if event_type == "APY decrease" else "TVL change (%)",
            "value": item.get("latest"), "change": item.get("change"),
            "details": str(item.get("message", "")), "source": str(item.get("source", "")),
            "event_id": str(item.get("event_id", "")),
        })
    if len(rows) > MAX_TIMELINE_ROWS:
        raise ValueError(f"Timeline is limited to {MAX_TIMELINE_ROWS} rows.")
    # Keep stable ordering for same-day events and avoid accidental metric conflation.
    return sorted(rows, key=lambda row: (row["date"], row["event"], row["protocol"], row["event_id"]), reverse=True)
