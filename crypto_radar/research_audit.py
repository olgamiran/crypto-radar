"""Read-only integrity diagnostics for saved Crypto Radar research data."""
from __future__ import annotations

from collections import defaultdict
from datetime import date
import json
from typing import Any

from crypto_radar.apr_history import validate_apr_observation
from crypto_radar.opportunities import validate_opportunity_card
from crypto_radar.research_reviews import validate_review_note

AUDIT_COLLECTIONS = (
    "yield_opportunity_cards", "apr_observations", "defillama_apy_observations",
    "defillama_pool_snapshots", "defillama_pool_events",
    "yield_research_review_notes", "opportunity_experiment_history",
    "income_saved_snapshots",
)
DATE_FIELDS = ("checked_on", "observed_on", "reviewed_on", "recorded_at", "timestamp", "date")


def _fingerprint(value: dict) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)


def audit_research_data(session_state: Any) -> dict:
    """Return read-only findings for malformed records, duplicate rows and conflicts."""
    findings: list[dict] = []
    counts: dict[str, dict] = {}

    def add(severity: str, collection: str, record: str, issue: str) -> None:
        findings.append({
            "Severity": severity, "Collection": collection,
            "Record": record, "Issue": issue,
        })

    for key in AUDIT_COLLECTIONS:
        rows = session_state.get(key, [])
        if not isinstance(rows, list):
            add("Error", key, "collection", "Expected a list; collection was not inspected.")
            counts[key] = {"records": 0, "valid": 0, "errors": 1, "duplicates": 0}
            continue
        valid = errors = duplicates = 0
        seen: set[str] = set()
        for index, row in enumerate(rows):
            label = str(index + 1)
            if not isinstance(row, dict):
                errors += 1
                add("Error", key, label, "Record is not a JSON object.")
                continue
            fingerprint = _fingerprint(row)
            if fingerprint in seen:
                duplicates += 1
                add("Warning", key, label, "Exact duplicate record.")
            seen.add(fingerprint)
            try:
                if key == "yield_opportunity_cards":
                    validate_opportunity_card(row)
                elif key == "apr_observations":
                    validate_apr_observation(row)
                elif key == "yield_research_review_notes":
                    validate_review_note(row)
            except (TypeError, ValueError, KeyError) as exc:
                errors += 1
                add("Error", key, label, f"Record validation failed: {exc}")
                continue
            for field in DATE_FIELDS:
                value = row.get(field)
                if value in (None, ""):
                    continue
                try:
                    if field == "recorded_at" or field == "timestamp":
                        from datetime import datetime
                        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
                        if field == "timestamp" and parsed.tzinfo is None:
                            raise ValueError
                    else:
                        parsed_day = date.fromisoformat(str(value))
                        if parsed_day.isoformat() != str(value):
                            raise ValueError
                except (TypeError, ValueError):
                    errors += 1
                    add("Error", key, label, f"Invalid date/time in field '{field}'.")
                    break
            else:
                valid += 1
        counts[key] = {
            "records": len(rows), "valid": valid, "errors": errors, "duplicates": duplicates,
        }

    apr_groups: dict[tuple, dict[str, set[float]]] = defaultdict(lambda: defaultdict(set))
    for row in session_state.get("apr_observations", []) if isinstance(session_state.get("apr_observations", []), list) else []:
        if not isinstance(row, dict):
            continue
        try:
            item = validate_apr_observation(row)
        except (TypeError, ValueError, KeyError):
            continue
        identity = (item["protocol"].casefold(), item["asset"].casefold(), item["method"].casefold())
        apr_groups[identity][item["observed_on"]].add(item["apr_pct"])
    for identity, by_day in apr_groups.items():
        for observed_on, values in by_day.items():
            if len(values) > 1:
                add(
                    "Warning", "apr_observations", f"{identity[0]} / {identity[1]} / {observed_on}",
                    "Conflicting APR values exist for the same protocol, asset, mechanism and date.",
                )

    return {
        "summary": {
            "collections": len(AUDIT_COLLECTIONS),
            "records": sum(item["records"] for item in counts.values()),
            "errors": sum(item["errors"] for item in counts.values()),
            "duplicates": sum(item["duplicates"] for item in counts.values()),
            "warnings": sum(1 for item in findings if item["Severity"] == "Warning"),
        },
        "collections": counts,
        "findings": findings,
    }
