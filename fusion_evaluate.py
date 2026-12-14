"""Matched, chronological, asset/horizon-specific evaluation.

The first locked training cohort selects the rule; the holdout cannot select
a winner. Quant Superlab independently recomputes PBO/DSR and path diagnostics.
No official ACCEPT or real order permission is emitted.
"""
from collections import defaultdict
from statistics import mean
from pathlib import Path
from datetime import datetime,timezone
import json
import math
from fusion import CATALOGUE,RULES,COSTS,VERSION,digest,decision,MISSING,LONG
from fusion_forward import SCHEMA,read,append,returns,raw_returns,add_horizon
import random

def block_ci(values, seed=17, samples=1000):
    if len(values)<2:return None
    rng=random.Random(seed);n=len(values);block=min(4,n);means=[]
    for _ in range(samples):
        path=[]
        while len(path)<n:
            at=rng.randrange(n);path.extend(values[(at+j)%n] for j in range(block))
        means.append(mean(path[:n]))
    means.sort();return means[int(.025*samples)],means[int(.975*samples)-1]

MIN_TRAIN=30
MIN_TEST=25
MIN_COVERAGE=.8
CONTROL_IDS=("flow:all","macro:all","technical:all","baseline:always_asset","baseline:cash")
# Fixed training/holdout counts avoid selecting on a growing holdout.
COHORT_SIZE=MIN_TRAIN+MIN_TEST


def risk_path(values):
    wealth=peak=1.;dd=0.;peak_i=0;longest=0;ruin=False
    for i,r in enumerate(values,1):
        wealth*=1+r
        if not math.isfinite(wealth) or wealth<=0:ruin=True;break
        if wealth>=peak:
            if i-peak_i>1:longest=max(longest,i-peak_i)
            peak=wealth;peak_i=i
        else:dd=max(dd,1-wealth/peak)
    return {"actual_net_return":wealth-1,"max_drawdown":dd,"ruin_observed":ruin,
            "longest_recovery_or_open_periods":max(longest,len(values)-peak_i),
            "unrecovered_periods":len(values)-peak_i}


def aligned(rows,outcomes):
    """Use one nonoverlapping price window per track. Missing remains in denominator."""
    selected=[];last_exit=-1
    for row in sorted(rows,key=lambda x:x["observed_ts"]):
        o=outcomes.get(row["id"])
        if not o:
            selected.append((row,None));continue
        if (o.get("asset")!=row["asset"] or o.get("horizon")!=row["horizon"]
                or o.get("observed_ts")!=row["observed_ts"] or raw_returns(o) is None):
            selected.append((row,None));continue
        if o["entry_ts"]<=last_exit:
            continue
        selected.append((row,o));last_exit=o["exit_ts"]
    return selected


def evolution_variants(parent_ids):
    """Preregister combinations of positive training parents, not holdout winners."""
    variants=[]
    parents=list(dict.fromkeys(parent_ids))
    if not parents:return variants
    anchor=parents[0]
    for partner in parents[1:]:
        for op in ("both_long","either_long"):
            spec={"parent":anchor,"partner":partner,"operator":op,"version":"FUSION_EVOLUTION_V1"}
            variants.append({**spec,"id":digest(spec)})
    return variants


def evolution_measure(spec,windows,cost):
    values=[];active=0
    for r,o in windows:
        if not o:continue
        raw=raw_returns(o)
        if raw is None:continue
        a,b=(decision(r,RULES[spec[k]]) for k in ("parent","partner"))
        if MISSING in (a,b):continue
        if spec["operator"]=="both_long":long=a==b==LONG
        elif spec["operator"]=="either_long":long=LONG in (a,b)
        else:raise ValueError("unregistered fusion evolution operator")
        asset,cash=raw
        values.append(asset-cost/10000-cash if long else 0.)
        active+=int(long)
    return {"n":len(values),"active":active,"mean_excess":mean(values) if values else None}


def cohort_digest(pairs):
    """Bind the exact first-seen observations AND settled marks, including missing marks."""
    return digest([[row, outcome] for row,outcome in pairs])


