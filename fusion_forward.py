"""Compact append-only prospective decisions/outcomes, one raw price pair per cell.

Missing data is never imputed; WAIT/REDUCE mean cash, not short trades.
All methods share the exact same price window and transaction cost.
"""
from datetime import datetime, timezone, timedelta
from pathlib import Path
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from calendar import monthrange
import json
import math
import os

from fusion import VERSION, digest, stamp, num, COSTS, CATALOGUE, decision, LONG, MISSING
from forward import _prices
from exit_policy_research import compare as compare_exits, compare_peer

STATE=Path("state")
SCHEMA="CAPITAL_FUSION_FORWARD_V1"
HORIZONS=("4S","1G","1H","1A","3A","1Y")


def add_horizon(ts,horizon):
    dt=datetime.fromtimestamp(ts,timezone.utc)
    if horizon in ("4S","1G","1H"):
        return ts+{"4S":14400,"1G":86400,"1H":604800}[horizon]
    months={"1A":1,"3A":3,"1Y":12}[horizon]
    year,month=divmod(dt.year*12+dt.month-1+months,12)
    return int(dt.replace(year=year,month=month+1,day=min(dt.day,monthrange(year,month+1)[1])).timestamp())


def read(path):
    if not path.exists():return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def append(path,rows):
    if rows:
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("a") as out:
            for r in rows:out.write(json.dumps(r,sort_keys=True,ensure_ascii=False,allow_nan=False)+"\n")
            out.flush();os.fsync(out.fileno())


def register(cells,observed_at, *, root=STATE, source_sha=None, tier_sha=None, engine_sha=None, fixture=False):
    """First ingestion only; each cell/4h bucket has one immutable decision.
    Long maturities register only nonoverlapping scheduled decision windows.
    Source hashes never substitute for actual local observation timestamp.
    """
    now=int(observed_at.timestamp())
    if fixture or not source_sha or len(source_sha)!=40 or not engine_sha or len(engine_sha)!=40:
        return 0
    existing=read(root/"fusion_decisions.jsonl")
    next_slot={}
    for r in existing:
        if r.get("schema")==SCHEMA and r.get("version")==VERSION:
            tr=(r["asset"],r["horizon"])
            next_slot[tr]=max(next_slot.get(tr,0),r["next_slot"])
    out=[]
    for cell in cells:
        if cell.asset=="SGOV":continue # cash benchmark, not a competing asset
        snap=cell.evidence.get("fusion")
        if not snap or snap["version"]!=VERSION:continue
        track=(cell.asset,cell.horizon)
        slot=now//14400*14400 if cell.horizon=="4S" else now//86400*86400
        if slot<next_slot.get(track,0):continue
        # The clock is fixed before settlement, not based on observed returns.
        # Extra cushion keeps sequential scheduled windows independent of market closure.
        due=add_horizon(slot,cell.horizon)
        next_=due
        row={"schema":SCHEMA,"version":VERSION,"asset":cell.asset,"horizon":cell.horizon,
             "observed_ts":now,"next_slot":next_,"source_sha":source_sha,"tier_sha":tier_sha,"engine_sha":engine_sha,
             "families":snap["families"],"variants":snap["variants"],
             "evidence_sha":digest(snap["evidence"])}
        row["id"]=digest(row)
        out.append(row)
        next_slot[track]=next_
    append(root/"fusion_decisions.jsonl",out)
    return len(out)


