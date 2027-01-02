"""Transparent completeness and freshness diagnostics for saved research data."""
from __future__ import annotations

from datetime import date
from typing import Any

from crypto_radar.opportunities import validate_opportunity_card
from crypto_radar.research_audit import audit_research_data
from crypto_radar.source_tracker import build_source_review_queue, summarize_source_status

DOCUMENTATION_FIELDS = (
    ("chain", "Network / chain"),
    ("reward_source", "Source of rewards"),
    ("withdrawal_terms", "Withdrawal / lock-up terms"),
    ("risk_notes", "Risks and unresolved questions"),
)


def build_research_quality_report(
    session_state: Any,
    today: date | None = None,
    fresh_days: int = 30,
    stale_days: int = 90,
) -> dict:
    """Build read-only field completeness, audit and manual source-freshness metrics."""
    audit = audit_research_data(session_state)
    raw_cards = session_state.get("yield_opportunity_cards", [])
    cards = raw_cards if isinstance(raw_cards, list) else []
    card_rows: list[dict] = []
    missing_counts = {label: 0 for _, label in DOCUMENTATION_FIELDS}

    for index, raw in enumerate(cards, start=1):
        if not isinstance(raw, dict):
            card_rows.append({
                "Opportunity": f"Record {index}", "Protocol": "",
                "Documented fields": 0, "Total fields": len(DOCUMENTATION_FIELDS),
                "Completeness (%)": 0.0, "Missing documentation": "Invalid record",
                "Observed APR recorded": False,
            })
            continue
        try:
            card = validate_opportunity_card(raw)
        except (TypeError, ValueError, KeyError):
            card_rows.append({
                "Opportunity": str(raw.get("name") or f"Record {index}"),
                "Protocol": str(raw.get("protocol") or ""),
                "Documented fields": 0, "Total fields": len(DOCUMENTATION_FIELDS),
                "Completeness (%)": 0.0, "Missing documentation": "Invalid record",
                "Observed APR recorded": raw.get("observed_apr_pct") is not None,
            })
            continue
        missing = [
            label for key, label in DOCUMENTATION_FIELDS
            if not str(card.get(key) or "").strip()
        ]
        for label in missing:
            missing_counts[label] += 1
        complete = len(DOCUMENTATION_FIELDS) - len(missing)
        card_rows.append({
            "Opportunity": card["name"], "Protocol": card["protocol"],
            "Documented fields": complete, "Total fields": len(DOCUMENTATION_FIELDS),
            "Completeness (%)": round(100 * complete / len(DOCUMENTATION_FIELDS), 1),
            "Missing documentation": ", ".join(missing) if missing else "",
            "Observed APR recorded": card["observed_apr_pct"] is not None,
        })

    source_rows = build_source_review_queue(
        cards, today=today, fresh_days=fresh_days, stale_days=stale_days
    )
    source_summary = summarize_source_status(source_rows)
    valid_card_rows = [
        row for row in card_rows if row["Missing documentation"] != "Invalid record"
    ]
    total_slots = len(valid_card_rows) * len(DOCUMENTATION_FIELDS)
    completed_slots = sum(row["Documented fields"] for row in valid_card_rows)
    summary = {
        **audit["summary"],
        "opportunity_cards": len(cards),
        "documented_fields": completed_slots,
        "documentation_slots": total_slots,
        "documentation_completeness_pct": (
            round(100 * completed_slots / total_slots, 1) if total_slots else None
        ),
        "source_freshness": source_summary,
        "missing_documentation_by_field": missing_counts,
    }
    return {
        "summary": summary,
        "collections": audit["collections"],
        "audit_findings": audit["findings"],
        "cards": card_rows,
        "sources": source_rows,
    }
