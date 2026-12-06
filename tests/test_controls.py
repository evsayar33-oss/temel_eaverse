from data_quality import inspect_sources
from promotion import promotion_gate
from health import check_state

def test_quality_is_explicit_when_sources_are_empty():
    result = inspect_sources({}, {})
    assert result["status"] == "DEGRADED" and result["issues"]

def test_promotion_blocks_without_one_validated_method():
    assert promotion_gate([])["status"] == "BLOCKED"


def test_missing_state_fails_closed(tmp_path):
    assert check_state(str(tmp_path / "missing.json"))[0] is False


def test_quality_does_not_label_missing_primary_and_horizons_pass():
    from datetime import datetime,timezone
    radar={"seen_at":"2026-12-06T09:00:00+00:00","continuity":{"assets":{
        "SPY":{"primary_usable":False,"selected":{"status":"OBSERVED","stale":False,
                "flow_asof":"2026-12-04","daily_flow_usd":0}}
    }}}
    r=inspect_sources(radar,{},datetime(2026,12,6,12,tzinfo=timezone.utc))
    assert r["status"]=="DEGRADED"
    assert r["primary_current"]==0 and r["primary_expected"]==12
    assert r["flow_horizons_available"]==1 and r["flow_horizons_expected"]==60
    assert "SPY/1G" not in r["flow_missing"]
    assert "SPY/1A" in r["flow_missing"]
    assert "SPX/4S" not in r["tier_missing"]  # asset name is used in the report
    assert "SPY/4S" in r["tier_missing"]
