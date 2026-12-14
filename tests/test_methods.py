from methods import METHODS, compare_methods, current_signal
from forward import QUALIFICATION_VERSION


def test_catalog_runs_all_methods_without_promoting_snapshot():
    assert len(METHODS) == 6
    assert current_signal("flow_percentile", 80, 10, None, 0, flow=10) == "LONG_CANDIDATE"
    assert current_signal("flow_then_tier1", 80, 10, 1.0, 4) == "UNAVAILABLE"


def test_comparison_fails_closed_until_sample_is_sufficient():
    result = compare_methods([{"method_id": "flow_percentile", "net_excess_return": 0.02, "coverage": 1.0}])
    item = next(x for x in result if x["method_id"] == "flow_percentile")
    assert item["status"].startswith("PENDING")
    assert not item["selected"]


def test_positive_sample_still_needs_all_validation_gates():
    records = [{"method_id": "flow_percentile", "net_excess_return": 0.01, "coverage": 1.0,
                "qualification_version": QUALIFICATION_VERSION, "signal": "LONG_CANDIDATE",
                "asset": "SPY", "horizon": "4S", "entry_ts": i*100, "exit_ts": i*100+20,
                "observation_id": str(i)} for i in range(30)]
    result = compare_methods(records)
    item = next(x for x in result if x["method_id"] == "flow_percentile")
    assert not item["selected"]
    assert item["status"].startswith("PENDING")
    assert item["mean_excess_bps"] == 100.0


def test_wait_legacy_and_overlaps_not_false_eliminations():
    rows = [{"method_id": "flow_percentile", "net_excess_return": 0.0, "coverage": 1.0,
             "signal": "WAIT"} for _ in range(360)]
    item = compare_methods(rows)[0]
    assert item["observations"] == 0
    assert item["archived_or_overlapping_records"] == 360
    assert item["status"].startswith("PENDING")
    base = {"method_id": "flow_percentile", "net_excess_return": 0.01,
            "coverage": 1.0, "qualification_version": QUALIFICATION_VERSION,
            "signal": "LONG_CANDIDATE", "asset": "SPY", "horizon": "4S",
            "entry_ts": 10, "exit_ts": 30}
    item = compare_methods([dict(base, observation_id="first"),
                            dict(base, observation_id="overlap", entry_ts=20, exit_ts=40)])[0]
    assert item["observations"] == 1


def test_simultaneous_assets_and_horizons_do_not_multiply_independent_observations():
    rows = [{"method_id": "flow_percentile", "net_excess_return": .01,
             "coverage": 1.0, "qualification_version": QUALIFICATION_VERSION,
             "signal": "LONG_CANDIDATE", "asset": f"ASSET{i}", "horizon": "4S" if i%2 else "1G",
             "entry_ts": 100, "exit_ts": 200, "observation_id": str(i),
             "regime": str(i%3)} for i in range(60)]
    item = compare_methods(rows)[0]
    assert item["observations"] == 60
    assert item["nonoverlapping_validation_observations"] == 1
    assert item["concurrent_windows_excluded_from_statistics"] == 59
    assert not item["selected"] and not item["trade_authorized"]
    assert item["status"].startswith("PENDING")
    # Selection is independent of observed return magnitude and input order.
    from methods import nonoverlapping_validation_sample
    before = nonoverlapping_validation_sample(rows)[0]["observation_id"]
    rows = [dict(r, net_excess_return=-r["net_excess_return"]*int(r["observation_id"])) for r in reversed(rows)]
    assert nonoverlapping_validation_sample(rows)[0]["observation_id"] == before
