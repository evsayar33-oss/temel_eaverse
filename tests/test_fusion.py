from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch
from collections import Counter
import json
import pytest
import fusion
from fusion import (CATALOGUE, RULES, FAMILIES, LONG, WAIT, REDUCE, MISSING, VERSION,
                    decision, digest, factor_snapshot, tier_direction, coverage)
from config import ASSETS
from engine import build_matrix
from methods import current_signal
import fusion_forward as fw
import fusion_evaluate as ev

NOW=datetime(2026,12,1,12,tzinfo=timezone.utc)
def bundle(data):
    return {"source_sha":"a"*40,"sources":{"rotation":{"data":data,"sha256":digest(data),"observed_at":NOW.isoformat()}}}
def radar(net=-20_000_000):
    return {"seen_at":NOW.isoformat(),"assets":[],
            "continuity":{"assets":{"SPY":{"selected":{"status":"OBSERVED","stale":False,"flow_asof":"2026-11-30",
            "provider":"ETFIQ_HISTORY","daily_flow_usd":net,"daily_observation":{"magnitude_percentile":95,
            "directional_pressure_pct":-50,"robust_z_signed":-3,"robust_z_reference_count":25,
            "robust_z_basis":"SIGNED_NONOVERLAPPING_MEDIAN_MAD_V1"}}}}}}
def call(asset="SPX",side=-1,pub=NOW-timedelta(hours=1)):
    return {"asset":asset,"side":side,"publication_utc":pub.isoformat(),"observed_utc":NOW.isoformat(),
            "source_hash":"b"*64,"entry_allowed":False}
def test_outflow_never_longs_due_to_absolute_magnitude():
    assert current_signal("flow_percentile",99,-50,None,0,flow=-30)==REDUCE
    assert current_signal("flow_percentile_pressure",99,-50,None,0,flow=-30)==REDUCE
    assert current_signal("flow_then_tier1",99,-50,.99,99,flow=-30,tier_side=1)==WAIT
    assert current_signal("flow_percentile",99,-50,None,0)==MISSING
    assert current_signal("robust_z",99,-50,None,0,flow=-30,robust_z=-3)==REDUCE
    assert current_signal("tier1_gate",99,10,1,100)==MISSING

def test_direction_per_asset_future_stale_and_aggregate_not_used():
    tier={"calls":[call(),call("NQ",1),call("SPX",1,NOW+timedelta(days=1))],
          "horizons":{"4":{"model_hit":1,"independent_by_asset_n":100}}}
    assert tier_direction(tier,"SPX","4S",NOW)["side"]==-1
    assert tier_direction(tier,"NQ","4S",NOW)["side"]==1
    assert not tier_direction(tier,"XAU","4S",NOW)
    assert not tier_direction(tier,"SPX","1H",NOW)
    assert not tier_direction(tier,"SPX","4S",NOW+timedelta(hours=7))
    assert not tier_direction({"horizons":tier["horizons"]},"SPX","4S",NOW)
    cells=build_matrix(radar(),tier,observed_at=NOW,bundle=bundle(radar()))
    assert len(cells)==72
    spy=next(c for c in cells if c.asset=="SPY" and c.horizon=="4S")
    assert spy.tier1_hit is None and spy.tier1_n==0 and spy.evidence["tier1"]["side"]==-1
    assert spy.evidence["fusion"]["evidence"]["flow"]["context_horizon"]=="1G"
    assert spy.evidence["fusion"]["variants"]["flow_percentile"]==-1

def test_catalogue_complete_and_missing_not_zero():
    assert len(CATALOGUE)==len(RULES)==2126
    subsets={frozenset(rule[1]) for rule in CATALOGUE if rule[2] in ("all","majority")}
    assert len(subsets)==2**len(FAMILIES)-1
    snap={"families":{"flow":1,"statistics":1,"macro":-1},"variants":{}}
    assert decision(snap,RULES["flow+statistics+macro:majority"])==WAIT # duplicated flow no extra vote
    assert decision(snap,RULES["flow+technical:all"])==MISSING
    assert decision(snap,RULES["flow:all:reverse"])==REDUCE
    assert coverage(snap)["missing"]>0

