"""Independent local fusion tests of public GCR publisher-agreement designs.

No peer results, positions, promotion, or executable code are imported. The
raw, clock-checked source snapshot is reinterpreted with a frozen local
catalogue and the existing prospective ETF/SGOV coverage engine.
"""
from copy import deepcopy
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import json,re

from fusion import digest,fresh,num,sign,stamp
from fusion_cross import decide
from fusion_coverage import CoverageLane,run,atomic

ROOT=Path("state/coverage_publisher_agreement_v1")
REPORT=Path("COVERAGE_PUBLISHER_AGREEMENT.md")
NY=ZoneInfo("America/New_York")
AGG="ETFIQ_HISTORY"
ISSUERS=("ISHARES_HISTORY","STATE_STREET_HISTORY","SPDR_GOLD_HISTORY","USCF_CREATION")
FIELDS=(("directional_pressure","daily_direction"),("signed_z","weekly_direction"),
        ("robust_z","weekly_raw_robust"),("ewma_z","weekly_raw_ewma"),
        ("persistence","weekly_raw_persistence_rank"))
CATALOG=tuple((f"gcr_publisher_agreement_v1:{metric}:{op}"+(":reverse" if reverse else ""),
               ("price_momentum",slot),"variants:"+op,reverse)
              for slot,metric in FIELDS for op in ("confirm","opposed") for reverse in (False,True))
LANE=CoverageLane("CAPITAL_GCR_PUBLISHER_AGREEMENT_V1",CATALOG,decide,ROOT.as_posix(),
    "GCR kaynak uyumu × tamamlanmış ETF/SGOV seansı; yerel ileri araştırma. "
    "Aynı upstream kaynağının bağımsızlığı kanıtlanmış değildir; geçmiş başarı veya işlem onayı aktarılmaz.",sparse=True)

def agree(a,b):
    if a is None or b is None:return None
    return a if a==b else 0

def robust(raw,z):
    if not num(raw) or not num(z):return None
    return sign(raw) if abs(z)>=1.5 and z*raw>0 else 0

def persistence(raw,rank,p):
    if not all(num(x) for x in (raw,rank,p)):return None
    return sign(raw) if rank>=75 and p>=.65 else 0

def factors(report,symbol,source_seen,cutoff):
    pub,seen=stamp(report.get("seen_at")),stamp(source_seen)
    if pub is None or seen is None or not pub<=seen<=cutoff or not 0<=(cutoff-pub).total_seconds()<=7*86400:return {}
    candidates=report.get("continuity",{}).get("assets",{}).get(symbol,{}).get("candidates",[])
    by={}
    for row in candidates:
        if not isinstance(row,dict):continue
        p=row.get("provider")
        if (p not in (AGG,*ISSUERS) or row.get("symbol")!=symbol
                or row.get("status")!="OBSERVED" or row.get("stale") is not False
                or not fresh(row.get("flow_asof"),pub,7)
                or row.get("provenance",{}).get("units")!="USD"):continue
        if p in by:return {}
        by[p]=row
    issuers=[by[p] for p in ISSUERS if p in by]
    if AGG not in by or len(issuers)!=1:return {}
    a,b=by[AGG],issuers[0]
    day=a["flow_asof"]
    if day!=b["flow_asof"]:return {}
    daily=[a.get("daily_flow_usd"),b.get("daily_flow_usd")]
    votes={k:None for _,k in FIELDS}
    votes["daily_direction"]=agree(*(sign(v) for v in daily))
    if votes["daily_direction"] is None:return {}
    h=[v.get("horizons",{}).get("1H",{}) for v in (a,b)]
    x,y=h
    details={}
    if (all(v.get("adaptive_version")=="adaptive-flow-v2.0"
             and re.fullmatch(r"[a-f0-9]{64}",str(v.get("adaptive_source_digest",""))) for v in h)
            and x.get("pressure_start") and x.get("pressure_start")==y.get("pressure_start")
            and x.get("pressure_end")==y.get("pressure_end")==day
            and type(x.get("directional_sessions")) is int and x["directional_sessions"]>0
            and x["directional_sessions"]==y.get("directional_sessions")):
        f=[v.get("adaptive_features",{}) for v in h]
        if all(v.get("source_end")==day for v in f):
            z=[v.get("raw_only_v1",{}) for v in f]
            raw=[v.get("raw") for v in f]
            # Do not use any of the peer's action or outcome labels.
            if all(num(v) for v in raw):
                votes["weekly_direction"]=agree(*(sign(v) for v in raw))
                for label,key in (("weekly_raw_robust","robust"),("weekly_raw_ewma","ewma")):
                    votes[label]=agree(*(robust(v,u.get(key)) for v,u in zip(raw,z,strict=True)))
                votes["weekly_raw_persistence_rank"]=agree(*(persistence(v,u.get("rank"),u.get("persistence")) for v,u in zip(raw,z,strict=True)))
                details={"source_digests":[v["adaptive_source_digest"] for v in h],
                         "start":x["pressure_start"],"end":day,"sessions":x["directional_sessions"],
                         "raw_values_usd_m":raw,"raw_features":z}
    return {"source_repository":"evsayar33-oss/global_capital_radar",
            "source_observed_at":source_seen,"flow_asof":day,"providers":[a["provider"],b["provider"]],
            "daily_flow_usd":daily,"weekly":details,"votes":votes,"independent_upstream_proven":False,
            "research_only":True}

