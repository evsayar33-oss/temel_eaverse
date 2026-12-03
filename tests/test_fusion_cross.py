"""Crossed methods execute through the real coverage runner and its journal."""
import json
from pathlib import Path
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import fusion_coverage as coverage
from fusion import VERSION, VARIANTS
from fusion_cross import CROSS, TECHNICAL, FUNDAMENTAL_FAMILIES, FUNDAMENTAL_VARIANTS


def cells(tech=1, flow=1):
    return [SimpleNamespace(asset=k.split("/")[0],horizon=k.split("/")[1],
                            evidence={"fusion":{"version":VERSION,
                                                "families":{"flow":flow},
                                                "variants":{"price_momentum":tech,"robust_z":flow},
                                                "evidence":{"case":"test"}}})
            for k in coverage.TRACKS]


def test_cross_catalogue_and_execution(tmp_path):
    specs=CROSS.catalogue
    assert len(specs)==len(TECHNICAL)*(len(FUNDAMENTAL_FAMILIES)+len(FUNDAMENTAL_VARIANTS))*4
    assert len(set(r[0] for r in specs))==len(specs)
    assert set(FUNDAMENTAL_VARIANTS)|set(TECHNICAL)==set(VARIANTS)
    assert not set(CROSS.methods)&set(coverage.METHODS)

    first=datetime(2026,1,1,12,tzinfo=timezone.utc)
    root=tmp_path/"cross"
    report=tmp_path/"cross.md"
    sha="a"*40
    kwargs=dict(root=root,lane=CROSS,report_path=report)
    assert coverage.run(cells(),first,sha,None,sha,fixture=True,**kwargs) is None
    assert not root.exists() and not report.exists()
    coverage.run(cells(),first,sha,None,sha,price_reader=lambda *a:[],**kwargs)
    state=coverage.restore(root,CROSS)
    key="SPY/4S"
    assert state["schema"]!=coverage.SCHEMA_ID
    before=state["tracks"][key]["pending"][0]
    observed=int(first.timestamp())
    assert before["observed_ts"]==observed
    assert before["source_sha"]==sha

    def prices(symbol,*args):
        return [(observed+3600*i,100.0 if symbol=="SGOV" else 100+i) for i in range(1,6)]
    coverage.run(cells(flow=None),first+timedelta(hours=6),sha,None,sha,price_reader=prices,**kwargs)
    after=coverage.restore(root,CROSS)
    rows={r["method"]:r for r in coverage.method_details(after,key,CROSS)}
    m=rows["cross:price_momentum:variants:robust_z:confirm"]
    assert m["priced_windows"]==1 and not m["available_now"] and not m["pending"]
    assert m["mean_excess_by_cost_bps"]["20"]>0
    assert rows["cross:price_momentum:variants:robust_z:confirm:reverse"]["mean_excess_by_cost_bps"]["20"]==0
    assert rows["cross:tier_direction:variants:robust_z:confirm"]["priced_windows"]==0
    assert "robust_z" in m["missing_factors"]
    assert not after["paper_approved"] and not after["live_allowed"]
    # First-seen records stay intact; replay finds the same independent result.
    journal=root/"events/2026-01.jsonl"
    entry=json.loads(journal.read_text().splitlines()[0])
    _, code, _, compact=entry["cells"][coverage.TRACKS.index(key)]
    assert "observed_ts" not in compact and "source_sha" not in compact
    assert coverage._expand_row(compact,key,code,entry)==before
    (root/"report.json").unlink()
    assert coverage.restore(root,CROSS)==after


def test_cross_each_decision_operator():
    from fusion import LONG, REDUCE, WAIT, MISSING
    specs={r[0]:r for r in CROSS.catalogue}
    p="cross:price_momentum:families:macro:"
    snap={"variants":{"price_momentum":-1},"families":{"macro":1}}
    assert CROSS.decide(snap,specs[p+"confirm"])==WAIT
    assert CROSS.decide(snap,specs[p+"opposed"])==REDUCE
    assert CROSS.decide(snap,specs[p+"opposed:reverse"])==LONG
    snap["families"]={}
    assert CROSS.decide(snap,specs[p+"opposed"])==MISSING


