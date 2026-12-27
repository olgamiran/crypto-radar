"""Prioritize follow-up research tasks from saved, user-supplied records.

Priority is an explainable workflow score, not a protocol safety or investment rating.
"""
from __future__ import annotations

from datetime import date

MAX_CARDS = 50
MAX_ROWS = 10000


def _identity(card: dict) -> tuple[str, str, str]:
    return (
        str(card.get("name") or "").strip().lower(),
        str(card.get("protocol") or "").strip().lower(),
        str(card.get("asset") or "").strip().lower(),
    )


def _matches(card: dict, row: dict) -> bool:
    name, protocol, asset = _identity(card)
    row_protocol = str(row.get("protocol") or "").strip().lower()
    row_asset = str(row.get("asset") or "").strip().lower()
    row_item = str(row.get("item") or row.get("Opportunity") or row.get("opportunity") or "").strip().lower()
    if row_protocol and protocol != row_protocol:
        return False
    if row_asset and asset and asset != row_asset:
        return False
    return bool((row_item and row_item in {name, protocol}) or (row_protocol and protocol == row_protocol))


def build_research_priority_queue(
    cards: list[dict],
    source_rows: list[dict] | None = None,
    change_rows: list[dict] | None = None,
    scorecard_rows: list[dict] | None = None,
    today: date | None = None,
) -> list[dict]:
    """Build a descending, explainable priority queue for up to 50 research cards."""
    if not isinstance(cards, list) or len(cards) > MAX_CARDS:
        raise ValueError(f"At most {MAX_CARDS} research cards are supported.")
    collections = {
        "source_rows": [] if source_rows is None else source_rows,
        "change_rows": [] if change_rows is None else change_rows,
        "scorecard_rows": [] if scorecard_rows is None else scorecard_rows,
    }
    for label, rows in collections.items():
        if not isinstance(rows, list) or len(rows) > MAX_ROWS:
            raise ValueError(f"{label} must be a list of at most {MAX_ROWS} rows.")
    today = today or date.today()
    result = []
    for card in cards:
        if not isinstance(card, dict):
            continue
        name, protocol, asset = _identity(card)
        source = next((row for row in collections["source_rows"]
                       if isinstance(row, dict) and _identity({
                           "name": row.get("Opportunity"), "protocol": row.get("Protocol"),
                           "asset": row.get("Asset")
                       }) == (name, protocol, asset)), None)
        matched_changes = [row for row in collections["change_rows"]
                           if isinstance(row, dict) and _matches(card, row)]
        scorecard = next((row for row in collections["scorecard_rows"]
                          if isinstance(row, dict)
                          and str(row.get("Opportunity") or "").strip().lower() == name
                          and str(row.get("Protocol") or "").strip().lower() == protocol
                          and str(row.get("Asset") or "").strip().lower() == asset), None)
        reasons = []
        points = 0

        source_status = source.get("Status") if source else ""
        if source_status == "Stale":
            points += 30
            reasons.append("Source is stale")
        elif source_status in {"Review due", "Missing date", "Invalid date", "Invalid card"}:
            points += 20
            reasons.append(f"Source check: {source_status.lower()}")

        if matched_changes:
            points += min(30, 15 + 5 * (len(matched_changes) - 1))
            metrics = sorted({str(row.get("metric") or "Research") for row in matched_changes})
            reasons.append("Detected/manual changes: " + ", ".join(metrics))

        gaps = []
        if scorecard:
            raw_gaps = scorecard.get("Missing research", "")
            gaps = [part.strip() for part in str(raw_gaps).split(";") if part.strip()]
        else:
            for field, label in (
                ("chain", "Network / chain"), ("reward_source", "Reward source"),
                ("withdrawal_terms", "Withdrawal / lock-up terms"),
                ("risk_notes", "Risks and unknowns"), ("source_url", "Primary source URL"),
            ):
                if not card.get(field):
                    gaps.append(label)
        if gaps:
            gap_points = min(25, 5 * len(gaps))
            points += gap_points
            reasons.append(f"Documentation gaps: {len(gaps)}")

        if scorecard and scorecard.get("Status") == "Sparse documentation":
            points += 10
            reasons.append("Sparse documentation coverage")

        points = min(100, points)
        if points >= 60:
            priority = "High"
        elif points >= 30:
            priority = "Medium"
        elif points > 0:
            priority = "Low"
        else:
            priority = "No immediate flag"

        result.append({
            "Opportunity": card.get("name", ""),
            "Protocol": card.get("protocol", ""),
            "Asset": card.get("asset", ""),
            "Priority score": points,
            "Priority": priority,
            "Source status": source_status or "Not tracked",
            "Change records": len(matched_changes),
            "Documentation gaps": len(gaps),
            "Reasons": "; ".join(reasons) if reasons else "No current follow-up flags from saved records.",
            "Suggested action": (
                "Review primary source and verify current terms before relying on this record."
                if points else "Continue routine monitoring and update the source-check date when reviewed."
            ),
        })
    result.sort(key=lambda row: (
        -row["Priority score"], row["Protocol"].lower(), row["Opportunity"].lower()
    ))
    return result
