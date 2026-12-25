"""Detect notable changes in saved protocol research observations.

APR and APY are analyzed independently. Provider snapshots and manual review notes
remain distinguishable; this module does not verify causes or assess protocol safety.
"""
from __future__ import annotations

from datetime import date, datetime
import math

MAX_INPUT_ROWS = 10000
MANUAL_CHANGE_TYPES = {
    "APR / APY change", "Reward source change", "Withdrawal / lock-up change",
    "Risk disclosure change", "Source unavailable", "Contract / product change",
}


def _valid_number(value: object, minimum: float = 0.0) -> bool:
    return (
        isinstance(value, (int, float)) and not isinstance(value, bool)
        and math.isfinite(value) and value >= minimum
    )


def _day(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value[:10]).isoformat()
    except ValueError:
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).date().isoformat()
        except ValueError:
            return None


def _latest_per_day(rows: list[dict], date_key: str, tie_key: str | None = None) -> list[dict]:
    latest = {}
    for row in rows:
        day = _day(row.get(date_key))
        if not day:
            continue
        key = day
        previous = latest.get(key)
        if previous is None or (tie_key and str(row.get(tie_key, "")) >= str(previous.get(tie_key, ""))):
            latest[key] = row
        elif not tie_key:
            latest[key] = row
    return [latest[key] for key in sorted(latest)]


def _validate_inputs(**collections: list) -> None:
    for name, rows in collections.items():
        if not isinstance(rows, list):
            raise ValueError(f"{name} must be a list.")
        if len(rows) > MAX_INPUT_ROWS:
            raise ValueError(f"{name} is limited to {MAX_INPUT_ROWS} records.")