def settle_one(row,marks,cash,now):
    if row["schema"]!=SCHEMA or row["version"]!=VERSION:return None
    start=row["observed_ts"];h=row["horizon"]
    common=sorted(t for t in marks.keys() & cash.keys() if start<t<=now and all(num(x) and x>0 for x in (marks[t],cash[t])))
    # ETF market opens, not executable fills. For 4h require a same-session
    # contiguous four-hour interval; do not call weekend/overnight a 4h trade.
    entry=next((x for x in common if x-start<=4*86400),None)
    expiry=add_horizon(start,h)+9*86400
    exit_=None
    if entry is not None:
        target=add_horizon(entry,h)
        if h=="4S":
            valid=[t for t in common if t<=start+4*86400 and all(t+i*3600 in marks and t+i*3600 in cash for i in range(5))]
            for e in valid:
                if e+14400<=now and all(num(marks[e+i*3600]) and marks[e+i*3600]>0 and num(cash[e+i*3600]) and cash[e+i*3600]>0 for i in range(5)):
                    entry=e;exit_=e+14400;break
        else:
            exit_=next((t for t in common if target<=t<=target+4*86400),None)
    if entry is None or exit_ is None:
        if now<expiry:return None
        return {"id":row["id"],"schema":SCHEMA,"status":"UNPRICEABLE","observed_ts":start,
                "asset":row["asset"],"horizon":h,"reason":"NO_MATCHED_OPEN_WINDOW"}
    # New settlement receipt only: preserve the original endpoint and decision.
    visible=sorted(t for t in marks.keys() | cash.keys() if entry<=t<=exit_)
    exit_study={"status":"MISSING_OR_SHORT_PATH"}
    if len(visible)>=3 and all(t in marks and t in cash and num(marks[t]) and marks[t]>0 and num(cash[t]) and cash[t]>0 for t in visible):
        if all(b-a<=(3600 if h=="4S" else 5*86400) for a,b in zip(visible,visible[1:])):
            values=[marks[t]/marks[entry]-cash[t]/cash[entry] for t in visible]
            result=compare_exits(values[:-1],values,.002)
            exit_study={"status":"MEASURED_REFERENCE_ONLY","roundtrip_cost_bps":20,"policies":result}
    return {"id":row["id"],"schema":SCHEMA,"status":"SETTLED_REFERENCE",
            "exit_path_research":exit_study,
            "observed_ts":start,"asset":row["asset"],"horizon":h,
            "entry_ts":entry,"exit_ts":exit_,"entry_price":marks[entry],"exit_price":marks[exit_],
            "cash_entry":cash[entry],"cash_exit":cash[exit_],"price_source":"YAHOO_CHART_MATCHED_OPEN_REFERENCE",
            "cost_scenarios_bps":list(COSTS)}


def recovery_receipt(row,old,marks,cash):
    """Match the original frozen reference endpoints, never replace an outcome."""
    key=digest({"schema":"CAPITAL_RECOVERY_V1","id":row["id"],"outcome":old})
    base={"key":key,"id":row["id"],"original_outcome_sha256":digest(old),"asset":row["asset"],
          "horizon":row["horizon"],"research_only":True,"untouched_oos":False}
    if raw_returns(old) is None:return {**base,"status":"BLOCKED_ORIGINAL_OUTCOME"}
    entry,exit_=old["entry_ts"],old["exit_ts"]
    endpoints=(marks.get(entry),marks.get(exit_),cash.get(entry),cash.get(exit_))
    fields=(old["entry_price"],old["exit_price"],old["cash_entry"],old["cash_exit"])
    if not all(num(x) and x>0 for x in endpoints):return {**base,"status":"BLOCKED_ENDPOINT"}
    if not all(math.isclose(a,b,rel_tol=1e-8,abs_tol=1e-9) for a,b in zip(endpoints,fields)):
        return {**base,"status":"BLOCKED_REVISED_ENDPOINT"}
    ts=sorted(t for t in marks.keys()|cash.keys() if entry<=t<=exit_)
    if len(ts)<3 or not all(num(marks.get(t)) and marks[t]>0 and num(cash.get(t)) and cash[t]>0 for t in ts):
        return {**base,"status":"BLOCKED_COMPLETE_PATH"}
    if any(b-a>(3600 if row["horizon"]=="4S" else 5*86400) for a,b in zip(ts,ts[1:])):
        return {**base,"status":"BLOCKED_GAP"}
    # A LONG method owns the risky asset; other directions own cash and
    # are not short positions. The original decision remains addressable.
    active=sum(decision(row,rule)==LONG for rule in CATALOGUE)
    if not active:return {**base,"status":"NO_RISK_ASSET_ENTRY"}
    values=[marks[t]/marks[entry]-cash[t]/cash[entry] for t in ts]
    policies=compare_peer(values[:-1],values,.002)
    return {**base,"status":"MEASURED_REFERENCE_ONLY","active_long_methods":active,
            "original_nonpositive":values[-1]-.002<=0,
            "path_sha256":digest([(t,marks[t],cash[t]) for t in ts]),
            "policies":policies,"not_execution":True}

