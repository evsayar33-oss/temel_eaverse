"""Completed-session price x distinct source-native daily flow transforms."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import json,re
from fusion import digest, fresh, num, sign
from fusion_cross import decide
from fusion_coverage import CoverageLane,run,atomic

ROOT=Path("state/coverage_daily_session_flow_v1")
REPORT=Path("COVERAGE_DAILY_SESSION_FLOW.md")
# Use the encoder's existing slots only as an internal transport. This
# catalogue identifies new raw-USD daily formulas, never the old AUM z-score.
FIELDS=(
    ("signed_z","signed_raw_z",1.5),
    ("ewma_z","ewma_raw_z",1.5),
    ("acceleration","acceleration_raw_robust_z",1.5),
    ("persistence","five_session_persistence",.6),
    ("directional_pressure","twenty_session_pressure_pct",20),
    ("flow_aum","daily_flow_aum_pct",.1),
    ("cross_rank","same_date_z_rank_signed",.6),
)
CATALOG=tuple((f"completed_session_etfiq_daily:{metric}:{op}"+(":reverse" if reverse else ""),
               ("price_momentum",slot),"variants:"+op,reverse)
              for slot,metric,_ in FIELDS for op in ("confirm","opposed") for reverse in (False,True))
LANE=CoverageLane("CAPITAL_COMPLETED_SESSION_ETFIQ_DAILY_V1",CATALOG,decide,ROOT.as_posix(),
                  "Tam gözlenen seans ETF–SGOV momentumu × GCR ETFIQ gerçek günlük akış dönüşümleri; "
                  "ham USD istatistikleri, 5/20 seans ve aynı tarih yüzdelik sırası. "
                  "Gün içi akış ya da eski normalize z-skoru iddiası yok.",sparse=True)

def valid_context(row,now):
    f=row.get("daily_research_context",{})
    if (row.get("source_status")!="OBSERVED" or f.get("schema")!="ETFIQ_DAILY_FLOW_CONTEXT_V1"
            or f.get("status")!="OBSERVED" or f.get("source")!="ETFIQ"
            or f.get("source_date")!=row.get("flow_asof") or not fresh(f.get("source_date"),now,7)
            or not re.fullmatch("[0-9a-f]{64}",str(f.get("source_digest","")))):
        return {}
    return f

def inputs(cells,report,seen,source_seen):
    by={}
    for row in report.get("assets",[]):
        if not isinstance(row,dict) or not isinstance(row.get("symbol"),str):continue
        sym=row["symbol"]
        if sym in by:raise ValueError("Duplicate daily flow symbol")
        by[sym]=valid_context(row,seen)
    adjusted=[];receipts={}
    for cell in cells:
        record=deepcopy(cell.evidence);snap=record["fusion"]
        ctx=by.get(cell.asset,{}) if cell.horizon in ("4S","1G") and cell.asset!="SGOV" else {}
        if not source_seen:ctx={}
        for slot,metric,bound in FIELDS:
            v=ctx.get(metric)
            if metric=="same_date_z_rank_signed" and (type(ctx.get("same_date_rank_count")) is not int or ctx["same_date_rank_count"]<4):
                v=None
            snap["variants"][slot]=sign(v) if num(v) and abs(v)>=bound else 0 if num(v) else None
        snap["evidence"]["native_daily_flow_context"]={"publication_observed_at":source_seen,"source":ctx}
        if cell.asset!="SGOV" and cell.horizon in ("4S","1G"):
            receipts[cell.asset+"/"+cell.horizon]={"source":ctx,"price_reference":snap["evidence"].get("completed_session_sgov_excess")}
        adjusted.append(replace(cell,evidence=record))
    return adjusted,receipts

def observe(cells,report,source_seen,now,source_sha,tier_sha,engine_sha,price_reader):
    adjusted,refs=inputs(cells,report,now,source_seen)
    folder=ROOT/"receipts";folder.mkdir(parents=True,exist_ok=True)
    receipt={"schema":LANE.schema,"observed_at":now.isoformat(),"source_sha":source_sha,
             "engine_sha":engine_sha,"daily_source_seen":source_seen,"receipts":refs}
    path=folder/(digest(receipt)+".json")
    if not path.exists():
        with path.open("x",encoding="utf-8") as f:json.dump(receipt,f,allow_nan=False)
    tracks=run(adjusted,now,source_sha,tier_sha,engine_sha,root=ROOT,report_path=REPORT,
               price_reader=price_reader,lane=LANE)
    scoped=[v for v in tracks if v["track"].split("/")[0]!="SGOV" and v["track"].split("/")[1] in ("4S","1G")]
    totals={k:sum(r[k] for r in scoped) for k in ("registered","available_now","missing_now","pending","tested","priced_method_windows")}
    lines=["# Ayrı günlük akış ve tamamlanmış ETF seansı araştırması","",LANE.note,"",
           "| Varlık/vade | Yöntem | Hesaplanabilir | Eksik | Bekleyen | Fiyatlı |","|---|---:|---:|---:|---:|---:|"]
    for r in scoped:lines.append("| "+" | ".join(str(r[k]) for k in ("track","registered","available_now","missing_now","pending","tested"))+" |")
    lines.append("| Toplam | "+" | ".join(str(totals[k]) for k in ("registered","available_now","missing_now","pending","tested"))+" |")
    atomic(REPORT,"\n".join(lines)+"\n")
    return {"schema":LANE.schema,"available_inputs":sum(bool(r["source"] and r["price_reference"]) for r in refs.values()),
            "method_cells":totals,"receipt":path.as_posix(),"research_only":True,"paper_approved":False,"live_allowed":False}
