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
