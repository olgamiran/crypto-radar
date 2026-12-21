"""Portable session-scoped event log for manually captured pool-monitor alerts."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json

MAX_EVENTS = 1000


def _normalize_alert(alert: dict) -> dict:
    if not isinstance(alert, dict):
        raise ValueError("Alert must be an object.")
    pool_id = alert.get("pool_id")
    event_type = alert.get("type")
    observed_at = alert.get("observed_at")
    if not isinstance(pool_id, str) or not pool_id.strip():
        raise ValueError("Alert pool ID is required.")
    if event_type not in {"APY decrease", "TVL decrease"}:
        raise ValueError("Unsupported pool alert type.")
    if not isinstance(observed_at, str):
        raise ValueError("Alert timestamp is required.")
    try:
        parsed = datetime.fromisoformat(observed_at.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("Alert timestamp must be ISO 8601.") from None
    if parsed.tzinfo is None:
        raise ValueError("Alert timestamp must include a timezone.")
    identity = "|".join((pool_id, event_type, parsed.astimezone(timezone.utc).isoformat()))
    event_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:24]
    return {
        "event_id": event_id,
        "pool_id": pool_id,
        "pool": str(alert.get("pool") or "Unknown pool")[:250],
        "type": event_type,
        "previous": alert.get("previous"),
        "latest": alert.get("latest"),
        "change": alert.get("change"),
        "message": str(alert.get("message") or "")[:500],
        "observed_at": parsed.astimezone(timezone.utc).isoformat(),
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "source": "Saved DeFiLlama pool snapshots",
    }


def add_pool_events(existing: list, alerts: list) -> list:
    if not isinstance(existing, list) or not isinstance(alerts, list):
        raise ValueError("Event history and alerts must be lists.")
    events = list(existing)
    known = {row.get("event_id") for row in events if isinstance(row, dict)}
    for alert in alerts:
        event = _normalize_alert(alert)
        if event["event_id"] not in known:
            events.append(event)
            known.add(event["event_id"])
    if len(events) > MAX_EVENTS:
        raise ValueError(f"Event history is limited to {MAX_EVENTS} records.")
    return events


def export_pool_events(events: list) -> bytes:
    if not isinstance(events, list) or len(events) > MAX_EVENTS:
        raise ValueError(f"Event history is limited to {MAX_EVENTS} records.")
    clean = []
    for event in events:
        normalized = _normalize_alert(event)
        normalized["event_id"] = event.get("event_id", normalized["event_id"])
        normalized["recorded_at"] = str(event.get("recorded_at") or normalized["recorded_at"])
        clean.append(normalized)
    return json.dumps({"version": 1, "events": clean}, ensure_ascii=False, indent=2).encode("utf-8")


def import_pool_events(payload: object, existing: list | None = None) -> list:
    if not isinstance(payload, dict) or payload.get("version") != 1 or not isinstance(payload.get("events"), list):
        raise ValueError("Unsupported pool-event backup format.")
    if len(payload["events"]) > MAX_EVENTS:
        raise ValueError(f"Backup exceeds {MAX_EVENTS} events.")
    merged = list(existing or [])
    known = {row.get("event_id") for row in merged if isinstance(row, dict)}
    for raw in payload["events"]:
        event = _normalize_alert(raw)
        event["event_id"] = raw.get("event_id", event["event_id"])
        event["recorded_at"] = str(raw.get("recorded_at") or event["recorded_at"])
        if event["event_id"] not in known:
            merged.append(event)
            known.add(event["event_id"])
    if len(merged) > MAX_EVENTS:
        raise ValueError(f"Event history is limited to {MAX_EVENTS} records.")
    return merged
