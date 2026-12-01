from config import ASSETS, HORIZONS
from engine import build_matrix, summary


def fixtures():
    radar = {
        "seen_at": "2026-11-26T00:00:00+00:00",
        "continuity": {"assets": {"SPY": {"selected": {
            "daily_flow_usd": 2_000_000,
            "status":"OBSERVED", "stale":False, "flow_asof":"2026-11-25",
            "daily_observation": {"magnitude_percentile": 80, "reference_count": 52},
            "horizons": {"1H": {"net_usd_m": 10, "reference_count": 52, "action": "ALIM ADAYI"}},
        }}}},
    }
    tier = {
        "horizons": {"4": {"verdict": "INSUFFICIENT", "independent_by_asset_n": 4, "model_hit": 1.0}},
        "price_coverage": {"SPX": {"valid": 7, "polls": 37}},
    }
    return radar, tier


def test_builds_every_asset_horizon_cell():
    radar, tier = fixtures()
    cells = build_matrix(radar, tier)
    assert len(cells) == len(ASSETS) * len(HORIZONS) == 72
    assert summary(cells)["expected_cell_count"] == 72
    assert summary(cells)["proven_cells"] == 0


def test_does_not_promote_insufficient_tier_evidence():
    radar, tier = fixtures()
    cell = next(c for c in build_matrix(radar, tier) if c.asset == "SPY" and c.horizon == "4S")
    assert cell.tier1_n == 0
    assert "ÖLÇÜLEMEDİ" in cell.combined_status


def test_long_horizon_uses_radar_observation():
    radar, tier = fixtures()
    cell = next(c for c in build_matrix(radar, tier) if c.asset == "SPY" and c.horizon == "1H")
    assert cell.flow_usd_m == 10
    assert cell.reference_count == 52



def test_market_regime_only_uses_fresh_published_price():
    from datetime import datetime, timezone
    from engine import observed_market_regime
    now = datetime(2026, 11, 29, tzinfo=timezone.utc)
    radar = {"seen_at": "2026-11-28T00:00:00+00:00", "assets": [
        {"symbol": "SPY", "price_asof": "2026-11-27", "horizons": {"1A": {"total_return_pct": -5.3}}}]}
    assert observed_market_regime(radar, now)["regime"] == "DOWN"
    radar["assets"][0]["price_asof"] = "2026-11-01"
    assert observed_market_regime(radar, now) is None

def test_robust_z_new_forward_only_and_stale_or_rounded_blocked():
    from datetime import datetime, timezone
    radar,tier=fixtures()
    source=radar["continuity"]["assets"]["SPY"]["selected"]
    source.update(status="OBSERVED",stale=False,provider="ETFIQ_HISTORY",flow_asof="2026-11-25")
    source["daily_observation"].update(robust_z_signed=2.5,robust_z_reference_count=20,
                                  robust_z_basis="SIGNED_NONOVERLAPPING_MEDIAN_MAD_V1")
    def signal(now=None):
        cells=build_matrix(radar,tier,observed_at=now)
        c=next(c for c in cells if c.asset=="SPY" and c.horizon=="1G")
        return next(x["signal"] for x in c.evidence["methods"] if x["method_id"]=="robust_z")
    assert signal()=="LONG_CANDIDATE"
    source["daily_flow_usd"]=-2_000_000
    assert signal()=="WAIT"
    source["daily_flow_usd"]=2_000_000
    assert signal(datetime(2026,12,10,tzinfo=timezone.utc))=="REQUIRES_HISTORY"
    source["provider"]="FARSIDE_DAILY"
    assert signal()=="REQUIRES_HISTORY"
