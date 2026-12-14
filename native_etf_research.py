"""Direct ETF hourly-open momentum x fundamental research, independent of Tier1.

Use the actual ETF identity, never an index/futures/crypto substitute. Native
values are inserted only into copied snapshots for this distinct frozen lane.
"""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timezone, timedelta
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


SESSION_ROOT=Path("state/coverage_native_etf_session_relative_v1")
SESSION_REPORT=Path("COVERAGE_NATIVE_ETF_SESSION_RELATIVE.md")
SESSION_CATALOG=tuple((name.replace("native_etf_sgov_excess:", "native_etf_completed_session_sgov:",1),group,policy,reverse)
                      for name,group,policy,reverse in RELATIVE_CATALOG)
SESSION_LANE=CoverageLane("CAPITAL_NATIVE_ETF_COMPLETED_SESSION_SGOV_V1",SESSION_CATALOG,decide,SESSION_ROOT.as_posix(),
    "Son tam gözlenen ABD normal seansı: 11:30–15:30 açılış getirisi (4S); iki tam gözlenen seansın "
    "15:30 açılışları (1G). Aynı zaman damgalarında ETF eksi SGOV. Güncel fiyat iddiası yok; "
    "ileri sonuçlar sonraki ortak açılış referansları ve mevcut maliyetlerle ayrı tutulur.",sparse=True)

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


def collect(cells, cutoff, price_reader, clock=lambda:datetime.now(timezone.utc), *, shared_rows=None):
    epoch=int(cutoff.timestamp())
    def load(asset):
        # Preserve the original short-window acquisition when the optional
        # longer historical request is unavailable.
        if shared_rows is not None:
            try:
                extended=price_reader(asset.symbol,epoch-60*86400,epoch,"1h")
                if extended:return asset.symbol,extended
            except Exception:pass
        try:return asset.symbol,price_reader(asset.symbol,epoch-4*86400,epoch,"1h")
        except Exception:return asset.symbol,[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=dict(pool.map(load,ASSETS))
    if shared_rows is not None:
        shared_rows.update(rows)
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
            and (lane not in (RELATIVE_LANE,SESSION_LANE) or not r["track"].startswith("SGOV/"))]
    fields=("registered","available_now","missing_now","pending","tested","priced_method_windows")
    totals={key:sum(r[key] for r in scoped) for key in fields}
    lines=["# Doğrudan ETF araştırma kapsamı","",lane.note,"",
           ("Yalnız SGOV dışındaki 22 kısa vade hücresi sayılır." if lane in (RELATIVE_LANE,SESSION_LANE) else "Yalnız 24 kısa vade hücresi sayılır; ortak defterin diğer 48 boş hücresi kapsam dışıdır."),
           "SGOV nakit kontrolüdür. Sonuçlar işlem onayı değildir.","",
           "| Hücre | Yöntem | Hesaplanabilir | Eksik | Bekleyen | Fiyatlı yöntem | Fiyatlı pencere |",
           "|---|---:|---:|---:|---:|---:|---:|"]
    for row in scoped:
        lines.append("| "+" | ".join(str(row[k]) for k in ("track",)+fields)+" |")
    lines.append("| Toplam | "+" | ".join(str(totals[k]) for k in fields)+" |")
    lines.append("\n[Kanıt defteri]("+root.as_posix()+"/report.json).")
    return totals,"\n".join(lines)+"\n"


def observe(cells, cutoff, source_sha, tier_sha, engine_sha, price_reader, *, daily_context=None, agreement_context=None):
    shared_rows={}
    adjusted,seen,receipts=collect(cells,cutoff,price_reader,shared_rows=shared_rows)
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
    # A separate known-prior-session feature is valid even outside market hours.
    session=observe_session(cells,seen,cutoff,source_sha,tier_sha,engine_sha,price_reader,shared_rows,daily_context=daily_context,agreement_context=agreement_context)
    return {"schema":LANE.schema,"session_relative_v1":session,"relative_v1":{"schema":RELATIVE_LANE.schema,"receipt":relative_path.as_posix(),
            "available":sum(v is not None for v in relative.values()),"method_cells":rel_totals,
            "research_only":True},"status":"OBSERVED" if any(v is not None for v in receipts.values()) else "NO_FRESH_NATIVE_REFERENCE",
            "receipt":path.as_posix(),
            "observed_at":seen.isoformat(),"native_available":sum(v is not None for v in receipts.values()),
            "native_expected":len(receipts),"catalogue_per_cell":len(CATALOG),
            "research_only":True,"paper_approved":False,"live_allowed":False,
            "method_cells":totals}