def planned_trial_count(completed):
    """Count all completed catalogue searches, including nonpositive prior blocks.
    Counts are a conservative local track budget, not distinct independent trials.
    """
    count=0
    for receipt in completed:
        lock=receipt.get("training_lock") or {}
        offset=lock.get("train_offset")
        if type(offset) is not int or offset<0 or offset%MIN_TRAIN:
            raise ValueError("Completed training trial count unavailable")
        count+=len(CATALOGUE)*(offset//MIN_TRAIN+1)
    return count


def evaluate_track(rows,outcomes,lock=None,qs=None,now=None,*,prior_trial_count=0):
    if type(prior_trial_count) is not int or prior_trial_count<0:
        raise ValueError("Invalid prior trial count")
    now=now or datetime.now(timezone.utc)
    pairs=aligned(rows,outcomes)
    # Only the matured chronological prefix is eligible. A still-open
    # observation cannot be silently skipped to choose from later winners.
    settled=[]
    for r,o in pairs:
        if r["id"] not in outcomes:break
        settled.append((r,o))
    report={"scheduled":len(rows),"overlapping_windows_excluded":len(rows)-len(pairs),"settled_nonoverlap":len(settled),"priced":sum(o is not None for _,o in settled),
            "registered_methods":len(CATALOGUE),"status":"FORWARD_PENDING",
            "candidate":None,"paper_approved":False,"live_allowed":False}
    if len(settled)<MIN_TRAIN:return report,lock
    if lock is None:
        # A data-poor block is not permanent failure. Try successive disjoint
        # training cohorts; each remains explicitly counted.
        scores=[];offset=0
        for offset in range(0,len(settled)-MIN_TRAIN+1,MIN_TRAIN):
            train=settled[offset:offset+MIN_TRAIN]
            scores=[];priced_train=sum(o is not None for _,o in train);measured=0;matched=0
            for rule in CATALOGUE:
                if rule[0].startswith("baseline:"):continue
                vals=[returns(rule,r,o,20) for r,o in train if o]
                vals=[x for x in vals if x is not None]
                if vals:measured+=1
                # A candidate can be promoted to a locked holdout only if it
                # shares the same priced training windows as every eligible
                # contender. Partial methods remain shadow-observed.
                if len(vals)==priced_train and len(vals)>=math.ceil(MIN_TRAIN*MIN_COVERAGE):
                    matched+=1
                    avg=mean(x[1] for x in vals)
                    if avg>0:scores.append((avg,rule[0]))
            report["training_computable_methods"]=measured
            report["training_same_window_methods"]=matched
            if scores:break
        report["training_blocks_without_candidate"]=offset//MIN_TRAIN if scores else (len(settled)//MIN_TRAIN)
        if not scores:
            report["status"]="TRAINING_DATA_OR_EDGE_INSUFFICIENT";return report,None
        scores.sort(key=lambda x:(-x[0],x[1]))
        lock={"version":VERSION,"rule":scores[0][1],"train_ids":[r["id"] for r,_ in train],
              "train_offset":offset,"train_evidence_sha256":cohort_digest(train),"train_scores":len(scores),"train_same_window_methods":matched,"train_computable_methods":measured,"train_mean_excess":scores[0][0],
              "locked_at":int(now.timestamp()),"trial_count":prior_trial_count+len(CATALOGUE)*(offset//MIN_TRAIN+1),
              "trial_count_scope":"LOCAL_TRACK_ALL_CATALOGUE_SEARCH_BLOCKS_V1","prior_trial_count":prior_trial_count,
              "cohort_ids":[x[1] for x in scores[:16]],"lock_sha":None}
        # Separate experimental children, locked before any future holdout.
        # Original rule, catalogue and independent statistical gate unchanged.
        lock["evolution"]=[{**v,"development":evolution_measure(v,train,20)}
                           for v in evolution_variants(lock["cohort_ids"])]
        lock["lock_sha"]=digest({k:v for k,v in lock.items() if k!="lock_sha"})
    elif lock.get("lock_sha")!=digest({k:v for k,v in lock.items() if k!="lock_sha"}):
        raise ValueError("Invalid training lock")
    offset=lock["train_offset"]
    train=settled[offset:offset+MIN_TRAIN]
    if lock["version"]!=VERSION or lock["train_ids"]!=[r["id"] for r,_ in train]:
        raise ValueError("Training cohort changed")
    frozen=lock.get("train_evidence_sha256")
    if frozen is not None and frozen!=cohort_digest(train):
        raise ValueError("Frozen training evidence changed")
    report["training_evidence_integrity"]="MATCHED_FROZEN_CONTENT" if frozen is not None else "LEGACY_IDS_ONLY_NOT_CONTENT_ATTESTED"
    effective_trials=max(lock["trial_count"],prior_trial_count+len(CATALOGUE)*(offset//MIN_TRAIN+1))
    report["selection_trial_budget"]={"planned":effective_trials,"prior_completed_blocks":prior_trial_count,
        "scope":"LOCAL_TRACK_ALL_CATALOGUE_SEARCH_BLOCKS","cross_track_multiplicity_complete":False,
        "legacy_reconstructed_budget":lock.get("trial_count_scope")!="LOCAL_TRACK_ALL_CATALOGUE_SEARCH_BLOCKS_V1"}
    rule=RULES[lock["rule"]]
    report["candidate"]=rule[0];report["training_lock"]=lock
    hold=[(r,o) for r,o in settled[offset+MIN_TRAIN:] if r["observed_ts"]>lock["locked_at"]][:MIN_TEST]
    report["holdout_windows"]=len(hold)
    report["holdout_evidence_sha256"]=cohort_digest(hold) if len(hold)==MIN_TEST else None
    report["independent_registration_time_attested"]=False
    if "evolution" in lock:
        children=lock["evolution"]
        report["positive_evolution"]={"status":"FORWARD_PENDING" if len(hold)<MIN_TEST else "MEASURED_RESEARCH_ONLY",
            "registered":len(children),"lock_sha":lock["lock_sha"],"research_only":True,
            "trade_authorized":False,"shared_parent_holdout":True,
            "results":{v["id"]:{"definition":v,"cost_stress":{str(c):evolution_measure(v,hold,c) for c in COSTS}}
                       for v in children} if len(hold)>=MIN_TEST else {}}
    if len(hold)<MIN_TEST:return report,lock
    controls={};stress={}
    for cost in COSTS:
        v=[returns(rule,r,o,cost) for r,o in hold if o]
        v=[x for x in v if x is not None]
        stress[str(cost)]={"n":len(v),"mean_excess":mean(x[1] for x in v) if v else None}
    for control in CONTROL_IDS:
        actual=[];base=[];delta=[]
        for r,o in hold:
            if o:
                a,b=returns(rule,r,o,20),returns(RULES[control],r,o,20)
                if a is not None and b is not None:
                    actual.append(a[0]);base.append(b[0]);delta.append(a[1]-b[1])
        ci=block_ci(delta) if len(delta)>1 else None
        controls[control]={"n":len(delta),"coverage":len(delta)/MIN_TEST,"mean_delta":mean(delta) if delta else None,
                            "ci95":ci,"candidate_risk":risk_path(actual) if actual else None,"baseline_risk":risk_path(base) if base else None}
    cash=controls["baseline:cash"]
    risk=cash["candidate_risk"]
    full=controls["baseline:always_asset"]
    recovery_budget=max(2,min(6,(full["baseline_risk"] or {}).get("longest_recovery_or_open_periods",0)+1))
    checks={"coverage":cash["coverage"]>=MIN_COVERAGE,
            "positive_40bps":(stress["40"]["mean_excess"] or 0)>0,
            "cash_ci_positive":bool(cash["ci95"] and cash["ci95"][0]>0),
            "beats_available_controls":all(x["ci95"] and x["ci95"][0]>0
                                          for key,x in controls.items() if key!=rule[0] and key!="baseline:cash" and x["coverage"]>=MIN_COVERAGE)
                                          and full["coverage"]>=MIN_COVERAGE,
            "no_ruin_observed":bool(risk and not risk["ruin_observed"]),
            "recoverable":bool(risk and cash["coverage"]>=MIN_COVERAGE and full["baseline_risk"] and risk["unrecovered_periods"]<=recovery_budget and risk["longest_recovery_or_open_periods"]<=recovery_budget)}
    # Independent PBO and DSR only on a complete aligned return panel; not
    # approximate placeholders. Restricted cohort declared, all trials for DSR.
    receipt={"status":"INSUFFICIENT_ALIGNED_PANEL","official_accept":False}
    cohort=list(dict.fromkeys([rule[0],*CONTROL_IDS,*lock["cohort_ids"]]))
    panel=[];actual_panel=[];train_count=0;valid_ids=[]
    # Remove columns without full coverage on frozen training AND holdout.
    complete=train+hold
    columns=[k for k in cohort if all(returns(RULES[k],r,o,20) is not None for r,o in complete if o)]
    # For missing marks no complete panel. Do not invent 0.
    if rule[0] in columns and len(columns)>=2 and qs is not None:
        for i,(r,o) in enumerate(complete):
            if o:
                vals=[returns(RULES[k],r,o,20) for k in columns]
                panel.append([v[1] for v in vals]);actual_panel.append([v[0] for v in vals]);valid_ids.append(r["id"])
                train_count+=int(i<MIN_TRAIN)
        ix=columns.index(rule[0])
        if train_count>=math.ceil(.8*MIN_TRAIN) and len(panel)-train_count>=20:
            blocks=6 if len(panel)>=48 else 4
            pbo_result=qs["pbo"](panel,blocks=blocks)
            dsr=qs["dsr"](panel,ix,train_count,trial_count=effective_trials)
            robustness=qs["review"](actual_panel[train_count:],ix,digest(valid_ids),draws=128)
            receipt={"status":"REPRODUCED_RESEARCH_DIAGNOSTIC","source_sha":qs["sha"],"cohort":columns,
                     "trial_count":effective_trials,"trial_count_scope":"LOCAL_TRACK_ALL_CATALOGUE_SEARCH_BLOCKS","panel_sha":digest(panel),"pbo":pbo_result,"dsr":dsr,
                     "blocks":blocks,"window_unit":rows[0]["horizon"],"aligned_training":train_count,"aligned_holdout":len(panel)-train_count,
                     "path_diagnostic":robustness,"official_accept":False}
    checks["independent_statistical_review"]=bool(receipt.get("dsr") is not None and receipt["dsr"]>=.95
        and receipt.get("pbo") and receipt["pbo"].get("pbo",1)<=.5
        and receipt.get("path_diagnostic",{}).get("blocks") and all(b["simulated_ruin_fraction"]==0 for b in receipt["path_diagnostic"]["blocks"]))
    # Calibrated probability estimate only from actual train/holdout directional outcomes.
    def hits(windows):
        outcomes=[]
        for r,o in windows:
            if not o:continue
            s=decision(r,rule)
            rr=raw_returns(o)
            if s==LONG and rr:outcomes.append(rr[0]>rr[1]+.002)
        return outcomes
    train_hits=hits(train);test_hits=hits(hold)
    probability=(sum(train_hits)+1)/(len(train_hits)+2) if len(train_hits)>=10 else None
    calibration={"train_n":len(train_hits),"holdout_n":len(test_hits),"beta_smoothed_train_probability":probability,
                 "holdout_brier":mean((probability-int(x))**2 for x in test_hits) if probability is not None and test_hits else None}
    # Publish every registered variant's read-only paired result; it may not
    # change the locked choice. Unavailable rules remain explicit.
    shadow={}
    for candidate in CATALOGUE:
        a=[returns(candidate,r,o,20) for r,o in hold if o]
        a=[x for x in a if x is not None]
        if a:shadow[candidate[0]]=[len(a),round(mean(x[1] for x in a),8)]
    report.update({"unavailable_comparisons":[k for k,v in controls.items() if v["coverage"]<MIN_COVERAGE],"last_holdout_observed_ts":hold[-1][0]["observed_ts"],"shadow_methods":{"format":["n","mean_excess_20bps"],"results":shadow,"unavailable":len(CATALOGUE)-len(shadow)},
                   "status":"REVIEW_REQUIRED" if all(checks.values()) else "HOLDOUT_NOT_VALIDATED",
                   "controls":controls,"stress":stress,"risk":risk,"recovery_budget_periods":recovery_budget,"checks":checks,"superlab":receipt,"calibration":calibration})
    return report,lock


def normal_cost_followthrough(receipt, first_after, decisions, outcomes):
    """Reuse the ordinary frozen first-seen mark; 40 bp is never a route gate."""
    method=receipt.get("candidate")
    if method not in RULES:
        return None
    normal=receipt.get("stress",{}).get("20",{})
    normal_mean=normal.get("mean_excess")
    if (not isinstance(normal_mean,(int,float)) or isinstance(normal_mean,bool)
            or not math.isfinite(normal_mean) or normal_mean<=0 or not normal.get("n")):
        return None
    stress=receipt.get("stress",{}).get("40",{}).get("mean_excess")
    review=receipt.get("superlab",{})
    independently_verified=(receipt.get("checks",{}).get("independent_statistical_review") is True
                            and review.get("status")=="REPRODUCED_RESEARCH_DIAGNOSTIC"
                            and method in review.get("cohort",())
                            and bool(review.get("panel_sha")) and bool(review.get("source_sha")))
    result={"method":method,"normal_cost_bps":20,"normal_mean_net_excess":normal_mean,
            "stress_cost_bps":40,"stress_mean_net_excess":stress,
            "independent_review_passed":independently_verified,
            "paper_approved":False,"live_allowed":False,"research_only":True,
            "status":"INDEPENDENT_REVIEW_PENDING"}
    if not independently_verified:
        return result
    future=next((r for r in sorted(decisions,key=lambda r:r["observed_ts"])
                 if r["observed_ts"]>first_after and decision(r,RULES[method])!=MISSING),None)
    result["status"]="WAITING_NEW_FIRST_SEEN_DECISION"
    if future:
        result.update(status="FIRST_SEEN_DECISION_REUSED",decision_id=future["id"],
                      observed_ts=future["observed_ts"],
                      outcome_status=outcomes.get(future["id"],{}).get("status","PENDING"))
    return result


def evaluate(root=Path("state"),qs=None,now=None):
    decision_rows=read(root/"fusion_decisions.jsonl")
    outcomes={r["id"]:r for r in read(root/"fusion_outcomes.jsonl")}
    lockpath=root/"fusion_locks.json"
    locks=json.loads(lockpath.read_text()) if lockpath.exists() else {}
    tracks=defaultdict(list)
    for row in decision_rows:
        if row.get("version")==VERSION and row.get("schema")==SCHEMA:
            tracks[row["asset"]+"/"+row["horizon"]].append(row)
    result=[]
    for track,rows in sorted(tracks.items()):
        state=locks.get(track,{"current":None,"start_after":-1,"completed":[]})
        active=[r for r in rows if r["observed_ts"]>state["start_after"]]
        report,lock=evaluate_track(active,outcomes,state["current"],qs,now,
                                   prior_trial_count=planned_trial_count(state["completed"]))
        if lock:state["current"]=lock
        report["completed_trials"]=len(state["completed"])
        if report["status"] in ("HOLDOUT_NOT_VALIDATED","REVIEW_REQUIRED"):
            # Preserve the frozen result once. Failed candidates do not
            # consume more windows; a new cohort can produce a new candidate.
            receipt={k:v for k,v in report.items() if k not in ("shadow_methods",)}
            state["completed"].append(receipt)
            trialpath=root/"fusion_trials.jsonl"
            if not any(x.get("lock_sha")==lock["lock_sha"] for x in read(trialpath)):
                append(trialpath,[{"track":track,"lock_sha":lock["lock_sha"],"version":VERSION,
                                   "status":report["status"],"shadow_methods":report["shadow_methods"],
                                   "train_ids":lock["train_ids"],"train_evidence_sha256":lock.get("train_evidence_sha256"),
                                   "holdout_evidence_sha256":report["holdout_evidence_sha256"],"last_holdout_observed_ts":report["last_holdout_observed_ts"]}])
            state["start_after"]=max(report["last_holdout_observed_ts"],int((now or datetime.now(timezone.utc)).timestamp()))
            state["current"]=None
        if state["current"] or state["completed"]:locks[track]=state
        report["completed_trials"]=len(state["completed"])
        if state["completed"]:
            report["previous_completed"]={k:state["completed"][-1].get(k) for k in ("candidate","status","checks","stress","risk","superlab","last_holdout_observed_ts")}
        if state["completed"]:
            followthrough=normal_cost_followthrough(state["completed"][-1],state["start_after"],rows,outcomes)
            if followthrough is not None:
                report["normal_cost_followthrough"]=followthrough
        result.append({"track":track,**report})
    if locks:
        tmp=lockpath.with_suffix(".tmp");tmp.write_text(json.dumps(locks,sort_keys=True,allow_nan=False));tmp.replace(lockpath)
    return {"version":VERSION,"registered_methods":len(CATALOGUE),"tracks":result,"decision_count":len(decision_rows),
            "outcome_count":len(outcomes),"paper_approved":False,"live_allowed":False}
