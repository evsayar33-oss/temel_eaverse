"""Direct ETF hourly-open momentum x fundamental research, independent of Tier1.

Use the actual ETF identity, never an index/futures/crypto substitute. Native
values are inserted only into copied snapshots for this distinct frozen lane.
"""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timezone
from math import isfinite
from pathlib import Path
from zoneinfo import ZoneInfo
import json

from config import ASSETS
from fusion import digest
from fusion_cross import CROSS, decide
from fusion_coverage import CoverageLane, run, atomic

ROOT = Path("state/coverage_native_etf_v1")
REPORT = Path("COVERAGE_NATIVE_ETF.md")
HOURS = {"4S":4,"1G":24}
STALE_SECONDS = 90*60
NY = ZoneInfo("America/New_York")
# The underlying encoder's price_momentum slot is private to this lane; the
# catalogue ID and evidence record describe the actual native price definition.
CATALOG = tuple((name.replace("cross:price_momentum:", "native_etf_open_return:",1), group, policy, reverse)
                for name,group,policy,reverse in CROSS.catalogue if group[0]=="price_momentum")
LANE = CoverageLane("CAPITAL_NATIVE_ETF_OPEN_MOMENTUM_V1",CATALOG,decide,ROOT.as_posix(),
                    "Doğrudan ETF saatlik açılış fiyatları: tam 4/24 saat fark, güncel fiyat; "
                    "teknik kaynak Tier1 yerine yazılmaz. Temel faktörlerle ayrı ileri araştırma. "
                    "Diğer vadeler bu kataloğun kapsamı dışındadır.",sparse=True)


RELATIVE_ROOT=Path("state/coverage_native_etf_relative_v1")
RELATIVE_REPORT=Path("COVERAGE_NATIVE_ETF_RELATIVE.md")
RELATIVE_CATALOG=tuple((name.replace("native_etf_open_return:", "native_etf_sgov_excess:",1),group,policy,reverse)
                       for name,group,policy,reverse in CATALOG)
RELATIVE_LANE=CoverageLane("CAPITAL_NATIVE_ETF_SGOV_EXCESS_V1",RELATIVE_CATALOG,decide,RELATIVE_ROOT.as_posix(),
                           "Aynı saatlerde ETF eksi SGOV açılış getirisi; bağımsız temel faktör ve göreli momentum araştırması.",
                           sparse=True)


def signal(rows, hours, observed, cutoff):
    valid={}
    for ts,price in rows:
        if type(ts) is not int or type(price) not in (int,float) or not isfinite(price) or price<=0:
            continue
        if ts>cutoff:
            continue
        # The Yahoo chart may append a last-trade/closing quote outside the
        # hourly bar-opening grid. US ETF regular-session starts are :30 ET.
        # Neither the closing quote nor a pre/post-market print is a bar open.
        local=datetime.fromtimestamp(ts,NY)
        if local.weekday()>=5 or not (9<=local.hour<=15 and local.minute==30 and local.second==0):
            continue
        if ts in valid:
            return None
        valid[ts]=float(price)
    latest=max(valid,default=None)
    if latest is None or not 0<=observed-latest<=STALE_SECONDS:
        return None
    prior=latest-hours*3600
    if prior not in valid:
        return None
    change=valid[latest]/valid[prior]-1
    return {"source":"YAHOO_EXACT_ETF_HOURLY_OPEN","hours":hours,"prior_ts":prior,
            "latest_ts":latest,"prior_open":valid[prior],"latest_open":valid[latest],
            "return":change,"side":int(change>0)-int(change<0)}


