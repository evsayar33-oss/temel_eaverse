import json
from datetime import datetime, timedelta, timezone

from observation_recovery import should_dispatch


def test_recovery_dispatch_gates(tmp_path):
    path = tmp_path / "latest.json"
    now = datetime(2026, 12, 3, 10, tzinfo=timezone.utc)
    cells = [{"asset": str(asset), "horizon": str(horizon)}
             for asset in range(12) for horizon in range(6)]
    payload = {"cells": cells, "methods": ["test"],
               "metadata": {"fusion_version": "test", "offline": False}}

    def set_age(age):
        payload["metadata"]["observed_at"] = (now - timedelta(hours=age)).isoformat()
        path.write_text(json.dumps(payload))

    old = {"status": "completed", "created_at": (now - timedelta(hours=7)).isoformat()}
    set_age(11)
    assert should_dispatch(path, [old], now)
    assert not should_dispatch(path, [], now)
    assert not should_dispatch(path, [{**old, "status": "in_progress"}], now)
    assert not should_dispatch(path, [{**old, "created_at": now.isoformat()}], now)
    # Preventive recovery before the ten-hour health failure.
    set_age(8)
    assert should_dispatch(path, [old], now)
    set_age(5)
    assert not should_dispatch(path, [old], now)
    set_age(5.1)
    assert should_dispatch(path, [old], now)
    set_age(4)
    assert not should_dispatch(path, [old], now)
    set_age(8)
    assert not should_dispatch(path, [{**old, 'created_at': (now - timedelta(hours=3)).isoformat()}], now)
    payload['metadata'].pop('fusion_version')
    set_age(11)
    assert not should_dispatch(path, [old], now)
    payload['metadata']['fusion_version'] = 'test'
    payload['cells'].pop()
    set_age(11)
    assert not should_dispatch(path, [old], now)
    payload['cells'] = cells + [{'asset': '11', 'horizon': '5'}]
    set_age(-1)
    assert not should_dispatch(path, [old], now)
    payload["metadata"]["offline"] = True
    set_age(11)
    assert not should_dispatch(path, [old], now)
