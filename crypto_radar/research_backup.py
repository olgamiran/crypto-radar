"""Versioned backup and restore for Crypto Radar research records."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import hmac
import json
from typing import Any

BACKUP_VERSION = 1
MAX_BACKUP_BYTES = 2_000_000
COLLECTION_LIMITS = {
    "yield_opportunity_cards": 50,
    "apr_observations": 500,
    "defillama_apy_observations": 10_000,
    "defillama_pool_snapshots": 10_000,
    "defillama_pool_events": 10_000,
    "yield_research_review_notes": 10_000,
    "opportunity_experiment_history": 200,
    "income_saved_snapshots": 30,
}
COLLECTION_KEYS = tuple(COLLECTION_LIMITS)


def _collections_checksum(collections: dict) -> str:
    """Return a deterministic SHA-256 digest for the research collections."""
    canonical = json.dumps(
        collections, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def export_research_backup(session_state: Any) -> dict:
    """Build a portable JSON-compatible bundle with a collection integrity checksum."""
    collections = {}
    for key, limit in COLLECTION_LIMITS.items():
        value = session_state.get(key, [])
        if not isinstance(value, list) or len(value) > limit:
            raise ValueError(f"Invalid or oversized research collection: {key}")
        if any(not isinstance(item, dict) for item in value):
            raise ValueError(f"Research collection {key} must contain objects.")
        collections[key] = value
    return {
        "format": "crypto-radar-research-backup",
        "version": BACKUP_VERSION,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "checksum": {"algorithm": "sha256", "value": _collections_checksum(collections)},
        "collections": collections,
    }


def validate_research_backup(payload: Any) -> dict:
    """Validate a complete backup and verify its checksum when one is present."""
    if not isinstance(payload, dict):
        raise ValueError("Backup must be a JSON object.")
    if payload.get("format") != "crypto-radar-research-backup":
        raise ValueError("This is not a Crypto Radar research backup.")
    if payload.get("version") != BACKUP_VERSION:
        raise ValueError("Unsupported research backup version.")
    collections = payload.get("collections")
    if not isinstance(collections, dict) or set(collections) != set(COLLECTION_KEYS):
        raise ValueError("Backup must contain all supported research collections.")
    validated = {}
    for key, limit in COLLECTION_LIMITS.items():
        rows = collections[key]
        if not isinstance(rows, list) or len(rows) > limit:
            raise ValueError(f"Invalid or oversized collection: {key}")
        if any(not isinstance(item, dict) for item in rows):
            raise ValueError(f"Collection {key} must contain objects.")
        validated[key] = rows

    checksum = payload.get("checksum")
    if checksum is not None:
        if not isinstance(checksum, dict) or checksum.get("algorithm") != "sha256":
            raise ValueError("Backup checksum metadata is invalid or unsupported.")
        expected = checksum.get("value")
        if not isinstance(expected, str) or len(expected) != 64:
            raise ValueError("Backup checksum value is invalid.")
        actual = _collections_checksum(validated)
        if not hmac.compare_digest(expected, actual):
            raise ValueError("Backup integrity check failed: research data does not match its SHA-256 checksum.")
    return validated


def restore_research_backup(session_state: Any, payload: Any) -> dict:
    """Replace supported research collections atomically after full validation."""
    collections = validate_research_backup(payload)
    for key, rows in collections.items():
        session_state[key] = rows
    return {key: len(rows) for key, rows in collections.items()}
