"""Snapshot comparison for portable Crypto Radar research backups.

Records are compared as canonical JSON values. A changed record is represented
as one removal plus one addition; no guessed record identity is used.
"""
from __future__ import annotations

import json
from collections import Counter
from typing import Any

from crypto_radar.research_backup import validate_research_backup


def _fingerprint(record: dict) -> str:
    return json.dumps(record, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)


def compare_research_backups(before_payload: Any, after_payload: Any) -> dict:
    """Compare two complete backups and return per-collection multiset differences."""
    before = validate_research_backup(before_payload)
    after = validate_research_backup(after_payload)
    collections = {}
    differences = []
    totals = {"added": 0, "removed": 0, "unchanged": 0}

    for key in before:
        old_counts = Counter(_fingerprint(row) for row in before[key])
        new_counts = Counter(_fingerprint(row) for row in after[key])
        old_rows = {_fingerprint(row): row for row in before[key]}
        new_rows = {_fingerprint(row): row for row in after[key]}
        added = sum((new_counts - old_counts).values())
        removed = sum((old_counts - new_counts).values())
        unchanged = sum((old_counts & new_counts).values())
        collections[key] = {"before": len(before[key]), "after": len(after[key]),
                            "added": added, "removed": removed, "unchanged": unchanged}
        totals["added"] += added
        totals["removed"] += removed
        totals["unchanged"] += unchanged

        for fingerprint, count in sorted((new_counts - old_counts).items()):
            for _ in range(count):
                differences.append({"collection": key, "change": "Added",
                                    "record": json.dumps(new_rows[fingerprint], ensure_ascii=False, sort_keys=True)})
        for fingerprint, count in sorted((old_counts - new_counts).items()):
            for _ in range(count):
                differences.append({"collection": key, "change": "Removed",
                                    "record": json.dumps(old_rows[fingerprint], ensure_ascii=False, sort_keys=True)})

    return {"summary": totals, "collections": collections, "differences": differences}