def session_signal(rows, horizon, cutoff):
    """Completed regular sessions, not an off-hours quote or imputed bar."""
    sessions={};seen=set()
    for ts,price in rows:
        if type(ts) is not int or type(price) not in (int,float) or not isfinite(price) or price<=0 or ts>cutoff:
            continue
        t=datetime.fromtimestamp(ts,NY)
        if t.weekday()>=5 or not (9<=t.hour<=15 and t.minute==30 and t.second==0):
            continue
        # Require the end of the normal session, no later data in features.
        if t.replace(hour=16,minute=0).timestamp()>cutoff:
            continue
        if ts in seen:return None
        seen.add(ts)
        sessions.setdefault(t.date(),{})[t.hour]=(ts,float(price))
    complete=sorted(d for d,session in sessions.items() if set(session)==set(range(9,16)))
    if not complete:return None
    end=complete[-1]
    if any(d>end for d in sessions):return None
    latest,px=sessions[end][15]
    if cutoff-latest>4*86400:return None
    if horizon=="4S":
        prior,old=sessions[end][11]
    elif horizon=="1G":
        if len(complete)<2:return None
        previous=complete[-2]
        if (end-previous).days>4:return None
        # If any more recent partially observed session exists, abstain:
        # cannot silently select two non-adjacent observed complete sessions.
        if any(previous<d<end for d in sessions):return None
        prior,old=sessions[previous][15]
    else:return None
    change=px/old-1
    return dict(source="YAHOO_EXACT_ETF_COMPLETED_SESSION_HOURLY_OPEN",horizon=horizon,
                hours=(latest-prior)/3600,prior_ts=prior,latest_ts=latest,
                prior_open=old,latest_open=px,age_seconds=cutoff-latest,
                return_value=change,side=int(change>0)-int(change<0))


def session_relative(a,b):
    if not a or not b or any(a[k]!=b[k] for k in ("prior_ts","latest_ts","horizon")):
        return None
    delta=a["return_value"]-b["return_value"]
    return {"asset":a,"benchmark":b,"excess":delta,"side":int(delta>0)-int(delta<0)}


def session_inputs(cells,rows,cutoff):
    marks={}
    for asset in ASSETS:
        for horizon in HOURS:
            marks[asset.symbol+"/"+horizon]=session_signal(rows.get(asset.symbol,[]),horizon,cutoff)
    adjusted=[];receipts={}
    for cell in cells:
        key=cell.asset+"/"+cell.horizon
        m=session_relative(marks.get(key),marks.get("SGOV/"+cell.horizon)) if cell.asset!="SGOV" else None
        record=deepcopy(cell.evidence);snap=record["fusion"]
        snap["variants"]["price_momentum"]=m["side"] if m else None
        snap["evidence"]["completed_session_sgov_excess"]=m
        adjusted.append(replace(cell,evidence=record))
        if cell.horizon in HOURS:receipts[key]=m
    return adjusted,receipts


