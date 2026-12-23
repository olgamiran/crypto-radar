"""Manual freshness tracking for saved protocol research sources.

This module evaluates user-recorded check dates only. It does not crawl URLs,
verify claims, or assess protocol safety.
"""
from __future__ import annotations

from datetime import date
from crypto_radar.opportunities import validate_opportunity_card


def build_source_review_queue(
    cards: list[dict],
    today: date | None = None,
    fresh_days: int = 30,
    stale_days: int = 90,
) -> list[dict]:
    """Return one freshness row per card, with oldest/most urgent first."""
    if not isinstance(cards, list) or len(cards) > 50:
        raise ValueError("At most 50 research cards are supported.")
    if isinstance(fresh_days, bool) or not isinstance(fresh_days, int) or fresh_days < 0:
        raise ValueError("fresh_days must be a non-negative integer.")
    if isinstance(stale_days, bool) or not isinstance(stale_days, int) or stale_days <= fresh_days:
        raise ValueError("stale_days must be greater than fresh_days.")
    today = today or date.today()
    rows = []
    priorities = {"Stale": 0, "Review due": 1, "Missing date": 2,
                  "Invalid date": 3, "Invalid card": 4, "Fresh": 5}
    for raw in cards:
        if not isinstance(raw, dict):
            rows.append({
                "Opportunity": "Unknown", "Protocol": "Unknown", "Asset": "",
                "Source": "", "Checked on": "", "Age (days)": None,
                "Review due date": "", "Status": "Invalid card",
                "Action": "Repair or re-enter this research card.",
            })
            continue
        name = raw.get("name", "Unknown")
        protocol = raw.get("protocol", "Unknown")
        asset = raw.get("asset", "")
        source = raw.get("source_url", "")
        checked = raw.get("checked_on", "")
        base = {"Opportunity": name, "Protocol": protocol, "Asset": asset,
                "Source": source, "Checked on": checked}
        # Validate all other card fields without letting an absent date hide as
        # a generic invalid card; the tracker has its own Missing date status.
        candidate = dict(raw)
        if checked in (None, ""):
            candidate["checked_on"] = today.isoformat()
        try:
            validate_opportunity_card(candidate)
        except (TypeError, ValueError):
            rows.append({**base, "Age (days)": None, "Review due date": "",
                         "Status": "Invalid card",
                         "Action": "Repair the card fields or source URL before reviewing."})
            continue
        if checked in (None, ""):
            rows.append({**base, "Age (days)": None, "Review due date": "",
                         "Status": "Missing date",
                         "Action": "Open the source and record the date it was checked."})
            continue
        try:
            checked_date = date.fromisoformat(checked)
            if checked_date.isoformat() != checked:
                raise ValueError
        except (TypeError, ValueError):
            rows.append({**base, "Age (days)": None, "Review due date": "",
                         "Status": "Invalid date",
                         "Action": "Correct the check date using YYYY-MM-DD."})
            continue
        age = (today - checked_date).days
        if age < 0:
            rows.append({**base, "Age (days)": age, "Review due date": "",
                         "Status": "Invalid date",
                         "Action": "Check the date; future verification dates are not accepted."})
            continue
        due_date = checked_date.fromordinal(checked_date.toordinal() + fresh_days)
        if age <= fresh_days:
            status, action = "Fresh", "No scheduled recheck yet; verify again when due."
        elif age <= stale_days:
            status, action = "Review due", "Recheck the source and update the check date."
        else:
            status, action = "Stale", "Prioritize a fresh source review; assumptions may have changed."
        rows.append({**base, "Age (days)": age,
                     "Review due date": due_date.isoformat(),
                     "Status": status, "Action": action})
    rows.sort(key=lambda row: (
        priorities.get(row["Status"], 9),
        -(row["Age (days)"] if isinstance(row["Age (days)"], int) else -1),
        str(row["Protocol"]).lower(),
        str(row["Opportunity"]).lower(),
    ))
    return rows


def summarize_source_status(rows: list[dict]) -> dict:
    """Count tracker statuses without turning them into a safety rating."""
    if not isinstance(rows, list):
        raise ValueError("rows must be a list.")
    statuses = ("Fresh", "Review due", "Stale", "Missing date", "Invalid date", "Invalid card")
    return {"total": len(rows), **{status: sum(row.get("Status") == status for row in rows)
                                  for status in statuses}}