def test_stale_and_tampered_source_missing():
    bad=radar()
    b=bundle(bad);bad["continuity"]["assets"]["SPY"]["selected"]["daily_flow_usd"]=50
    assert factor_snapshot(b,{},ASSETS[0],"1G",NOW)["families"]["flow"] is None
    b=bundle(radar())
    assert factor_snapshot(b,{},ASSETS[0],"1G",NOW+timedelta(days=8))["families"]["flow"] is None

def test_register_immutable_once_per_horizon_and_no_synthetic(tmp_path):
    cells=build_matrix(radar(),{"calls":[call()]},observed_at=NOW,bundle=bundle(radar()))
    args={"root":tmp_path,"source_sha":"a"*40,"engine_sha":"c"*40}
    assert fw.register(cells,NOW,fixture=True,**args)==0
    assert fw.register(cells,NOW,**args)==66
    assert fw.register(cells,NOW+timedelta(seconds=30),**args)==0
    assert fw.register(cells,NOW+timedelta(hours=4),**args)==11
    rows=fw.read(tmp_path/"fusion_decisions.jsonl")
    assert len({r["id"] for r in rows})==77
    assert all(r["engine_sha"]=="c"*40 for r in rows)

def row(i=0,flow=1,base=1000):
    ts=base+i*20000
    r={"schema":fw.SCHEMA,"version":VERSION,"asset":"SPY","horizon":"4S","observed_ts":ts,
       "families":{"flow":flow,"macro":-1,"technical":flow},"variants":{}}
    r["id"]=digest(r)
    return r
def outcome(r,change=.04):
    return {"schema":fw.SCHEMA,"id":r["id"],"status":"SETTLED_REFERENCE","asset":r["asset"],
            "horizon":r["horizon"],"observed_ts":r["observed_ts"],"entry_ts":r["observed_ts"]+1,
            "exit_ts":r["observed_ts"]+14401,"entry_price":100.,"exit_price":100*(1+change),
            "cash_entry":100.,"cash_exit":100.1}

def test_open_window_no_lookahead_and_no_overnight_4h():
    r=row()
    marks={1000:200,1001:100,1001+3600:101,1001+7200:102,1001+10800:103,1001+14400:104}
    cash={k:100 for k in marks}
    settled=fw.settle_one(r,marks,cash,16000)
    assert settled["entry_ts"]==1001 and settled["exit_ts"]==15401
    assert fw.returns(RULES["flow:all"],r,settled,20)==pytest.approx((.038,.038))
    assert fw.returns(RULES["flow:all:reverse"],r,settled,20)==pytest.approx((0,0))
    assert fw.returns(RULES["flow+position:all"],r,settled,20) is None
    assert fw.settle_one(r,{1001:100,1001+86400:104},{1001:100,1001+86400:100},100000) is None
    assert fw.settle_one(r,{}, {},10**7)["status"]=="UNPRICEABLE"

