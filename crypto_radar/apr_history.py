"""Validated history of manually observed APR values; no live rate fetching."""
from __future__ import annotations

from datetime import date, datetime, timezone
import math
from urllib.parse import urlparse

from crypto_radar.opportunities import validate_opportunity_card

FIELDS = {
    "version", "observed_at", "observed_on", "card_name", "protocol",
    "method", "asset", "apr_pct", "source_url", "notes",
}


def validate_apr_observation(record: object) -> dict:
    if not isinstance(record, dict) or set(record) != FIELDS or record.get("version") != 1:
        raise ValueError("APR observation has an unsupported format or missing/unknown fields.")
    result = {"version": 1}
    timestamp = record["observed_at"]
    if not isinstance(timestamp, str) or len(timestamp) > 40:
        raise ValueError("Invalid APR observation timestamp.")
    try:
        parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            raise ValueError
    except ValueError:
        raise ValueError("APR observation timestamp must include a timezone.") from None
    result["observed_at"] = timestamp
    day = record["observed_on"]
    if not isinstance(day, str):
        raise ValueError("Observation date must use YYYY-MM-DD.")
    try:
        parsed_day = date.fromisoformat(day)
        if parsed_day.isoformat() != day or parsed_day > date.today():
            raise ValueError
    except ValueError:
        raise ValueError("Observation date must be a valid non-future YYYY-MM-DD date.") from None
    result["observed_on"] = day
    for key, limit in (("card_name", 100), ("protocol", 100), ("method", 80),
                       ("asset", 80), ("source_url", 500), ("notes", 500)):
        value = record[key]
        if not isinstance(value, str) or len(value) > limit or (key in ("card_name", "protocol", "method", "asset", "source_url") and not value.strip()):
            raise ValueError(f"Invalid APR observation field: {key}.")
        result[key] = value.strip()
    url = urlparse(result["source_url"])
    if url.scheme not in ("http", "https") or not url.hostname or url.username or url.password:
        raise ValueError("APR source must be a valid HTTP(S) URL without credentials.")
    apr = record["apr_pct"]
    if isinstance(apr, bool) or not isinstance(apr, (int, float)) or not math.isfinite(apr) or not 0 <= apr <= 1000:
        raise ValueError("Observed APR must be between 0 and 1000 percent.")
    result["apr_pct"] = float(apr)
    return result


def build_apr_observation(card: dict, apr_pct: float, observed_on: str,
                          source_url: str, notes: str = "") -> dict:
    entry = validate_opportunity_card(card)
    return validate_apr_observation({
        "version": 1,
        "observed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "observed_on": observed_on,
        "card_name": entry["name"],
        "protocol": entry["protocol"],
        "method": entry["method_id"],
        "asset": entry["asset"],
        "apr_pct": apr_pct,
        "source_url": source_url,
        "notes": notes,
    })


def add_apr_observation(existing: list[dict], record: dict) -> list[dict]:
    if not isinstance(existing, list) or len(existing) > 500:
        raise ValueError("APR history supports at most 500 observations.")
    current = [validate_apr_observation(item) for item in existing]
    incoming = validate_apr_observation(record)
    identity = lambda item: tuple(item[key] for key in sorted(item))
    if identity(incoming) not in {identity(item) for item in current}:
        current.append(incoming)
    if len(current) > 500:
        raise ValueError("APR history is limited to 500 observations.")
    return sorted(current, key=lambda item: (item["observed_on"], item["observed_at"]))


def import_apr_observations(payload: object, existing: list[dict] | None = None) -> list[dict]:
    if not isinstance(payload, dict) or set(payload) != {"version", "observations"} or payload.get("version") != 1 or not isinstance(payload["observations"], list):
        raise ValueError("Unsupported APR history backup. Expected version 1 JSON.")
    incoming = payload["observations"]
    if len(incoming) > 500:
        raise ValueError("A backup can contain at most 500 observations.")
    merged = [validate_apr_observation(item) for item in (existing or [])]
    for item in incoming:
        merged = add_apr_observation(merged, item)
    return merged


def filter_apr_observations(records: list[dict], protocol: str = "All",
                            method: str = "All", asset: str = "All") -> list[dict]:
    validated = [validate_apr_observation(item) for item in records]
    return [
        item for item in validated
        if (protocol == "All" or item["protocol"] == protocol)
        and (method == "All" or item["method"] == method)
        and (asset == "All" or item["asset"] == asset)
    ]


def build_apr_comparison_rows(records: list[dict], card_names: list[str],
                             asset: str, method: str) -> list[dict]:
    """Return comparable, deduplicated APR observations for selected opportunities.

    For duplicate entries on the same opportunity/date, the most recently recorded
    observation is retained. Series with fewer than two distinct dates are omitted.
    """
    if not isinstance(card_names, list) or not card_names:
        return []
    validated = [validate_apr_observation(item) for item in records]
    selected = [item for item in validated
                if item["card_name"] in card_names
                and item["asset"] == asset and item["method"] == method]
    latest_by_day = {}
    for item in selected:
        key = (item["card_name"], item["observed_on"])
        if key not in latest_by_day or item["observed_at"] > latest_by_day[key]["observed_at"]:
            latest_by_day[key] = item
    counts = {}
    for item in latest_by_day.values():
        counts[item["card_name"]] = counts.get(item["card_name"], 0) + 1
    return sorted(
        [item for item in latest_by_day.values() if counts[item["card_name"]] >= 2],
        key=lambda item: (item["observed_on"], item["card_name"]),
    )
