"""Independent local adaptation of GCR publisher-agreement research.

Two publishing channels need not be independent upstream. Their actual daily
USD observations must match the exact completed ETF reference session.
No source PnL, upstream decision, current-day backfill, or trade permission.
"""
from copy import deepcopy
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import json,re
from fusion import digest, fresh, num, sign, stamp, LONG, REDUCE, WAIT, MISSING
from fusion_cross import decide as cross_decide
from fusion_coverage import CoverageLane,run,atomic

ROOT=Path("state/coverage_publisher_agreement_v1")
REPORT=Path("COVERAGE_PUBLISHER_AGREEMENT.md")
NY=ZoneInfo("America/New_York")
ISSUERS=("ISHARES_HISTORY","STATE_STREET_HISTORY","SPDR_GOLD_HISTORY","USCF_CREATION")
AGGREGATOR="ETFIQ_HISTORY"
# The encoder slots are private transport for this independent version.
FIELDS=(("signed_z","publisher_direction_agreement"),
        ("ewma_z","issuer_direction_during_disagreement"),
        ("acceleration","aggregator_direction_during_disagreement"),
        ("persistence","publisher_agreement_within_5pct"))
CATALOG=tuple((f"publisher_agreement_daily:{metric}:{op}"+(":reverse" if reverse else ""),
               ("price_momentum",slot),"variants:"+op,reverse)
              for slot,metric in FIELDS for op in ("confirm","opposed") for reverse in (False,True))

LANE=CoverageLane("CAPITAL_PUBLISHER_AGREEMENT_DAILY_V1",CATALOG,cross_decide,ROOT.as_posix(),
    "GCR'nin aynı tarihli iki yayın kanalı × yerel tamamlanmış ETF–SGOV fiyat referansı. "
    "Bağımsız kaynak zinciri, gün içi fon akışı veya işlem onayı iddiası yok.",sparse=True)

def source_pair(rotation,symbol,session,seen,source_seen):
    publication=stamp(source_seen)
    native=stamp(rotation.get("seen_at"))
    if (publication is None or native is None or publication!=native or
        not 0<=(seen-publication).total_seconds()<=7*86400 or not fresh(session,seen,7)):
        return None
    entry=rotation.get("continuity",{}).get("assets",{}).get(symbol,{})
    by={}
    for c in entry.get("candidates",[]):
        if not isinstance(c,dict):continue
        p=c.get("provider")
        if (p not in (*ISSUERS,AGGREGATOR) or c.get("symbol")!=symbol or c.get("status")!="OBSERVED"
                or c.get("stale") is not False or c.get("flow_asof")!=session
                or not fresh(session,publication,7) or c.get("provenance",{}).get("units")!="USD"
                or not num(c.get("daily_flow_usd"))):continue
        if p in by:return None
        by[p]=c
    agg=by.get(AGGREGATOR)
    issuers=[by[p] for p in ISSUERS if p in by]
    if not agg or len(issuers)!=1:return None
    issuer=issuers[0]
    x,y=agg["daily_flow_usd"],issuer["daily_flow_usd"]
    s1,s2=sign(x),sign(y)
    agree=s1==s2
    distance=2*abs(x-y)/max(abs(x)+abs(y),1e-12)
    return {"source_session":session,"publication_observed_at":publication.isoformat(),
            "providers":[AGGREGATOR,issuer["provider"]],"values_usd":[x,y],
            "source_record_digests":[digest(agg),digest(issuer)],
            "sign_agreement":agree,"symmetric_relative_difference":distance,
            "independent_upstream_proven":False,"upstream_outcomes_imported":False,
            "factors":{"signed_z":s1 if agree else 0,
                       "ewma_z":s2 if not agree else 0,
                       "acceleration":s1 if not agree else 0,
                       "persistence":s1 if agree and distance<=.05 else 0}}

def inputs(cells,rotation,source_seen,now):
    adjusted=[];receipts={}
    for cell in cells:
        rec=deepcopy(cell.evidence);snap=rec["fusion"];pair=None
        mark=snap["evidence"].get("completed_session_sgov_excess")
        if cell.asset!="SGOV" and cell.horizon in ("4S","1G") and isinstance(mark,dict):
            a=mark.get("asset",{});b=mark.get("benchmark",{})
            ts=a.get("latest_ts")
            if (type(ts) is int and ts==b.get("latest_ts") and ts<=int(now.timestamp())
                and a.get("prior_ts")==b.get("prior_ts") and a.get("horizon")==b.get("horizon")==cell.horizon
                and type(mark.get("side")) is int and mark["side"] in (-1,0,1)):
                session=datetime.fromtimestamp(ts,NY).date().isoformat()
                pair=source_pair(rotation,cell.asset,session,now,source_seen)
        for slot,_ in FIELDS:snap["variants"][slot]=pair["factors"][slot] if pair else None
        # The input copy is lane-local. Original signals are never changed.
        snap["variants"]["price_momentum"]=mark["side"] if pair else None
        snap["evidence"]["publisher_agreement_daily_v1"]=pair
        if cell.asset!="SGOV" and cell.horizon in ("4S","1G"):
            receipts[cell.asset+"/"+cell.horizon]={"source":pair,"price_reference":mark}
        adjusted.append(replace(cell,evidence=rec))
    return adjusted,receipts

def observe(cells,rotation,source_seen,now,source_sha,tier_sha,engine_sha,price_reader):
    if not all(isinstance(s,str) and re.fullmatch(r"[a-f0-9]{40}",s) for s in (source_sha,engine_sha)):
        return {"status":"MISSING_PIN","research_only":True}
    adjusted,refs=inputs(cells,rotation,source_seen,now)
    folder=ROOT/"receipts";folder.mkdir(parents=True,exist_ok=True)
    receipt={"schema":LANE.schema,"observed_at":now.isoformat(),"source_sha":source_sha,
             "engine_sha":engine_sha,"receipts":refs,"trade_authorized":False}
    path=folder/(digest(receipt)+".json")
    if not path.exists():
        with path.open("x",encoding="utf-8") as f:json.dump(receipt,f,allow_nan=False)
    tracks=run(adjusted,now,source_sha,tier_sha,engine_sha,root=ROOT,report_path=REPORT,
               price_reader=price_reader,lane=LANE)
    scoped=[v for v in tracks if v["track"].split("/")[0]!="SGOV" and v["track"].split("/")[1] in ("4S","1G")]
    totals={k:sum(r[k] for r in scoped) for k in ("registered","available_now","missing_now","pending","tested","priced_method_windows")}
    return {"schema":LANE.schema,"status":"OBSERVED" if any(v["source"] for v in refs.values()) else "NO_EXACT_SESSION_PAIR",
            "matched_cells":sum(v["source"] is not None for v in refs.values()),
            "method_cells":totals,"receipt":path.as_posix(),"research_only":True,
            "upstream_outcomes_imported":False,"paper_approved":False,"live_allowed":False}