def inputs(cells,report,source_seen,cutoff):
    by={};adjusted=[];receipts={}
    for cell in cells:
        record=deepcopy(cell.evidence);snap=record["fusion"]
        ref=snap["evidence"].get("completed_session_sgov_excess")
        ctx={}
        if cell.horizon in ("4S","1G") and cell.asset!="SGOV" and ref:
            if cell.asset not in by:by[cell.asset]=factors(report,cell.asset,source_seen,cutoff)
            ctx=by[cell.asset]
            if ctx:
                t=ref.get("asset",{}).get("latest_ts")
                if type(t) is not int or datetime.fromtimestamp(t,NY).date().isoformat()!=ctx["flow_asof"]:ctx={}
        for slot,metric in FIELDS:
            snap["variants"][slot]=ctx.get("votes",{}).get(metric)
        # Keep the original cells and all original factor lanes untouched.
        snap["evidence"]["peer_publisher_agreement"]=ctx
        if cell.asset!="SGOV" and cell.horizon in ("4S","1G"):
            receipts[cell.asset+"/"+cell.horizon]={"source":ctx,"price_reference":ref}
        adjusted.append(replace(cell,evidence=record))
    return adjusted,receipts

def observe(cells,report,source_seen,cutoff,now,source_sha,tier_sha,engine_sha,price_reader):
    adjusted,refs=inputs(cells,report,source_seen,cutoff)
    folder=ROOT/"receipts";folder.mkdir(parents=True,exist_ok=True)
    receipt={"schema":LANE.schema,"observed_at":now.isoformat(),"feature_cutoff":cutoff.isoformat(),
             "source_sha":source_sha,"engine_sha":engine_sha,"receipts":refs,
             "imported_peer_outcomes":False,"trade_authorized":False}
    path=folder/(digest(receipt)+".json")
    if not path.exists():
        with path.open("x",encoding="utf-8") as f:json.dump(receipt,f,allow_nan=False)
    tracks=run(adjusted,now,source_sha,tier_sha,engine_sha,root=ROOT,report_path=REPORT,
               price_reader=price_reader,lane=LANE)
    scoped=[r for r in tracks if r["track"].split("/")[1] in ("4S","1G") and not r["track"].startswith("SGOV/")]
    totals={k:sum(r[k] for r in scoped) for k in ("registered","available_now","missing_now","pending","tested","priced_method_windows")}
    lines=["# Bağımsız kaynak uyumu sentezi","",LANE.note,"",
           "Kaynak hipotezleri ayrı yerel ileri defterde; mevcut giriş/çıkış kuralları değişmez.","",
           "| Hücre | Yöntem | Hesaplanabilir | Eksik | Bekleyen | Fiyatlı |","|---|---:|---:|---:|---:|---:|"]
    for row in scoped:lines.append("| "+" | ".join(str(row[k]) for k in ("track","registered","available_now","missing_now","pending","tested"))+" |")
    atomic(REPORT,"\n".join(lines)+"\n")
    return {"schema":LANE.schema,"available_inputs":sum(bool(v["source"] and v["price_reference"]) for v in refs.values()),
            "method_cells":totals,"receipt":path.as_posix(),"research_only":True,
            "paper_approved":False,"live_allowed":False,"imported_peer_outcomes":False}