def collect(cells, cutoff, price_reader, clock=lambda:datetime.now(timezone.utc)):
    epoch=int(cutoff.timestamp())
    def load(asset):
        try:return asset.symbol,price_reader(asset.symbol,epoch-4*86400,epoch,"1h")
        except Exception:return asset.symbol,[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=dict(pool.map(load,ASSETS))
    seen=clock()
    if seen.tzinfo is None or seen<cutoff:
        raise ValueError("Invalid native observation clock")
    seen_epoch=int(seen.timestamp())
    receipts={}
    adjusted=[]
    for cell in cells:
        record=deepcopy(cell.evidence)
        snap=record["fusion"]
        hours=HOURS.get(cell.horizon)
        native=signal(rows.get(cell.asset,[]),hours,seen_epoch,epoch) if hours else None
        snap["variants"]["price_momentum"]=native["side"] if native else None
        snap["evidence"]["native_etf_open_return"]=native
        if hours:
            receipts[cell.asset+"/"+cell.horizon]=native
        adjusted.append(replace(cell,evidence=record))
    return adjusted,seen,receipts


def relative_cells(cells, receipts):
    """No alignment by nearest timestamp; missing SGOV remains missing."""
    adjusted=[];relative={}
    for cell in cells:
        record=deepcopy(cell.evidence);snap=record["fusion"]
        key=cell.asset+"/"+cell.horizon
        a=receipts.get(key);b=receipts.get("SGOV/"+cell.horizon)
        mark=None
        if a and b and cell.asset!="SGOV" and all(a[k]==b[k] for k in ("prior_ts","latest_ts","hours")):
            change=a["return"]-b["return"]
            mark={"asset":a,"benchmark":b,"excess":change,"side":int(change>0)-int(change<0)}
        snap["variants"]["price_momentum"]=mark["side"] if mark else None
        snap["evidence"]["native_etf_sgov_excess"]=mark
        if cell.horizon in HOURS:relative[key]=mark
        adjusted.append(replace(cell,evidence=record))
    return adjusted,relative


def scoped_report(tracks, lane=LANE, root=ROOT):
    scoped=[r for r in tracks if r["track"].split("/",1)[1] in HOURS
            and (lane is not RELATIVE_LANE or not r["track"].startswith("SGOV/"))]
    fields=("registered","available_now","missing_now","pending","tested","priced_method_windows")
    totals={key:sum(r[key] for r in scoped) for key in fields}
    lines=["# Doğrudan ETF araştırma kapsamı","",lane.note,"",
           ("Yalnız SGOV dışındaki 22 kısa vade hücresi sayılır." if lane is RELATIVE_LANE else "Yalnız 24 kısa vade hücresi sayılır; ortak defterin diğer 48 boş hücresi kapsam dışıdır."),
           "SGOV nakit kontrolüdür. Sonuçlar işlem onayı değildir.","",
           "| Hücre | Yöntem | Hesaplanabilir | Eksik | Bekleyen | Fiyatlı yöntem | Fiyatlı pencere |",
           "|---|---:|---:|---:|---:|---:|---:|"]
    for row in scoped:
        lines.append("| "+" | ".join(str(row[k]) for k in ("track",)+fields)+" |")
    lines.append("| Toplam | "+" | ".join(str(totals[k]) for k in fields)+" |")
    lines.append("\n[Kanıt defteri]("+root.as_posix()+"/report.json).")
    return totals,"\n".join(lines)+"\n"


def observe(cells, cutoff, source_sha, tier_sha, engine_sha, price_reader):
    adjusted,seen,receipts=collect(cells,cutoff,price_reader)
    ROOT.mkdir(parents=True,exist_ok=True)
    records=ROOT/"receipts"
    records.mkdir(exist_ok=True)
    data={"schema":LANE.schema,"observed_at":seen.isoformat(),"source_sha":source_sha,
          "engine_sha":engine_sha,"receipts":receipts}
    # Immutable receipt contains the exact raw pair used to construct the sign.
    path=records/(digest(data)+".json")
    if not path.exists():
        with path.open("x",encoding="utf-8") as f:json.dump(data,f,allow_nan=False)
    tracks=run(adjusted,seen,source_sha,tier_sha,engine_sha,root=ROOT,report_path=REPORT,
               price_reader=price_reader,lane=LANE)
    totals,report=scoped_report(tracks)
    atomic(REPORT,report)
    relative_adjusted,relative=relative_cells(adjusted,receipts)
    relative_records=RELATIVE_ROOT/"receipts";relative_records.mkdir(parents=True,exist_ok=True)
    relative_data={"schema":RELATIVE_LANE.schema,"observed_at":seen.isoformat(),"source_sha":source_sha,
                   "engine_sha":engine_sha,"native_receipt":path.as_posix(),"receipts":relative}
    relative_path=relative_records/(digest(relative_data)+".json")
    if not relative_path.exists():
        with relative_path.open("x",encoding="utf-8") as f:json.dump(relative_data,f,allow_nan=False)
    relative_tracks=run(relative_adjusted,seen,source_sha,tier_sha,engine_sha,root=RELATIVE_ROOT,
                        report_path=RELATIVE_REPORT,price_reader=price_reader,lane=RELATIVE_LANE)
    rel_totals,rel_report=scoped_report(relative_tracks,RELATIVE_LANE,RELATIVE_ROOT)
    atomic(RELATIVE_REPORT,rel_report)
    return {"schema":LANE.schema,"relative_v1":{"schema":RELATIVE_LANE.schema,"receipt":relative_path.as_posix(),
            "available":sum(v is not None for v in relative.values()),"method_cells":rel_totals,
            "research_only":True},"status":"OBSERVED" if any(v is not None for v in receipts.values()) else "NO_FRESH_NATIVE_REFERENCE",
            "receipt":path.as_posix(),
            "observed_at":seen.isoformat(),"native_available":sum(v is not None for v in receipts.values()),
            "native_expected":len(receipts),"catalogue_per_cell":len(CATALOG),
            "research_only":True,"paper_approved":False,"live_allowed":False,
            "method_cells":totals}