def detect_research_changes(
    apr_observations: list[dict] | None = None,
    apy_observations: list[dict] | None = None,
    pool_snapshots: list[dict] | None = None,
    review_notes: list[dict] | None = None,
    min_rate_change_pp: float = 1.0,
    min_rate_relative_change_pct: float = 20.0,
    min_tvl_drop_pct: float = 20.0,
) -> list[dict]:
    """Return one row per threshold-crossing observation or manual review note.

    Rate changes compare the two latest distinct dates for the same research
    identity. Same-day duplicates keep the last supplied/recorded observation.
    TVL is compared only within the same pool. Review notes are explicitly manual.
    """
    for label, value, allow_zero in (
        ("Rate percentage-point threshold", min_rate_change_pp, True),
        ("Rate relative-change threshold", min_rate_relative_change_pct, True),
        ("TVL drop threshold", min_tvl_drop_pct, True),
    ):
        if not _valid_number(value) or (not allow_zero and value <= 0):
            raise ValueError(f"{label} must be a non-negative finite number.")

    apr_observations = [] if apr_observations is None else apr_observations
    apy_observations = [] if apy_observations is None else apy_observations
    pool_snapshots = [] if pool_snapshots is None else pool_snapshots
    review_notes = [] if review_notes is None else review_notes
    _validate_inputs(
        APR=apr_observations, APY=apy_observations,
        pool_snapshots=pool_snapshots, review_notes=review_notes,
    )
    changes = []

    for metric, rows, value_key, date_key, tie_key, identity_keys in (
        ("APR", apr_observations, "apr_pct", "observed_on", "observed_at",
         ("card_name", "protocol", "asset", "method")),
        ("APY", apy_observations, "apy_pct", "observed_on", None,
         ("pool_id",)),
    ):
        grouped = {}
        for row in rows:
            if not isinstance(row, dict) or not _day(row.get(date_key)):
                continue
            value = row.get(value_key)
            if not _valid_number(value):
                continue
            identity = tuple(str(row.get(key) or "") for key in identity_keys)
            if not any(identity):
                continue
            grouped.setdefault(identity, []).append(row)
        for identity, history in grouped.items():
            ordered = _latest_per_day(history, date_key, tie_key)
            if len(ordered) < 2:
                continue
            previous, latest = ordered[-2], ordered[-1]
            old_value, new_value = float(previous[value_key]), float(latest[value_key])
            delta = new_value - old_value
            relative = (delta / old_value * 100.0) if old_value > 0 else (None if delta else 0.0)
            pp_flag = abs(delta) >= min_rate_change_pp
            relative_flag = relative is not None and abs(relative) >= min_rate_relative_change_pct
            if not (pp_flag or relative_flag):
                continue
            if metric == "APR":
                card_name, protocol, asset, method = identity
                pool_id = ""
                name = card_name or protocol or "APR research item"
            else:
                pool_id = identity[0]
                protocol = str(latest.get("protocol") or "")
                asset = str(latest.get("asset") or latest.get("symbol") or "")
                method = str(latest.get("method") or "")
                name = str(latest.get("card_name") or latest.get("protocol") or pool_id)
            changes.append({
                "date": _day(latest.get(date_key)),
                "metric": metric,
                "change_type": "Rate increase" if delta > 0 else "Rate decrease" if delta < 0 else "No change",
                "protocol": protocol, "item": name, "asset": asset, "method": method,
                "previous_value": old_value, "latest_value": new_value,
                "change": delta, "unit": "percentage points",
                "relative_change_pct": relative,
                "previous_date": _day(previous.get(date_key)),
                "source": str(latest.get("source_url") or ""),
                "origin": "Manual APR observation" if metric == "APR" else "Provider-reported APY history",
                "pool_id": pool_id,
                "details": "Compared with the previous distinct observation date.",
            })

    pools = {}
    for row in pool_snapshots:
        if not isinstance(row, dict) or not isinstance(row.get("pool_id"), str):
            continue
        stamp = row.get("observed_at")
        try:
            parsed = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                continue
        except ValueError:
            continue
        pools.setdefault(row["pool_id"], []).append((parsed, row))
    for pool_id, entries in pools.items():
        entries.sort(key=lambda pair: pair[0])
        if len(entries) < 2:
            continue
        previous, latest = entries[-2][1], entries[-1][1]
        old_tvl, new_tvl = previous.get("tvl_usd"), latest.get("tvl_usd")
        if not (_valid_number(old_tvl, 0.0000001) and _valid_number(new_tvl)):
            continue
        drop_pct = (float(old_tvl) - float(new_tvl)) / float(old_tvl) * 100.0
        if drop_pct >= min_tvl_drop_pct:
            changes.append({
                "date": _day(str(latest.get("observed_at", ""))),
                "metric": "TVL", "change_type": "TVL decrease",
                "protocol": str(latest.get("protocol") or ""),
                "item": str(latest.get("name") or latest.get("symbol") or pool_id),
                "asset": str(latest.get("symbol") or ""), "method": "",
                "previous_value": float(old_tvl), "latest_value": float(new_tvl),
                "change": float(new_tvl) - float(old_tvl), "unit": "USD",
                "relative_change_pct": -drop_pct,
                "previous_date": _day(str(previous.get("observed_at", ""))),
                "source": str(latest.get("source_url") or ""),
                "origin": "Saved provider pool snapshots", "pool_id": pool_id,
                "details": f"TVL decreased by {drop_pct:.1f}% between saved snapshots.",
            })

    for note in review_notes:
        if not isinstance(note, dict):
            continue
        change_type = note.get("change_type")
        day = _day(note.get("reviewed_on"))
        if change_type not in MANUAL_CHANGE_TYPES or not day:
            continue
        changes.append({
            "date": day, "metric": "Research note", "change_type": str(change_type),
            "protocol": str(note.get("protocol") or ""),
            "item": str(note.get("opportunity") or note.get("protocol") or ""),
            "asset": str(note.get("asset") or ""), "method": "",
            "previous_value": None, "latest_value": None, "change": None,
            "unit": "", "relative_change_pct": None, "previous_date": "",
            "source": str(note.get("source_url") or ""),
            "origin": "Manual review note", "pool_id": "",
            "details": str(note.get("summary") or "")[:1000],
        })

    return sorted(changes, key=lambda row: (row["date"], row["metric"], row["protocol"].lower()), reverse=True)