def test_holdout_only_after_lock_and_comparable_wait_returns():
    training=[row(i,1 if i%2==0 else -1) for i in range(30)]
    outs={r["id"]:outcome(r,.03 if r["families"]["flow"]==1 else -.02) for r in training}
    lock_time=datetime.fromtimestamp(30*20000+5000,timezone.utc)
    report,lock=ev.evaluate_track(training,outs,now=lock_time)
    assert lock["train_evidence_sha256"]
    import copy
    import pytest
    revised=copy.deepcopy(training)
    revised[0]["audit_revision_test"]=True
    with pytest.raises(ValueError,match="Frozen training evidence changed"):
        ev.evaluate_track(revised,outs,lock,now=lock_time)
    assert report["training_evidence_integrity"]=="MATCHED_FROZEN_CONTENT"
    assert lock and report["holdout_windows"]==0
    early=row(30)
    hold=[row(i,1 if i%2==0 else -1) for i in range(31,56)]
    allrows=training+[early]+hold
    outs.update({r["id"]:outcome(r,.03 if r["families"]["flow"]==1 else -.02) for r in [early]+hold})
    report,_=ev.evaluate_track(allrows,outs,lock,now=datetime.fromtimestamp(2000000,timezone.utc))
    assert report["holdout_windows"]==25
    assert report["controls"]["baseline:cash"]["n"]==25
    assert report["checks"]["coverage"]
    assert report["status"]=="HOLDOUT_NOT_VALIDATED" # no independent QS receipt
    assert report["paper_approved"] is False
    assert "flow:all" in report["shadow_methods"]["results"]
    assert report["shadow_methods"]["results"]["baseline:cash"]==[25,0.0]
    assert report["risk"]["actual_net_return"]>0

def test_inadequate_first_block_does_not_permanently_stop_discovery():
    rows=[row(i) for i in range(60)]
    outs={r["id"]:(dict(outcome(r),status="UNPRICEABLE") if i<30 else outcome(r)) for i,r in enumerate(rows)}
    report,lock=ev.evaluate_track(rows,outs,now=datetime.fromtimestamp(2000000,timezone.utc))
    assert lock and lock["train_offset"]==30
    assert report["training_blocks_without_candidate"]==1
    assert lock["trial_count"]==2*len(ev.CATALOGUE)
    assert report["selection_trial_budget"]["planned"]==2*len(ev.CATALOGUE)
    assert not report["selection_trial_budget"]["cross_track_multiplicity_complete"]
    _,later=ev.evaluate_track(rows,outs,now=datetime.fromtimestamp(2000000,timezone.utc),
                              prior_trial_count=ev.planned_trial_count([{"training_lock":lock}]))
    assert later["trial_count"]==4*len(ev.CATALOGUE)

def test_actual_risk_not_excess_and_neutral():
    assert ev.risk_path([-.4,2.0])["ruin_observed"] is False
    assert ev.risk_path([-1.0,.8])["ruin_observed"] is True
    assert ev.risk_path([.1,.1])["max_drawdown"]==0

def test_pinned_superlab_actual_math_when_available():
    import os
    from run import superlab
    qs_path=os.getenv("FUSION_QS_DIR")
    if not qs_path:pytest.skip("Pinned QS integration runs in separate CI job")
    qs=superlab(Path(qs_path))
    training=[row(i,1 if i%2==0 else -1) for i in range(30)]
    def rvalue(r):
        return (.026+(r["observed_ts"]%70000)/1e7) if r["families"]["flow"]==1 else (-.02-(r["observed_ts"]%40000)/1e7)
    outs={r["id"]:outcome(r,rvalue(r)) for r in training}
    lock_time=datetime.fromtimestamp(30*20000+5000,timezone.utc)
    _,lock=ev.evaluate_track(training,outs,now=lock_time)
    hold=[row(i,1 if i%2==0 else -1) for i in range(31,56)]
    outs.update({r["id"]:outcome(r,rvalue(r)) for r in hold})
    report,_=ev.evaluate_track(training+hold,outs,lock,qs=qs,now=datetime.fromtimestamp(2000000,timezone.utc))
    rec=report["superlab"]
    assert rec["status"]=="REPRODUCED_RESEARCH_DIAGNOSTIC"
    assert rec["pbo"] is not None and rec["pbo"]["partitions"]>0
    assert rec["dsr"] is not None
    assert rec["path_diagnostic"]["status"]=="resampling_diagnostic"
    assert not rec["official_accept"] and not report["live_allowed"]

