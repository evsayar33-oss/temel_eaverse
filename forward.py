"""Mature observations into costed forward results.

Yahoo's public chart endpoint is used only as a price reference. Missing or
stale prices remain pending. The ledger never fabricates an outcome.
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import requests

from config import HORIZONS

STATE_DIR = Path("state")
COST_BPS = 10.0
QUALIFICATION_VERSION = "FORWARD_V2_OBSERVED_OPEN"
HOURS = {"4S": 4, "1G": 24, "1H": 24 * 7, "1A": 24 * 30, "3A": 24 * 91, "1Y": 24 * 365}


def _epoch(value: str) -> int:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("timestamp must include timezone")
    return int(parsed.timestamp())


def _prices(symbol: str, start: int, end: int, interval: str) -> list[tuple[int, float]]:
    # The chart timestamps denote bar OPENS. Never use a future close at
    # that timestamp. Daily adjusted opens retain corporate-action handling.
    for host in ("query1.finance.yahoo.com", "query2.finance.yahoo.com"):
        try:
            url = f"https://{host}/v8/finance/chart/{symbol}"
            response = requests.get(url, params={"period1": start, "period2": end, "interval": interval,
                                                  "events": "div,splits"}, timeout=20,
                                    headers={"User-Agent": "temel-eaverse/0.1"})
            response.raise_for_status()
            chart = response.json()["chart"]
            data = chart["result"][0]
            if chart.get("error") or data["meta"]["symbol"] != symbol:
                raise ValueError("wrong or unavailable price series")
            stamps = data["timestamp"]
            quote = data["indicators"]["quote"][0]
            opens = quote["open"]
            # Daily returns include splits/dividends; intraday opens are
            # explicitly reference prices, not executable fills.
            closes = quote["close"] if interval == "1d" else opens
            adjusted = data["indicators"]["adjclose"][0]["adjclose"] if interval == "1d" else opens
            rows = []
            previous = None
            for ts, op, cl, adj in zip(stamps, opens, closes, adjusted, strict=True):
                ts = int(ts)
                if previous is not None and ts <= previous:
                    raise ValueError("unordered or duplicate price bars")
                previous = ts
                if not start <= ts <= end:
                    continue
                if any(not isinstance(v, (int, float)) or isinstance(v, bool)
                       or not math.isfinite(v) or v <= 0 for v in (op, cl, adj)):
                    continue
                rows.append((ts, float(op * adj / cl)))
            if rows:
                return rows
        except (requests.RequestException, KeyError, IndexError, TypeError, ValueError):
            continue
    return []


def _settled(record: dict[str, Any], now: datetime, existing=None, cache=None) -> list[dict[str, Any]]:
    results = []
    existing = set() if existing is None else existing
    cache = {} if cache is None else cache
    metadata = record.get("metadata") or {}
    try:
        observed_at = _epoch(metadata["observed_at"])
    except (KeyError, TypeError, ValueError):
        # Old source timestamps alone cannot prove this combination was
        # actually observed at that time. Preserve old ledger as archive.
        return results
    now_epoch = int(now.timestamp())
    regime_info = metadata.get("market_regime") or {}
    regime = regime_info.get("regime")
    for cell in record.get("cells", []):
        horizon = cell.get("horizon")
        if horizon not in HOURS:
            continue
        asof = cell.get("as_of")
        try:
            source_stamp = _epoch(asof)
        except (TypeError, ValueError):
            continue
        if source_stamp > observed_at or observed_at > now_epoch:
            continue
        start = observed_at
        duration = HOURS[horizon] * 3600
        if start + duration > now_epoch:
            continue
        methods = [(m, f"{record.get('fingerprint')}:{cell['asset']}:{horizon}:{m.get('method_id')}")
                   for m in (cell.get("evidence") or {}).get("methods", [])
                   if m.get("method_id") and m.get("signal") == "LONG_CANDIDATE"]
        methods = [(m, oid) for m, oid in methods if oid not in existing]
        if not methods:
            continue
        interval = "1h" if horizon in ("4S", "1G") else "1d"
        window_end = min(now_epoch, start + duration + 6 * 86400)
        def get(symbol):
            key = (symbol, start, window_end, interval)
            if key not in cache:
                cache[key] = dict(_prices(*key))
            return cache[key]
        asset_rows, cash_rows = get(cell["asset"]), get("SGOV")
        common = sorted(t for t in asset_rows.keys() & cash_rows.keys() if start <= t <= now_epoch)
        if not common:
            continue
        entry = common[0]
        target = entry + duration
        exit_ = next((t for t in common if t >= target), None)
        if exit_ is None or entry-start > 3*86400 or exit_-target > 3*86400:
            continue
        asset_return = asset_rows[exit_] / asset_rows[entry] - 1
        cash_return = cash_rows[exit_] / cash_rows[entry] - 1
        gross = asset_return - cash_return
        for method, oid in methods:
            results.append({
                "observation_id": oid, "qualification_version": QUALIFICATION_VERSION,
                "method_id": method["method_id"], "asset": cell["asset"], "horizon": horizon,
                "signal": method["signal"], "as_of": asof, "observed_at": metadata["observed_at"],
                "settled_at": now.isoformat(), "entry_ts": entry, "exit_ts": exit_,
                "entry_price": asset_rows[entry], "exit_price": asset_rows[exit_],
                "cash_entry": cash_rows[entry], "cash_exit": cash_rows[exit_],
                "gross_excess_return": gross, "cost_bps": COST_BPS,
                "net_excess_return": gross - COST_BPS / 10000,
                "coverage": 1.0, "price_source": "YAHOO_CHART_MATCHED_OPEN_REFERENCE",
                "regime": regime if regime in ("UP", "DOWN", "SIDEWAYS") else None,
                "regime_evidence": regime_info or None,
            })
    return results


def settle_forward() -> int:
    observations = STATE_DIR / "observations.jsonl"
    ledger = STATE_DIR / "forward_ledger.jsonl"
    if not observations.exists():
        return 0
    existing = set()
    if ledger.exists():
        for line in ledger.read_text().splitlines():
            if line.strip():
                existing.add(json.loads(line).get("observation_id"))
    added = 0
    now = datetime.now(timezone.utc)
    cache = {}
    for line in observations.read_text().splitlines():
        if not line.strip():
            continue
        for result in _settled(json.loads(line), now, existing, cache):
            if result["observation_id"] in existing:
                continue
            with ledger.open("a") as handle:
                handle.write(json.dumps(result, ensure_ascii=False, sort_keys=True) + "\n")
            existing.add(result["observation_id"])
            added += 1
    return added
