"""Session-friendly monitoring of DeFiLlama pool snapshots.

Snapshots are observations captured when the user explicitly saves a catalogue
result. They are not a continuously running alert service.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import math
import re

POOL_ID_RE = re.compile(r"^[0-9a-fA-F-]{36}$")
MAX_POOLS = 100
MAX_SNAPSHOTS = 2000


def build_pool_snapshot(pool: dict, observed_at: str | None = None) -> dict:
    """Validate and normalize one provider-reported catalogue observation."""
    if not isinstance(pool, dict):
        raise ValueError("Pool snapshot must be an object.")
    pool_id = pool.get("pool_id")
    if not isinstance(pool_id, str) or not POOL_ID_RE.fullmatch(pool_id):
        raise ValueError("Pool snapshot has an invalid pool ID.")
    stamp = observed_at or datetime.now(timezone.utc).isoformat()
    try:
        parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        raise ValueError("Snapshot timestamp must be ISO 8601.") from None
    if parsed.tzinfo is None:
        raise ValueError("Snapshot timestamp must include a timezone.")
    values = {}
    for key in ("apy_current_pct", "tvl_usd"):
        value = pool.get(key)
        if value is not None and (
            isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or value < 0
        ):
            raise ValueError(f"{key} must be a non-negative number or null.")
        values[key] = float(value) if value is not None else None
    apy_7d = pool.get("apy_7d_pct")
    if apy_7d is not None and (
        isinstance(apy_7d, bool) or not isinstance(apy_7d, (int, float))
        or not math.isfinite(apy_7d) or apy_7d < 0
    ):
        apy_7d = None
    apy_30d = pool.get("apy_30d_pct")
    if apy_30d is not None and (
        isinstance(apy_30d, bool) or not isinstance(apy_30d, (int, float))
        or not math.isfinite(apy_30d) or apy_30d < 0
    ):
        apy_30d = None
    return {
        "pool_id": pool_id,
        "observed_at": parsed.astimezone(timezone.utc).isoformat(),
        "name": str(pool.get("name") or pool.get("symbol") or "Unnamed pool")[:200],
        "protocol": str(pool.get("protocol") or "Unknown")[:100],
        "chain": str(pool.get("chain") or "Unknown")[:100],
        "symbol": str(pool.get("symbol") or "")[:100],
        "apy_current_pct": values["apy_current_pct"],
        "apy_7d_pct": float(apy_7d) if apy_7d is not None else None,
        "apy_30d_pct": float(apy_30d) if apy_30d is not None else None,
        "tvl_usd": values["tvl_usd"],
        "source_url": str(pool.get("source_url") or "")[:1000],
    }


def add_pool_snapshot(history: list, pool: dict, observed_at: str | None = None) -> list:
    """Append a snapshot, replacing an exact pool/timestamp duplicate."""
    if not isinstance(history, list):
        raise ValueError("Snapshot history must be a list.")
    snapshot = build_pool_snapshot(pool, observed_at)
    result = [row for row in history if not (
        isinstance(row, dict) and row.get("pool_id") == snapshot["pool_id"]
        and row.get("observed_at") == snapshot["observed_at"]
    )]
    result.append(snapshot)
    if len(result) > MAX_SNAPSHOTS:
        raise ValueError(f"Snapshot history is limited to {MAX_SNAPSHOTS} records.")
    return result


def detect_pool_alerts(history: list, apy_drop_pp: float = 1.0,
                       tvl_drop_pct: float = 20.0) -> list:
    """Compare the two latest observations per pool; missing metrics are skipped."""
    for name, value in (("APY drop threshold", apy_drop_pp), ("TVL drop threshold", tvl_drop_pct)):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name} must be a positive number.")
    grouped = {}
    for row in history:
        if isinstance(row, dict) and isinstance(row.get("pool_id"), str):
            grouped.setdefault(row["pool_id"], []).append(row)
    alerts = []
    for pool_id, rows in grouped.items():
        rows.sort(key=lambda item: item.get("observed_at", ""))
        if len(rows) < 2:
            continue
        previous, latest = rows[-2], rows[-1]
        label = f"{latest.get('protocol', 'Unknown')} · {latest.get('chain', 'Unknown')} · {latest.get('symbol', '')}"
        old_apy, new_apy = previous.get("apy_current_pct"), latest.get("apy_current_pct")
        if isinstance(old_apy, (int, float)) and not isinstance(old_apy, bool) and old_apy > 0 and isinstance(new_apy, (int, float)) and not isinstance(new_apy, bool):
            drop_pp = old_apy - new_apy
            if drop_pp >= apy_drop_pp:
                alerts.append({
                    "pool_id": pool_id, "pool": label, "type": "APY decrease",
                    "previous": old_apy, "latest": new_apy, "change": -drop_pp,
                    "message": f"APY fell by {drop_pp:.2f} percentage points.",
                    "observed_at": latest.get("observed_at"),
                })
        old_tvl, new_tvl = previous.get("tvl_usd"), latest.get("tvl_usd")
        if isinstance(old_tvl, (int, float)) and not isinstance(old_tvl, bool) and old_tvl > 0 and isinstance(new_tvl, (int, float)) and not isinstance(new_tvl, bool):
            drop_pct = (old_tvl - new_tvl) / old_tvl * 100
            if drop_pct >= tvl_drop_pct:
                alerts.append({
                    "pool_id": pool_id, "pool": label, "type": "TVL decrease",
                    "previous": old_tvl, "latest": new_tvl, "change": -drop_pct,
                    "message": f"TVL fell by {drop_pct:.1f}%.",
                    "observed_at": latest.get("observed_at"),
                })
    return alerts


def export_pool_monitor(history: list) -> bytes:
    """Return a versioned portable JSON backup."""
    validated = []
    for row in history:
        validated.append(build_pool_snapshot(row, row.get("observed_at")))
    if len(validated) > MAX_SNAPSHOTS:
        raise ValueError(f"Snapshot history is limited to {MAX_SNAPSHOTS} records.")
    return json.dumps({"version": 1, "snapshots": validated}, ensure_ascii=False, indent=2).encode("utf-8")


def import_pool_monitor(payload: object, existing: list | None = None) -> list:
    """Validate and merge a versioned monitor backup, skipping exact duplicates."""
    if not isinstance(payload, dict) or payload.get("version") != 1 or not isinstance(payload.get("snapshots"), list):
        raise ValueError("Unsupported pool-monitor backup format.")
    if len(payload["snapshots"]) > MAX_SNAPSHOTS:
        raise ValueError(f"Backup exceeds {MAX_SNAPSHOTS} snapshots.")
    merged = list(existing or [])
    identities = {(r.get("pool_id"), r.get("observed_at")) for r in merged if isinstance(r, dict)}
    for row in payload["snapshots"]:
        snapshot = build_pool_snapshot(row, row.get("observed_at") if isinstance(row, dict) else None)
        identity = (snapshot["pool_id"], snapshot["observed_at"])
        if identity not in identities:
            merged.append(snapshot)
            identities.add(identity)
    if len(merged) > MAX_SNAPSHOTS:
        raise ValueError(f"Snapshot history is limited to {MAX_SNAPSHOTS} records.")
    return merged
