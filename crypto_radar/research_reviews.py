"""Manual review-note history for protocol research cards.

Notes preserve what the researcher observed at a point in time. They are not
independent verification, automated monitoring, or protocol safety ratings.
"""
from __future__ import annotations

from datetime import date
import hashlib
import json

MAX_REVIEW_NOTES = 500
CHANGE_TYPES = {
    "APR / APY change", "Reward source change", "Withdrawal / lock-up change",
    "Risk disclosure change", "Source unavailable", "Contract / product change",
    "No material change", "Other",
}


def build_review_note(
    card: dict,
    reviewed_on: str,
    change_type: str,
    summary: str,
    previous_state: str = "",
    new_state: str = "",
    follow_up: str = "",
) -> dict:
    """Create a validated review note with a snapshot of its research subject."""
    if not isinstance(card, dict):
        raise ValueError("Select a valid research card.")
    required = {
        "protocol": card.get("protocol"),
        "opportunity": card.get("name"),
        "asset": card.get("asset"),
        "source_url": card.get("source_url"),
    }
    if any(not isinstance(value, str) or not value.strip() for value in required.values()):
        raise ValueError("The selected research card is missing its identity or source URL.")
    if not isinstance(reviewed_on, str):
        raise ValueError("Review date must use YYYY-MM-DD.")
    try:
        day = date.fromisoformat(reviewed_on)
        if day.isoformat() != reviewed_on or day > date.today():
            raise ValueError
    except ValueError:
        raise ValueError("Use a valid non-future review date (YYYY-MM-DD).") from None
    if change_type not in CHANGE_TYPES:
        raise ValueError("Select a supported change type.")
    fields = {
        "summary": (summary, 1000, True),
        "previous_state": (previous_state, 1000, False),
        "new_state": (new_state, 1000, False),
        "follow_up": (follow_up, 1000, False),
    }
    cleaned = {}
    for key, (value, limit, required_field) in fields.items():
        if not isinstance(value, str) or len(value) > limit or (required_field and not value.strip()):
            raise ValueError(f"Invalid review note field: {key}.")
        cleaned[key] = value.strip()
    note = {
        "version": 1,
        "reviewed_on": reviewed_on,
        "protocol": required["protocol"].strip(),
        "opportunity": required["opportunity"].strip(),
        "asset": required["asset"].strip(),
        "source_url": required["source_url"].strip(),
        "change_type": change_type,
        **cleaned,
    }
    identity = json.dumps(note, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    note["note_id"] = hashlib.sha256(identity.encode("utf-8")).hexdigest()
    return note


def validate_review_note(note: object) -> dict:
    if not isinstance(note, dict) or note.get("version") != 1:
        raise ValueError("Unsupported review note format.")
    card = {
        "protocol": note.get("protocol"), "name": note.get("opportunity"),
        "asset": note.get("asset"), "source_url": note.get("source_url"),
    }
    rebuilt = build_review_note(
        card, note.get("reviewed_on"), note.get("change_type"),
        note.get("summary"), note.get("previous_state", ""),
        note.get("new_state", ""), note.get("follow_up", ""),
    )
    supplied_id = note.get("note_id")
    if supplied_id is not None and supplied_id != rebuilt["note_id"]:
        raise ValueError("Review note ID does not match its contents.")
    return rebuilt


def add_review_note(existing: list[dict], note: dict) -> list[dict]:
    if not isinstance(existing, list) or len(existing) > MAX_REVIEW_NOTES:
        raise ValueError(f"At most {MAX_REVIEW_NOTES} review notes are supported.")
    valid = [validate_review_note(item) for item in existing]
    entry = validate_review_note(note)
    if any(item["note_id"] == entry["note_id"] for item in valid):
        return valid
    if len(valid) >= MAX_REVIEW_NOTES:
        raise ValueError(f"At most {MAX_REVIEW_NOTES} review notes are supported.")
    valid.append(entry)
    return sorted(valid, key=lambda item: (item["reviewed_on"], item["protocol"].lower()), reverse=True)


def export_review_notes(notes: list[dict]) -> str:
    if not isinstance(notes, list) or len(notes) > MAX_REVIEW_NOTES:
        raise ValueError(f"At most {MAX_REVIEW_NOTES} review notes are supported.")
    payload = {"version": 1, "notes": [validate_review_note(item) for item in notes]}
    return json.dumps(payload, ensure_ascii=False, indent=2)


def import_review_notes(existing: list[dict], payload: object) -> list[dict]:
    if not isinstance(payload, dict) or payload.get("version") != 1 or not isinstance(payload.get("notes"), list):
        raise ValueError("Unsupported review notes export.")
    if len(payload["notes"]) > MAX_REVIEW_NOTES:
        raise ValueError(f"At most {MAX_REVIEW_NOTES} review notes are supported.")
    merged = list(existing)
    for raw in payload["notes"]:
        merged = add_review_note(merged, raw)
    return merged
