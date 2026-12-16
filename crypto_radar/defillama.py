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


def fetch_earn_pools(api_key: str, protocol: str = "", chain: str = "",
                     min_tvl: float = 0, page: int = 1, limit: int = 100,
                     timeout: int = 15, opener=urlopen) -> dict:
    """Search the paginated DeFiLlama earn-pool catalogue."""
    if not isinstance(api_key, str) or not api_key.strip():
        raise ValueError("A DeFiLlama API key is required.")
    if isinstance(min_tvl, bool) or not isinstance(min_tvl, (int, float)) or not math.isfinite(min_tvl) or min_tvl < 0:
        raise ValueError("Minimum TVL must be a non-negative number.")
    if isinstance(page, bool) or not isinstance(page, int) or page < 1:
        raise ValueError("Page must be a positive integer.")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 300:
        raise ValueError("Page size must be between 1 and 300.")
    params = {"page": page, "limit": limit}
    if protocol.strip():
        params["protocol"] = protocol.strip().lower()
    if chain.strip():
        params["chain"] = chain.strip().lower()
    if min_tvl:
        params["min_tvl"] = min_tvl
    endpoint = f"{BASE_URL}/yields/v2/earn/query?{urlencode(params)}"
    request = Request(endpoint, headers={"x-api-key": api_key.strip(), "Accept": "application/json", "User-Agent": "Crypto-Radar/1.0"})
    try:
        with opener(request, timeout=timeout) as response:
            if getattr(response, "status", 200) != 200:
                raise ValueError(f"DeFiLlama returned HTTP {response.status}.")
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        if error.code in (401, 403, 500):
            raise ValueError("DeFiLlama rejected the API key or plan access. Check your API plan and key.") from None
        raise ValueError(f"DeFiLlama API request failed (HTTP {error.code}).") from None
    except (URLError, TimeoutError, OSError):
        raise ValueError("Could not reach DeFiLlama. Check the connection and try again.") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ValueError("DeFiLlama returned invalid JSON.") from None
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise ValueError("Unexpected DeFiLlama catalogue response: expected a data list.")
    pagination = payload.get("pagination") if isinstance(payload.get("pagination"), dict) else {}
    pools = []
    for item in payload["data"]:
        if not isinstance(item, dict):
            continue
        apy = item.get("apy") if isinstance(item.get("apy"), dict) else {}
        current = apy.get("current") if isinstance(apy.get("current"), dict) else {}
        avg7 = apy.get("avg_7d") if isinstance(apy.get("avg_7d"), dict) else {}
        avg30 = apy.get("avg_30d") if isinstance(apy.get("avg_30d"), dict) else {}
        pool_id = item.get("pool") or item.get("pool_id") or item.get("id")
        if not isinstance(pool_id, str) or not POOL_ID_RE.fullmatch(pool_id):
            continue
        tvl = item.get("tvl_usd", item.get("tvlUsd"))
        current_apy = current.get("total")
        if isinstance(current_apy, bool) or not isinstance(current_apy, (int, float)) or not math.isfinite(current_apy) or current_apy < 0:
            current_apy = item.get("apy") if isinstance(item.get("apy"), (int, float)) and not isinstance(item.get("apy"), bool) and math.isfinite(item.get("apy")) and item.get("apy") >= 0 else None
        pools.append({
            "pool_id": pool_id,
            "name": str(item.get("poolMeta") or item.get("symbol") or item.get("name") or "Unnamed pool"),
            "protocol": str(item.get("project") or item.get("protocol") or "Unknown"),
            "chain": str(item.get("chain") or "Unknown"),
            "symbol": str(item.get("symbol") or ""),
            "tvl_usd": float(tvl) if isinstance(tvl, (int, float)) and not isinstance(tvl, bool) and math.isfinite(tvl) and tvl >= 0 else None,
            "apy_current_pct": current_apy,
            "apy_7d_pct": avg7.get("total"),
            "apy_30d_pct": avg30.get("total"),
            "stablecoin": item.get("stablecoin"),
            "underlying_tokens": item.get("underlying_tokens", []),
            "source_url": endpoint,
        })
    return {
        "pools": pools,
        "page": pagination.get("page", page),
        "limit": pagination.get("limit", limit),
        "total": pagination.get("total"),
        "pages": pagination.get("pages"),
        "source_url": endpoint,
    }