def test_quiet_cross_cycle_has_no_repeated_cell_payload(tmp_path):
    sha="a"*40
    first=datetime(2026,1,1,12,tzinfo=timezone.utc)
    root=tmp_path/"cross"
    kw=dict(root=root,lane=CROSS,report_path=tmp_path/"cross.md",price_reader=lambda *a:[])
    coverage.run(cells(),first,sha,None,sha,**kw)
    coverage.run(cells(),first+timedelta(minutes=30),sha,None,sha,**kw)
    journal=(root/"events/2026-01.jsonl").read_text().splitlines()
    assert len(journal)==2 and len(journal[1].encode())<400
    assert json.loads(journal[1])["cells"]==[]
    state=coverage.restore(root,CROSS)
    assert len(state["tracks"])==72 and all(t["observations"]==2 for t in state["tracks"].values())
    assert state["tracks"]["SPY/4S"]["pending"][0]["observed_ts"]==int(first.timestamp())


def test_malformed_cross_journal_does_not_block_legacy_publication(tmp_path, monkeypatch):
    import run as entry

    monkeypatch.chdir(tmp_path)
    root = tmp_path / "cross"
    journal = root / "events" / "2026-01.jsonl"
    journal.parent.mkdir(parents=True)
    journal.write_bytes(b"bad json\n")
    report = tmp_path / "cross.md"
    monkeypatch.setattr(entry, "CROSS_ROOT", root)
    monkeypatch.setattr(entry, "CROSS_REPORT", report)
    monkeypatch.setattr(entry.sys, "argv", ["run.py"])
    monkeypatch.setattr(entry, "load_bundle", lambda *a: ({"source_sha": "a"*40}, {}))
    monkeypatch.setattr(entry, "git_sha", lambda *a: "b"*40)
    monkeypatch.setattr(entry, "source", lambda *a: ({}, {}))
    monkeypatch.setattr(entry, "build_matrix", lambda *a, **k: cells())
    monkeypatch.setattr(entry, "summary", lambda *a: {})
    monkeypatch.setattr(entry, "observed_market_regime", lambda *a: {})
    monkeypatch.setattr(entry, "build_research_controls", lambda *a: {})
    monkeypatch.setattr(entry, "evaluate", lambda **k: {"tracks": ["legacy"]})
    monkeypatch.setattr(entry, "load_latest", lambda: {"methods": ["legacy"]})
    monkeypatch.setattr(entry, "coverage_run", lambda *a, **k: coverage.run(*a, **k) if "lane" in k else ["legacy"])
    called = []
    monkeypatch.setattr(entry, "settle", lambda *a: called.append("settle") or 2)
    monkeypatch.setattr(entry, "register", lambda *a, **k: called.append("register") or 3)
    monkeypatch.setattr(entry, "persist", lambda *a: Path("state").mkdir())
    monkeypatch.setattr(entry, "write_status", lambda *a: called.append("status"))

    entry.main()
    snapshot = json.loads((tmp_path / "state/latest.json").read_text())
    assert called == ["settle", "register", "status"]
    assert snapshot["coverage_forward"]["tracks"] == ["legacy"]
    assert snapshot["fusion_research"]["tracks"] == ["legacy"]
    assert snapshot["coverage_cross"]["status"] == "CROSS_UNVERIFIED"
    assert "totals" not in snapshot["coverage_cross"]
    assert journal.read_bytes() == b"bad json\n" and not report.exists()
    assert entry.cross_summary(cells(), None, None, None, None, offline=True, prices=None)["status"] == "CROSS_OFFLINE"
    assert journal.read_bytes() == b"bad json\n" and not report.exists()