def session_replay(rows,now):
    """Current-vintage prices + *archived* factor codes; not a forward receipt."""
    from fusion_coverage import fresh_state,apply,signals,update_groups,hx
    from fusion_forward import settle_one,SCHEMA,raw_returns
    from fusion import VERSION,FAMILIES,VARIANTS,COSTS
    old=fresh_state(LANE)
    tracks={}
    price_grid={}
    for symbol,items in rows.items():
        valid={}
        for t,p in items:
            if type(t) is not int or type(p) not in (float,int) or not isfinite(p) or p<=0 or t>now:continue
            local=datetime.fromtimestamp(t,NY)
            if local.weekday()>=5 or not (9<=local.hour<=15 and local.minute==30 and local.second==0):continue
            if t in valid:raise ValueError("Duplicate replay source bar")
            valid[t]=p
        price_grid[symbol]=valid
    i=len(FAMILIES)+VARIANTS.index("price_momentum")
    event_count=0
    for path in sorted((ROOT/"events").glob("*.jsonl")):
        for line in path.read_text().splitlines():
            event=json.loads(line)
            apply(old,event,LANE)
            if event["kind"]!="observation" or event["ts"]>now:continue
            event_count+=1
            ts=event["ts"]
            cash=price_grid.get("SGOV",{})
            for key,t in old["tracks"].items():
                asset,horizon=key.split("/")
                if asset=="SGOV" or horizon not in HOURS:continue
                state=tracks.setdefault(key,{"last_exit":0,"marked_windows":0,"available_method_mask":"0",
                                             "groups":[[hx((1<<len(SESSION_CATALOG))-1),0,0,0,0.0]],"windows":[]})
                if ts<state["last_exit"]:continue
                a=session_signal(rows.get(asset,[]),horizon,ts)
                b=session_signal(rows.get("SGOV",[]),horizon,ts)
                rel=session_relative(a,b)
                if rel is None:continue
                code=t["code"][:i]+{-1:"-",0:"0",1:"+"}[rel["side"]]+t["code"][i+1:]
                avail,longs=signals(code,SESSION_LANE)
                if not avail:continue
                row={"id":digest([key,ts,code]),"schema":SCHEMA,"version":VERSION,
                     "asset":asset,"horizon":horizon,"observed_ts":ts}
                mark=settle_one(row,price_grid.get(asset,{}),cash,now)
                if mark is None or raw_returns(mark) is None:continue
                state["groups"]=update_groups(state["groups"],avail,longs,mark)
                state["last_exit"]=mark["exit_ts"]
                state["marked_windows"]+=1
                state["windows"].append({"archived_observation_sha256":digest(event),"factor_code":code,
                                         "reference":rel,"outcome":mark,"methods":hx(avail),"longs":hx(longs&avail)})
                state["available_method_mask"]=hx(int(state["available_method_mask"],16)|avail)
    return {"schema":"CAPITAL_SESSION_RELATIVE_ARCHIVE_REPLAY_V1","historical_replay":True,
            "untouched_oos":False,"research_only":True,"paper_approved":False,"live_allowed":False,
            "source":"current-vintage matched ETF opens and archived factor codes",
            "archive_observation_events":event_count,"catalogue_sha":SESSION_LANE.catalogue_sha,
            "cost_scenarios_bps":list(COSTS),"groups_layout":["method_mask","priced_windows","unpriceable_windows","long_count","gross_excess_sum"],
            "tested_method_cells":sum(int(v["available_method_mask"],16).bit_count() for v in tracks.values()),
            "tracks":tracks}


def observe_session(cells,seen,cutoff,source_sha,tier_sha,engine_sha,price_reader,rows, *, daily_context=None,agreement_context=None):
    adjusted,receipts=session_inputs(cells,rows,int(cutoff.timestamp()))
    folder=SESSION_ROOT/"receipts"
    folder.mkdir(parents=True,exist_ok=True)
    data={"schema":SESSION_LANE.schema,"observed_at":seen.isoformat(),"source_sha":source_sha,
          "engine_sha":engine_sha,"feature_cutoff":cutoff.isoformat(),"receipts":receipts}
    p=folder/(digest(data)+".json")
    if not p.exists():
        with p.open("x",encoding="utf-8") as f:json.dump(data,f,allow_nan=False)
    tracks=run(adjusted,seen,source_sha,tier_sha,engine_sha,root=SESSION_ROOT,report_path=SESSION_REPORT,
               price_reader=price_reader,lane=SESSION_LANE)
    totals,report=scoped_report(tracks,SESSION_LANE,SESSION_ROOT)
    replay=session_replay(rows,int(seen.timestamp()))
    atomic(SESSION_ROOT/"archive_replay.json",json.dumps(replay,separators=(",",":"),allow_nan=False)+"\n")
    atomic(SESSION_REPORT,report+"\nGeçmiş fiyatlı yöntem hücresi (ileri kayıtlar değil): "+str(replay["tested_method_cells"])+"\n")
    daily={}
    if daily_context is not None:
        from daily_session_research import observe as observe_daily
        try:
            data,source_seen=daily_context
            daily=observe_daily(adjusted,data,source_seen,seen,source_sha,tier_sha,engine_sha,price_reader)
        except Exception as exc:
            daily={"status":"UNAVAILABLE","error":type(exc).__name__,"research_only":True}
    agreement={}
    if agreement_context is not None:
        from publisher_agreement_research import observe as observe_agreement
        try:
            data,source_seen=agreement_context
            agreement=observe_agreement(adjusted,data,source_seen,cutoff,seen,source_sha,tier_sha,engine_sha,price_reader)
        except Exception as exc:
            agreement={"status":"UNAVAILABLE","error":type(exc).__name__,"research_only":True}
    return {"schema":SESSION_LANE.schema,"receipt":p.as_posix(),"daily_flow_v1":daily,
            "publisher_agreement_v1":agreement,
            "available":sum(v is not None for v in receipts.values()),"method_cells":totals,
            "historical_tested_method_cells":replay["tested_method_cells"],"research_only":True,
            "paper_approved":False,"live_allowed":False}