def test_archive_replay_does_not_use_later_sources_or_write_forward(tmp_path):
    from archive_replay import archive_sets,build_archive_decisions,replay
    root=tmp_path/"history";(root/"rotation").mkdir(parents=True)
    past=NOW-timedelta(days=3)
    r=radar();r["seen_at"]=past.isoformat()
    r["continuity"]["assets"]["SPY"]["selected"]["flow_asof"]=(past-timedelta(days=1)).date().isoformat()
    (root/"rotation/20261128T120000000000Z.json").write_text(json.dumps(r))
    # A future macro publication must not be used by the earlier archived decision.
    macro={"as_of":NOW.isoformat(),"indicators":[{"id":"M2SL","freq":"M","max_age":90,"stale":False,"period":"2026-11-01","changes":{"1A":1}}]}
    (root/"2026-12-01.json").write_text(json.dumps(macro))
    sets=archive_sets(tmp_path,NOW)
    decisions=build_archive_decisions(sets,{"calls":[call()]}, "a"*40,NOW)
    assert decisions and all(x["families"]["liquidity"] is None for x in decisions)
    out=replay(tmp_path,{"calls":[call()]},"a"*40,NOW,price_reader=lambda *a:[])
    assert out["decision_count"]>0 and not out["selection_permitted"] and out["priced_count"]==0
    assert not list(tmp_path.glob("fusion_*.jsonl"))


def test_normal_cost_continues_using_one_existing_future_id_despite_stress_loss():
    first=row(5)
    later=row(6)
    receipt={"candidate":"flow:all",
             "stress":{"20":{"n":25,"mean_excess":.0005},"40":{"n":25,"mean_excess":-.0015}},
             "checks":{"independent_statistical_review":True,"positive_40bps":False},
             "superlab":{"status":"REPRODUCED_RESEARCH_DIAGNOSTIC","source_sha":"a"*40,
                         "panel_sha":"b"*64,"cohort":["flow:all","baseline:cash"]}}
    before=first["observed_ts"]
    got=ev.normal_cost_followthrough(receipt,before,[later,first],{})
    assert got["decision_id"]==later["id"]
    assert got["status"]=="FIRST_SEEN_DECISION_REUSED" and got["outcome_status"]=="PENDING"
    assert got["stress_mean_net_excess"]<0 and not got["paper_approved"] and not got["live_allowed"]
    assert ev.normal_cost_followthrough(receipt,before,[first],{})["status"]=="WAITING_NEW_FIRST_SEEN_DECISION"
    invalid={**receipt,"superlab":{**receipt["superlab"],"cohort":["baseline:cash"]}}
    assert ev.normal_cost_followthrough(invalid,before,[later],{})["status"]=="INDEPENDENT_REVIEW_PENDING"
    assert ev.normal_cost_followthrough(receipt|{"stress":{"20":{"n":25,"mean_excess":0}}},before,[later],{}) is None


def test_frozen_recovery_checks_original_endpoints():
    import fusion_forward as fw
    r=row(1,1);r["observed_ts"]=1000;r["horizon"]="4S"
    marks={1001+i*3600:100+i for i in range(5)};cash={k:100 for k in marks}
    old=fw.settle_one(r,marks,cash,16000)
    rec=fw.recovery_receipt(r,old,marks,cash)
    assert rec["status"] in ("MEASURED_REFERENCE_ONLY","NO_RISK_ASSET_ENTRY")
    changed=dict(marks);changed[15401]=999
    assert fw.recovery_receipt(r,old,changed,cash)["status"]=="BLOCKED_REVISED_ENDPOINT"

def test_positive_fusion_children_frozen_and_distinct():
    from fusion_evaluate import evolution_variants
    from fusion import CATALOGUE
    parents=[x[0] for x in CATALOGUE if not x[0].startswith("baseline:")][:4]
    children=evolution_variants(parents)
    assert len(children)==6
    assert len({x["id"] for x in children})==6
    assert all(x["parent"]==parents[0] for x in children)
    assert evolution_variants(parents)==children
    assert evolution_variants(parents[:1])==[]
