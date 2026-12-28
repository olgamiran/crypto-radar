"""Unified portfolio view of saved protocol research records.

The portfolio summarizes research coverage and follow-up metadata only; it is not
a protocol safety, quality, or investment ranking.
"""
from __future__ import annotations

MAX_CARDS = 50
MAX_ROWS = 10000


def _text(value: object) -> str:
    return str(value or "").strip()


def _key(row: dict) -> tuple[str, str, str]:
    return (
        _text(row.get("name") or row.get("Opportunity") or row.get("opportunity")).lower(),
        _text(row.get("protocol") or row.get("Protocol")).lower(),
        _text(row.get("asset") or row.get("Asset")).lower(),
    )


def _belongs(card: dict, row: dict) -> bool:
    card_key = _key(card)
    row_key = _key(row)
    # Protocol and asset must match whenever present; name disambiguates cards
    # belonging to the same protocol and asset.
    if row_key[1] and row_key[1] != card_key[1]:
        return False
    if row_key[2] and card_key[2] and row_key[2] != card_key[2]:
        return False
    if row_key[0] and row_key[0] not in {card_key[0], card_key[1]}:
        return False
    return bool(row_key[0] or row_key[1])


def build_research_portfolio(
    cards: list[dict],
    source_rows: list[dict] | None = None,
    scorecard_rows: list[dict] | None = None,
    priority_rows: list[dict] | None = None,
    change_rows: list[dict] | None = None,
    review_notes: list[dict] | None = None,
) -> list[dict]:
    """Return one consolidated research-status row for each saved opportunity."""
    if not isinstance(cards, list) or len(cards) > MAX_CARDS:
        raise ValueError(f"At most {MAX_CARDS} research cards are supported.")
    collections = {
        "source_rows": [] if source_rows is None else source_rows,
        "scorecard_rows": [] if scorecard_rows is None else scorecard_rows,
        "priority_rows": [] if priority_rows is None else priority_rows,
        "change_rows": [] if change_rows is None else change_rows,
        "review_notes": [] if review_notes is None else review_notes,
    }
    for label, rows in collections.items():
        if not isinstance(rows, list) or len(rows) > MAX_ROWS:
            raise ValueError(f"{label} must be a list of at most {MAX_ROWS} rows.")
    portfolio = []
    for card in cards:
        if not isinstance(card, dict):
            continue
        matching = {
            label: [row for row in rows if isinstance(row, dict) and _belongs(card, row)]
            for label, rows in collections.items()
        }
        source = matching["source_rows"][0] if matching["source_rows"] else {}
        score = matching["scorecard_rows"][0] if matching["scorecard_rows"] else {}
        priority = matching["priority_rows"][0] if matching["priority_rows"] else {}
        notes = matching["review_notes"]
        changes = matching["change_rows"]
        latest_review = max(
            (_text(note.get("reviewed_on")) for note in notes if _text(note.get("reviewed_on"))),
            default="",
        )
        portfolio.append({
            "Opportunity": _text(card.get("name")),
            "Protocol": _text(card.get("protocol")),
            "Asset": _text(card.get("asset")),
            "Mechanism": _text(card.get("method_id")),
            "Network": _text(card.get("chain")),
            "Source checked on": _text(card.get("checked_on")),
            "Source status": _text(source.get("Status")) or "Not tracked",
            "Documentation score": score.get("Documentation score"),
            "Documentation status": _text(score.get("Status")) or "Not scored",
            "Priority score": priority.get("Priority score", 0),
            "Priority": _text(priority.get("Priority")) or "Not assessed",
            "Change records": len(changes),
            "Manual review notes": len(notes),
            "Latest manual review": latest_review,
            "Source URL": _text(card.get("source_url")),
        })
    portfolio.sort(key=lambda row: (
        -int(row["Priority score"] or 0),
        row["Protocol"].lower(),
        row["Opportunity"].lower(),
    ))
    return portfolio


def summarize_research_portfolio(rows: list[dict]) -> dict:
    """Summarize queue and documentation statuses for a portfolio table."""
    if not isinstance(rows, list):
        raise ValueError("rows must be a list.")
    priorities = ("High", "Medium", "Low", "No immediate flag", "Not assessed")
    source_statuses = ("Stale", "Review due", "Missing date", "Invalid date", "Fresh", "Not tracked")
    documentation = ("Well documented", "Partially documented", "Sparse documentation", "Not scored")
    return {
        "total": len(rows),
        "priorities": {status: sum(row.get("Priority") == status for row in rows) for status in priorities},
        "sources": {status: sum(row.get("Source status") == status for row in rows) for status in source_statuses},
        "documentation": {status: sum(row.get("Documentation status") == status for row in rows) for status in documentation},
        "change_records": sum(int(row.get("Change records") or 0) for row in rows),
        "manual_review_notes": sum(int(row.get("Manual review notes") or 0) for row in rows),
    }