def recover_history(now,root=STATE,price_reader=_prices,limit=4):
    import recovery_storage as store
    history={r["id"]:r for r in read(root/"fusion_decisions.jsonl")}
    old=read(root/"fusion_outcomes.jsonl")
    state=root/"recovery-evidence"
    capacity=store.inspect(state)
    index=state/"progress.json"
    if index.exists():
        progress=json.loads(index.read_text())
        if not isinstance(progress,dict):raise ValueError("RECOVERY_PROGRESS_SCHEMA")
    else:
        # Legacy append-only evidence remains exactly where it was recorded.
        progress={}
        for r in read(root/"fusion_strategy_recovery.jsonl"):
            k=r["key"];prev=progress.get(k,{})
            if prev.get("status") in ("MEASURED_REFERENCE_ONLY","NO_RISK_ASSET_ENTRY"):continue
            progress[k]={"status":r["status"],"attempts":prev.get("attempts",0)+1,
                         "checked_ts":r.get("checked_ts",0),"legacy":True}
    done={k for k,v in progress.items() if v["status"] in ("MEASURED_REFERENCE_ONLY","NO_RISK_ASSET_ENTRY")}
    pending=[];epoch=int(now.timestamp())
    for o in old:
        row=history.get(o["id"])
        if row is None or raw_returns(o) is None:continue
        key=digest({"schema":"CAPITAL_RECOVERY_V1","id":row["id"],"outcome":o})
        prev=progress.get(key,{})
        if key not in done and epoch-prev.get("checked_ts",0)>=86400:
            pending.append((prev.get("attempts",0),o["entry_ts"],key,row,o))
    pending.sort(key=lambda t:t[:3])
    output=[];added=raw=0
    if capacity["status"]!="DEFERRED_STORAGE":
        for _,_,key,row,o in pending[:min(limit,1) if capacity["status"]=="THROTTLED_STORAGE" else limit]:
            interval="1h" if row["horizon"] in ("4S","1G") else "1d"
            try:
                a=dict(price_reader(row["asset"],o["entry_ts"]-86400,o["exit_ts"]+86400,interval))
                c=dict(price_reader("SGOV",o["entry_ts"]-86400,o["exit_ts"]+86400,interval))
                receipt=recovery_receipt(row,o,a,c)
            except Exception as exc:
                receipt={"key":key,"id":row["id"],"status":"BLOCKED_SOURCE","reason":type(exc).__name__,"research_only":True}
            saved=store.preserve(state,key,receipt)
            raw+=saved["raw_bytes"];added+=saved["added_bytes"]
            progress[key]={"status":receipt["status"],"checked_ts":epoch,
                           "attempts":progress.get(key,{}).get("attempts",0)+1,"receipt_sha":saved["receipt_sha"]}
            output.append(receipt)
        store.write_json(index,progress)
    return {"inventory":len(pending)+len(done),"processed":len(output),
            "measured":sum(r["status"]=="MEASURED_REFERENCE_ONLY" for r in output),
            "storage":{**capacity,"raw_receipt_bytes":raw,"added_compressed_bytes":added}}

def settle(now, *, root=STATE, price_reader=_prices):
    history=read(root/"fusion_decisions.jsonl")
    old={x["id"] for x in read(root/"fusion_outcomes.jsonl")}
    epoch=int(now.timestamp())
    pending=[r for r in history if r["id"] not in old and add_horizon(r["observed_ts"],r["horizon"])<=epoch]
    # One price fetch per symbol and interval per bounded batch, not per method.
    result=[]
    grouped=defaultdict(list)
    for r in pending:
        grouped["1h" if r["horizon"] in ("4S","1G") else "1d"].append(r)
    for interval,rows in grouped.items():
        earliest=min(r["observed_ts"] for r in rows)
        oldest=max(earliest,epoch-(729 if interval=="1h" else 3650)*86400)
        symbols=sorted({r["asset"] for r in rows}|{"SGOV"})
        with ThreadPoolExecutor(max_workers=4) as pool:
            cache=dict(zip(symbols,pool.map(lambda symbol:dict(price_reader(symbol,oldest,epoch+1,interval)),symbols)))
        for r in rows:
            outcome=settle_one(r,cache[r["asset"]],cache["SGOV"],epoch)
            if outcome:
                result.append(outcome)
    append(root/"fusion_outcomes.jsonl",result)
    # Separate historical recovery; no change to the original outcome ledger.
    try:
        status=recover_history(now,root,price_reader)
    except Exception as exc:
        status={"status":"ERROR","reason":f"{type(exc).__name__}: {exc}"[:250]}
    health=root/"fusion_strategy_recovery_health.json"
    health.parent.mkdir(parents=True,exist_ok=True)
    temp=health.with_suffix(".tmp")
    temp.write_text(json.dumps(status,sort_keys=True)+"\n");temp.replace(health)
    return len(result)


def raw_returns(outcome):
    if outcome.get("schema")!=SCHEMA or outcome.get("status")!="SETTLED_REFERENCE":
        return None
    if not outcome["observed_ts"]<outcome["entry_ts"]<outcome["exit_ts"]:
        return None
    fields=[outcome.get(k) for k in ("entry_price","exit_price","cash_entry","cash_exit")]
    if not all(num(x) and x>0 for x in fields):return None
    a,b,c,d=fields
    return b/a-1,d/c-1


def returns(rule,row,outcome,cost_bps):
    raw=raw_returns(outcome)
    if raw is None:return None
    s=decision(row,rule)
    if s==MISSING:return None
    a,c=raw
    value=a-cost_bps/10000 if s==LONG else c
    return value,value-c
