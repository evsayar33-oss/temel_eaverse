from datetime import datetime,timezone,timedelta
from pathlib import Path
import json
from config import ASSETS,HORIZONS
from health import check_state
from status_report import render,write

NOW=datetime(2026,12,1,13,0,tzinfo=timezone.utc)

def snapshot():
    return {
        "metadata":{"observed_at":NOW.isoformat(),"fusion_version":"V1","offline":False,
                    "source_unavailable":{"macro":"TIMEOUT"}},
        "cells":[{"asset":a.symbol,"horizon":h,
                  "evidence":{"fusion_coverage":{"registered":4,"evaluated":2},
                              "fusion":{"families":{"flow":1,"macro":None}}}}
                 for a in ASSETS for h in HORIZONS],
        "methods":[{"method_id":"flow"}],
        "fusion_research":{"version":"V1","registered_methods":4,"decision_count":1,"outcome_count":0,
                           "tracks":[{"track":"SPY/4S","status":"FORWARD_PENDING","scheduled":1,"priced":0}]},
        "controls":{"data_quality":{"status":"DEGRADED","issues":["kaynak eskimiş"]},
                    "corroboration":{"status":"PARTIAL","issues":["bağımsız teyit yok"]}}
    }

def test_status_distinguishes_counts_and_pending():
    p=snapshot()
    r=render(p,{"decision_count":3,"priced_count":2,"tracks":[{"track":"SPY/4S","priced":1,"measured_methods":2}]})
    assert "144 / 288 (%50,0)" in r
    assert "İleri sonuç bekliyor" in r
    assert "Hesaplanabilir eşleşme bir backtest sonucu değildir" in r
    assert "macro: TIMEOUT" in r and "bağımsız teyit yok" in r
    assert "state/fusion_outcomes.jsonl" not in r
    p["fusion_research"]["outcome_count"]=1
    assert "state/fusion_outcomes.jsonl" in render(p,{})
    assert "actions/workflows/observe.yml" in r

def test_status_without_snapshot_and_atomic_write(tmp_path):
    path=tmp_path/"STATUS.md"
    write({}, {}, path)
    assert "ilk gerçek gözlemi henüz yok" in path.read_text()
    assert not path.with_suffix(".tmp").exists()

def test_health_pending_is_not_a_failure_but_stale_is(tmp_path):
    p=snapshot()
    path=tmp_path/"latest.json";path.write_text(json.dumps(p))
    assert check_state(str(path),now=NOW+timedelta(hours=4))[0]
    assert not check_state(str(path),now=NOW+timedelta(hours=11))[0]
    p["metadata"]["offline"]=True;path.write_text(json.dumps(p))
    assert not check_state(str(path),now=NOW)[0]
