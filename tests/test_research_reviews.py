from datetime import date
import json

import pytest

from crypto_radar.research_reviews import (
    add_review_note, build_review_note, export_review_notes,
    import_review_notes, validate_review_note,
)


def card():
    return {
        "protocol": "Example Protocol", "name": "USDC lending",
        "asset": "USDC", "source_url": "https://example.com/docs",
    }


def note(summary="Withdrawal queue changed", reviewed_on="2026-12-20"):
    return build_review_note(
        card(), reviewed_on, "Withdrawal / lock-up change", summary,
        previous_state="Instant withdrawal", new_state="24-hour queue",
        follow_up="Check queue status again",
    )


def test_build_note_captures_subject_and_change_details():
    entry = note()
    assert entry["protocol"] == "Example Protocol"
    assert entry["previous_state"] == "Instant withdrawal"
    assert len(entry["note_id"]) == 64


def test_add_deduplicates_and_sorts_newest_first():
    first = note("Old note", "2026-12-18")
    second = note("New note", "2026-12-21")
    rows = add_review_note([first], second)
    assert [row["summary"] for row in rows] == ["New note", "Old note"]
    assert add_review_note(rows, second) == rows


def test_export_import_round_trip_and_merge():
    rows = [note()]
    payload = json.loads(export_review_notes(rows))
    merged = import_review_notes([], payload)
    assert merged == rows
    assert import_review_notes(merged, payload) == merged


def test_reject_invalid_date_type_and_missing_summary():
    with pytest.raises(ValueError):
        build_review_note(card(), "not-a-date", "Other", "Summary")
    with pytest.raises(ValueError):
        build_review_note(card(), date.today().isoformat(), "Other", "")
    with pytest.raises(ValueError):
        build_review_note(card(), date.today().isoformat(), "Unknown", "Summary")


def test_reject_tampered_id_and_bad_import():
    entry = note()
    entry["summary"] = "Tampered"
    with pytest.raises(ValueError):
        validate_review_note(entry)
    with pytest.raises(ValueError):
        import_review_notes([], {"version": 2, "notes": []})


def test_limit_is_enforced():
    rows = [note(f"note {i}") for i in range(500)]
    with pytest.raises(ValueError):
        add_review_note(rows, note("overflow"))
