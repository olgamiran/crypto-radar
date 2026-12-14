"""Optional DeFiLlama Pro API client for historical APY observations."""
from __future__ import annotations
from datetime import date, datetime, timezone
import json
import math
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

POOL_ID_RE = re.compile(r"^[0-9a-fA-F-]{36}$")
BASE_URL = "https://pro-api.llama.fi"

def _as_date(value: object) -> str:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        parsed = datetime.fromtimestamp(value, tz=timezone.utc).date()
    elif isinstance(value, str):
        try:
            parsed = date.fromisoformat(value[:10])
        except ValueError:
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00")).date()
            except ValueError:
                raise ValueError("DeFiLlama returned an invalid observation date.") from None
    else:
        raise ValueError("DeFiLlama returned an invalid observation date.")
    if parsed > date.today():
        raise ValueError("DeFiLlama returned a future observation date.")
    return parsed.isoformat()

def fetch_apy_history(pool_id: str, api_key: str, history_range: str = "90d",
                      timeout: int = 15, opener=urlopen) -> list[dict]:
    """Fetch daily APY history for one DeFiLlama earn-pool UUID."""
    if not isinstance(pool_id, str) or not POOL_ID_RE.fullmatch(pool_id.strip()):
        raise ValueError("Enter a valid DeFiLlama pool ID (UUID).")
    if not isinstance(api_key, str) or not api_key.strip():
        raise ValueError("A DeFiLlama API key is required.")
    if history_range not in {"30d", "90d", "max"}:
        raise ValueError("History range must be 30d, 90d, or max.")
    pool_id = pool_id.strip()
    endpoint = f"{BASE_URL}/yields/v2/earn/{pool_id}/history?{urlencode({'range': history_range})}"
    request = Request(endpoint, headers={"x-api-key": api_key.strip(), "Accept": "application/json", "User-Agent": "Crypto-Radar/1.0"})
    try:
        with opener(request, timeout=timeout) as response:
            if getattr(response, "status", 200) != 200:
                raise ValueError(f"DeFiLlama returned HTTP {response.status}.")
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        if error.code in (401, 403):
            raise ValueError("DeFiLlama rejected the API key or plan access (HTTP 401/403).") from None
        if error.code == 404:
            raise ValueError("Pool not found in DeFiLlama APY history (HTTP 404).") from None
        raise ValueError(f"DeFiLlama API request failed (HTTP {error.code}).") from None
    except (URLError, TimeoutError, OSError):
        raise ValueError("Could not reach DeFiLlama. Check the connection and try again.") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ValueError("DeFiLlama returned invalid JSON.") from None
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise ValueError("Unexpected DeFiLlama response: expected a data list.")
    rows = []
    for item in payload["data"]:
        if not isinstance(item, dict):
            continue
        apy_data = item.get("apy")
        apy = apy_data.get("avg_1d") if isinstance(apy_data, dict) else apy_data
        if isinstance(apy, bool) or not isinstance(apy, (int, float)) or not math.isfinite(apy) or not 0 <= apy <= 10000:
            continue
        day = _as_date(item.get("date", item.get("timestamp")))
        tvl = item.get("tvl_usd", item.get("tvlUsd"))
        if isinstance(tvl, bool) or not isinstance(tvl, (int, float)) or not math.isfinite(tvl) or tvl < 0:
            tvl = None
        rows.append({"pool_id": pool_id, "observed_on": day, "apy_pct": float(apy),
                     "tvl_usd": float(tvl) if tvl is not None else None,
                     "metric": "APY 1-day average", "source_url": endpoint})
    if not rows:
        raise ValueError("No valid daily APY observations were returned for this pool.")
    by_day = {row["observed_on"]: row for row in rows}
    return sorted(by_day.values(), key=lambda row: row["observed_on"])
