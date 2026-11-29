from datetime import datetime, timezone
from unittest.mock import patch

import forward


def record():
    return {"fingerprint": "x", "metadata": {
        "observed_at": "1970-01-01T00:01:40+00:00",
        "market_regime": {"regime": "UP"}},
        "cells": [{
            "asset": "SPY", "horizon": "4S", "as_of": "1970-01-01T00:01:40+00:00",
            "evidence": {"methods": [{"method_id": "flow_percentile", "signal": "LONG_CANDIDATE"}]},
        }]}


def test_settlement_uses_cash_baseline_and_cost():
    rows = {
        "SPY": [(100, 100.0), (100 + 4 * 3600, 101.0)],
        "SGOV": [(100, 100.0), (100 + 4 * 3600, 100.1)],
    }
    with patch.object(forward, "_prices", side_effect=lambda symbol, start, end, interval: rows[symbol]):
        result = forward._settled(record(), datetime.fromtimestamp(100 + 4 * 3600 + 1, timezone.utc))
    assert len(result) == 1
    assert round(result[0]["net_excess_return"], 6) == round(0.01 - 0.001 - 0.001, 6)
    assert result[0]["regime"] == "UP"
    assert result[0]["qualification_version"] == forward.QUALIFICATION_VERSION


def test_future_or_mismatched_exit_not_settled():
    end = 100 + 4*3600
    rows = {"SPY": [(100, 100), (end, 101)], "SGOV": [(100, 100), (end+1, 101)]}
    with patch.object(forward, "_prices", side_effect=lambda symbol, *args: rows[symbol]):
        assert not forward._settled(record(), datetime.fromtimestamp(end, timezone.utc))


def test_wait_and_legacy_never_consume_price_capacity():
    old = record()
    del old["metadata"]
    wait = record()
    wait["cells"][0]["evidence"]["methods"][0]["signal"] = "WAIT"
    with patch.object(forward, "_prices") as prices:
        now = datetime.fromtimestamp(100 + 5*3600, timezone.utc)
        assert not forward._settled(old, now)
        assert not forward._settled(wait, now)
        prices.assert_not_called()
