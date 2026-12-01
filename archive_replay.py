"""Bounded exploratory replay of previously recorded Radar archives.

The rule catalogue was registered later. No result from this module is
prospective or eligible for promotion. We never synthesize missing prices,
turn current-vintage history into first-seen evidence, or write a forward row.
"""
from pathlib import Path
from datetime import datetime, timezone, timedelta
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from bisect import bisect_right
import json
from statistics import mean

from config import ASSETS,HORIZONS
from fusion import CATALOGUE,VERSION,digest,stamp,factor_snapshot
from fusion_forward import SCHEMA,settle_one,returns,add_horizon
from fusion_evaluate import aligned
from forward import _prices

REPLAY_SCHEMA="CAPITAL_ARCHIVE_EXPLORATORY_V1"

def _archive(root,pattern,clock):
    out=[]
    for p in root.glob(pattern):
        try:
            data=json.loads(p.read_text())
            seen=clock(data,p)
            if seen is None:continue
            out.append((seen,{"path":str(p.relative_to(root)),"observed_at":seen.isoformat(),
                              "sha256":digest(data),"data":data}))
        except (OSError,ValueError,TypeError,KeyError):
            continue
    return sorted(out,key=lambda x:x[0])


def archive_sets(root,now):
    root=Path(root)/"history"
    sets={
      "rotation":_archive(root,"rotation/20*.json",lambda d,p:stamp(d.get("seen_at"))),
      "macro":_archive(root,"20??-??-??.json",lambda d,p:stamp(d.get("as_of"))),
      "adaptive":_archive(root,"native_research/observations/20*.json",lambda d,p:stamp(d.get("seen_at"))),
      "native":_archive(root,"native_research/native_inputs/20*.json",
                    lambda d,p:datetime.strptime(p.name.split("-")[0],"%Y%m%dT%H%M%S%fZ").replace(tzinfo=timezone.utc)),
    }
    # Only actual archived snapshots not later than the simulated decision.
    return {k:[(t,v) for t,v in values if t<=now] for k,values in sets.items()}


def build_archive_decisions(sets,tier,source_sha,now):
    result=[];slots={}
    times={k:[t for t,_ in v] for k,v in sets.items()}
    for seen,rot in sets["rotation"][-120:]:
        if seen<now-timedelta(days=45):continue
        ts=int(seen.timestamp())
        sources={"rotation":rot}
        for name in ("macro","adaptive","native"):
            i=bisect_right(times[name],seen)-1
            if i>=0:sources[name]=sets[name][i][1]
        bundle={"source_sha":source_sha,"sources":sources}
        for asset in ASSETS:
            if asset.symbol=="SGOV":continue
            for horizon in HORIZONS:
                k=(asset.symbol,horizon)
                if ts<slots.get(k,0) or add_horizon(ts,horizon)>int(now.timestamp()):continue
                slots[k]=add_horizon(ts,horizon)
                factor=factor_snapshot(bundle,tier,asset,horizon,seen)
                row={"version":VERSION,"schema":SCHEMA,"asset":asset.symbol,"horizon":horizon,
                     "observed_ts":ts,"families":factor["families"],"variants":factor["variants"],
                     "source_sha":source_sha,"evidence_sha":digest(factor["evidence"])}
                row["id"]=digest(row)
                result.append(row)
    return result


def replay(root,tier,source_sha,now,price_reader=_prices):
    sets=archive_sets(root,now)
    rows=build_archive_decisions(sets,tier,source_sha,now)
    epoch=int(now.timestamp());groups=defaultdict(list);outcomes={}
    for row in rows:
        groups["1h" if row["horizon"] in ("4S","1G") else "1d"].append(row)
    for interval,items in groups.items():
        start=min(r["observed_ts"] for r in items)
        symbols=sorted({r["asset"] for r in items}|{"SGOV"})
        with ThreadPoolExecutor(max_workers=4) as pool:
            marks=dict(zip(symbols,pool.map(lambda s:dict(price_reader(s,start,epoch+1,interval)),symbols)))
        for r in items:
            o=settle_one(r,marks[r["asset"]],marks["SGOV"],epoch)
            if o:outcomes[r["id"]]=o
    tracks=defaultdict(list)
    for r in rows:tracks[r["asset"]+"/"+r["horizon"]].append(r)
    result=[]
    for key,rs in sorted(tracks.items()):
        pairs=aligned(rs,outcomes)
        valid=[(r,o) for r,o in pairs if o]
        results=[]
        for rule in CATALOGUE:
            vals=[returns(rule,r,o,20) for r,o in valid]
            vals=[v[1] for v in vals if v is not None]
            if vals:results.append([rule[0],len(vals),round(mean(vals),8)])
        result.append({"track":key,"scheduled":len(rs),"nonoverlap":len(pairs),"priced":len(valid),
                       "registered_methods":len(CATALOGUE),"measured_methods":len(results),
                       "unavailable_methods":len(CATALOGUE)-len(results),"results":results})
    return {"schema":REPLAY_SCHEMA,"as_of":now.isoformat(),"source_sha":source_sha,
            "archive_counts":{k:len(v) for k,v in sets.items()},"decision_count":len(rows),
            "priced_count":sum(o.get("status")=="SETTLED_REFERENCE" for o in outcomes.values()),
            "format":["method","paired_reference_windows","mean_excess_20bps"],"tracks":result,
            "selection_permitted":False,"paper_approved":False,"live_allowed":False,
            "note":"Retrospective registered-later research on recent recorded snapshots and current-vintage reference prices; not historical PIT proof or prospective performance."}
