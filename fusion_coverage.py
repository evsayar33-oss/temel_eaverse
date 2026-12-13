"""Independent, always-on prospective coverage lane. No selection or promotion.

One pending window per method and cell, not one per cell. All catalogue
members (including missing ones and reverse rules) are checked at each
observation. A newly computable rule starts without waiting for another
rule's horizon. Equal-state rules share bit masks; source evidence and
terminal reference marks are retained in a monthly append-only journal.
"""
from collections import defaultdict
from datetime import datetime, timezone
from functools import cached_property, lru_cache
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from dataclasses import dataclass
import json
import os

from config import ASSETS, HORIZONS
from fusion import CATALOGUE, FAMILIES, VARIANTS, VERSION, COSTS, LONG, MISSING, decision, digest
from fusion_forward import SCHEMA, add_horizon, settle_one, raw_returns
from forward import _prices
from exit_policy_research import add as add_exits, report as exit_report

ROOT = Path("state/coverage_forward")
METHODS = tuple(r[0] for r in CATALOGUE)
CATALOGUE_SHA = digest(CATALOGUE)
ALL = (1 << len(METHODS)) - 1
SCHEMA_ID = "CAPITAL_COVERAGE_FORWARD_V1"
TRACKS = tuple(a.symbol + "/" + h for a in ASSETS for h in HORIZONS)


@dataclass(frozen=True,eq=False)
class CoverageLane:
    schema: str
    catalogue: tuple
    decide: object
    report_root: str
    note: str | None = None
    sparse: bool = False

    @cached_property
    def methods(self):
        return tuple(rule[0] for rule in self.catalogue)

    @cached_property
    def catalogue_sha(self):
        return CATALOGUE_SHA if self.catalogue is CATALOGUE else digest(self.catalogue)


DEFAULT = CoverageLane(SCHEMA_ID, CATALOGUE, decision, "state/coverage_forward")


def mask(value):
    return int(value, 16)


def hx(value):
    return format(value, "x")


def encoded(snapshot):
    def part(which, keys):
        return "".join({-1:"-", 0:"0", 1:"+", None:"?"}.get(snapshot[which].get(k), "?")
                       for k in keys)
    return part("families", FAMILIES) + part("variants", VARIANTS)


@lru_cache(maxsize=4096)
def signals(code,lane=DEFAULT):
    vals = {"-":-1, "0":0, "+":1, "?":None}
    if len(code) != len(FAMILIES) + len(VARIANTS):
        raise ValueError("Invalid factor encoding")
    snap = {"families":dict(zip(FAMILIES, (vals[x] for x in code[:len(FAMILIES)]))),
            "variants":dict(zip(VARIANTS, (vals[x] for x in code[len(FAMILIES):])))}
    available = long = 0
    for i, rule in enumerate(lane.catalogue):
        s = lane.decide(snap, rule)
        if s != MISSING:
            available |= 1 << i
        if s == LONG:
            long |= 1 << i
    return available, long


def new_track(lane=DEFAULT):
    # group: mask, priced, unpriceable, long count, gross excess sum.
    return {"current":"0", "ever":"0", "code":"?"*(len(FAMILIES)+len(VARIANTS)),
            "last_seen":None, "observations":0, "groups":[[hx((1 << len(lane.catalogue))-1),0,0,0,0.0]], "pending":[]}


def fresh_state(lane=DEFAULT):
    return {"schema":lane.schema, "catalogue_sha":lane.catalogue_sha, "methods":list(lane.methods),
            "paper_approved":False, "live_allowed":False, "selection_permitted":False,
            "tracks":{k:new_track(lane) for k in TRACKS}, "offsets":{}, "observed_at":None}


def update_groups(groups, affected, longs, outcome):
    """Split only rules affected by this terminal outcome. Merge equal states."""
    rr = raw_returns(outcome)
    merged = defaultdict(int)
    for bits, priced, failed, long_n, gross in groups:
        bits = mask(bits)
        other = bits & ~affected
        if other:
            merged[(priced,failed,long_n,gross)] |= other
        hits = bits & affected
        if not hits:
            continue
        if rr is None:
            merged[(priced,failed+1,long_n,gross)] |= hits
        else:
            yes, no = hits & longs, hits & ~longs
            if yes:
                merged[(priced+1,failed,long_n+1,gross+rr[0]-rr[1])] |= yes
            if no:
                merged[(priced+1,failed,long_n,gross)] |= no
    return [[hx(bits), *stats] for stats,bits in merged.items()]


def pending_mask(track):
    result = 0
    for row in track["pending"]:
        bits = mask(row["rules"])
        if result & bits:
            raise ValueError("Overlapping pending method windows")
        result |= bits
    return result


_SHARED_ROW_FIELDS = {"schema","version","asset","horizon","observed_ts","factor_code",
                      "source_sha","tier_sha","engine_sha"}


def _expand_row(row,track,code,event):
    asset,horizon=track.split("/")
    return dict(row,schema=SCHEMA,version=VERSION,asset=asset,horizon=horizon,
                observed_ts=event["ts"],factor_code=code,source_sha=event["source_sha"],
                tier_sha=event["tier_sha"],engine_sha=event["engine_sha"])


def apply(state, event,lane=DEFAULT):
    """Replay events; decisions and outcomes are first-seen immutable."""
    if event["schema"] != lane.schema or event["catalogue_sha"] != lane.catalogue_sha:
        raise ValueError("Wrong coverage research version")
    if event["kind"] == "observation":
        if state["observed_at"] is not None and event["ts"] <= state["observed_at"]:
            raise ValueError("Out-of-order coverage observation")
        sparse=event.get("sparse") is True
        if sparse and not lane.sparse:
            raise ValueError("Unexpected sparse coverage event")
        if sparse:
            # One event proves the complete input matrix was checked. Rows
            # that did not change need no repeated encoded factors or masks.
            for t in state["tracks"].values():
                t.update(last_seen=event["ts"],observations=t["observations"]+1)
        for track, code, available, row in event["cells"]:
            t = state["tracks"][track]
            available = t["current"] if available is None else available
            t.update(current=available, ever=hx(mask(t["ever"])|mask(available)), code=code)
            if not sparse:
                t.update(last_seen=event["ts"],observations=t["observations"]+1)
            if row:
                if sparse:
                    row=_expand_row(row,track,code,event)
                    if digest({k:v for k,v in row.items() if k!="id"})!=row["id"]:
                        raise ValueError("Sparse decision digest mismatch")
                if mask(row["rules"]) & pending_mask(t):
                    raise ValueError("Duplicate pending window")
                t["pending"].append(row)
        state["observed_at"] = event["ts"]
    elif event["kind"] == "settlement":
        for track, outcome in event["outcomes"]:
            t = state["tracks"][track]
            r = next((r for r in t["pending"] if r["id"] == outcome["id"]), None)
            if r is None or outcome["observed_ts"]!=r["observed_ts"]:
                raise ValueError("Unknown frozen decision")
            if outcome["status"] not in ("UNPRICEABLE","SETTLED_REFERENCE"):
                raise ValueError("Nonterminal outcome")
            if outcome["status"]=="SETTLED_REFERENCE" and raw_returns(outcome) is None:
                raise ValueError("Invalid price reference")
            diagnostic=outcome.get("exit_path_research",{})
            if mask(r["longs"]) and diagnostic.get("status")=="MEASURED_REFERENCE_ONLY":
                add_exits(t.setdefault("exit_reference_totals",{}),"risk_asset_vs_cash",diagnostic["policies"])
            t["groups"] = update_groups(t["groups"], mask(r["rules"]), mask(r["longs"]), outcome)
            t["pending"].remove(r)
    else:
        raise ValueError("Unknown coverage event")


def restore(root,lane=DEFAULT):
    path = root/"report.json"
    state = json.loads(path.read_text()) if path.exists() else fresh_state(lane)
    if state["schema"] != lane.schema or state["catalogue_sha"] != lane.catalogue_sha:
        raise ValueError("Catalogue changed: use new versioned lane, never reuse evidence")
    # Read only tails after an atomic checkpoint. A missing checkpoint can
    # always be reconstructed from the monthly journal.
    files = sorted((root/"events").glob("*.jsonl"))
    if set(state["offsets"]) - {p.name for p in files}:
        raise ValueError("Coverage evidence journal missing")
    for p in files:
        offset = state["offsets"].get(p.name,0)
        if p.stat().st_size < offset:
            raise ValueError("Coverage evidence journal truncated")
        with p.open("rb") as f:
            f.seek(offset)
            for line in f:
                apply(state,json.loads(line),lane)
            state["offsets"][p.name] = f.tell()
    return state


def record(root, state, now, event,lane=DEFAULT):
    event = {"schema":lane.schema, "catalogue_sha":lane.catalogue_sha, **event}
    apply(state,event,lane)
    p = root/"events"/(now.strftime("%Y-%m")+".jsonl")
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("ab") as f:
        f.write((json.dumps(event,separators=(",",":"),allow_nan=False)+"\n").encode())
        f.flush()
        os.fsync(f.fileno())
        state["offsets"][p.name] = f.tell()


def register(state, cells, now, source_sha, tier_sha, engine_sha,lane=DEFAULT):
    ts = int(now.timestamp())
    if state["observed_at"] is not None and ts <= state["observed_at"]:
        return None
    if not all(isinstance(s,str) and len(s)==40 for s in (source_sha,engine_sha)):
        raise ValueError("Coverage requires real checked-out source and engine commit")
    indexed = {c.asset+"/"+c.horizon:c for c in cells}
    if set(indexed)!=set(TRACKS) or len(indexed)!=len(cells):
        raise ValueError("Coverage matrix incomplete")
    rows=[]
    for track in TRACKS:
        c=indexed[track]
        snap=c.evidence["fusion"]
        if snap["version"]!=VERSION:
            raise ValueError("Wrong factor version")
        code=encoded(snap)
        available,longs=signals(code,lane)
        t=state["tracks"][track]
        # An unavailable method has no phantom trade and reserves no slot.
        # It is checked again on the very next observation without waiting
        # for the other methods on this asset/horizon.
        free=available & ~pending_mask(t)
        row=None
        if free:
            row={"schema":SCHEMA,"version":VERSION,"asset":c.asset,"horizon":c.horizon,
                 "observed_ts":ts,"rules":hx(free),"longs":hx(longs&free),
                 "factor_code":code,"source_sha":source_sha,"tier_sha":tier_sha,"engine_sha":engine_sha,
                 "evidence_sha":digest(snap["evidence"])}
            row["id"]=digest(row)
            if lane.sparse:
                row={k:v for k,v in row.items() if k not in _SHARED_ROW_FIELDS}
        # Unchanged capability masks need not be repeated in the journal.
        unchanged=available==mask(t["current"])
        if not lane.sparse or row is not None or not unchanged or code!=t["code"]:
            rows.append([track,code,None if unchanged else hx(available),row])
    event={"kind":"observation","ts":ts,"source_sha":source_sha,"tier_sha":tier_sha,
           "engine_sha":engine_sha,"cells":rows}
    if lane.sparse:
        event["sparse"]=True
    return event


def settle(state, now, price_reader):
    epoch=int(now.timestamp())
    batches=defaultdict(list)
    for key,t in state["tracks"].items():
        for r in t["pending"]:
            if add_horizon(r["observed_ts"],r["horizon"])<=epoch:
                batches["1h" if r["horizon"] in ("4S","1G") else "1d"].append((key,r))
    result=[]
    for interval,items in batches.items():
        oldest=max(min(r["observed_ts"] for _,r in items),epoch-(729 if interval=="1h" else 3650)*86400)
        symbols=sorted({r["asset"] for _,r in items}|{"SGOV"})
        with ThreadPoolExecutor(max_workers=4) as pool:
            marks=dict(zip(symbols,pool.map(lambda symbol:dict(price_reader(symbol,oldest,epoch+1,interval)),symbols)))
        for key,r in items:
            out=settle_one(r,marks[r["asset"]],marks["SGOV"],epoch)
            if out:
                result.append([key,out])
    return {"kind":"settlement","outcomes":result} if result else None


def summary(state):
    method_count=len(state['methods'])
    result=[]
    for key,t in state["tracks"].items():
        tested=failed=0
        priced_samples=0
        for bits,n,bad,_,_ in t["groups"]:
            count=mask(bits).bit_count()
            tested+=count if n else 0
            failed+=count if bad and not n else 0
            priced_samples+=count*n
        current=mask(t["current"])
        pending=pending_mask(t)
        result.append({"track":key,"registered":method_count,"available_now":current.bit_count(),
                       "missing_now":method_count-current.bit_count(),"ever_available":mask(t["ever"]).bit_count(),
                       "pending":pending.bit_count(),"tested":tested,"never_tested":method_count-tested,
                       "only_unpriceable":failed,"priced_method_windows":priced_samples,
                       "observations":t["observations"],
                       "exit_reference_study":exit_report(t.get("exit_reference_totals",{})),
                       "missing_factors":[k for k,v in zip(FAMILIES+VARIANTS,t["code"]) if v=="?"]})
    return result


def method_details(state, key,lane=DEFAULT):
    """Readable method-by-method view with exact missing dependencies."""
    t=state["tracks"][key]
    pending=pending_mask(t)
    current=mask(t["current"])
    ever=mask(t["ever"])
    missing=set(k for k,v in zip(FAMILIES+VARIANTS,t["code"]) if v=="?")
    stats={}
    for bits,*values in t["groups"]:
        m=mask(bits)
        while m:
            low=m&-m
            stats[low.bit_length()-1]=values
            m^=low
    details=[]
    for i,(name,keys,op,_) in enumerate(lane.catalogue):
        n,bad,long_n,gross=stats[i]
        bit=1<<i
        details.append({"method":name,"available_now":bool(current&bit),"ever_available":bool(ever&bit),
                        "pending":bool(pending&bit),"priced_windows":n,"unpriceable_windows":bad,
                        "risk_asset_reference_windows":long_n,
                        "risk_asset_reference_fraction":long_n/n if n else None,
                        "cash_reference_windows":n-long_n,
                        "missing_factors":[k for k in keys if k in missing],
                        "mean_excess_by_cost_bps":{str(c):(gross-long_n*c/10000)/n if n else None for c in COSTS}})
    return details


def render(state,lane=DEFAULT):
    tracks=summary(state)
    total=lambda k:sum(t[k] for t in tracks)
    lines=["# Veri eksikleri ve bağımsız ileri test kontrolü","",
           "Kaynak: her birleşik gözlem · katalog: "+str(len(state["methods"]))+" yöntem/hücre",
           "",f"Son gözlem (UTC): {datetime.fromtimestamp(state['observed_at'],timezone.utc).isoformat() if state['observed_at'] is not None else 'Henüz yok'}",
           "", "| Ölçüm | Eşleşme |","|---|---:|"]
    if lane.note:
        lines[2:2]=[lane.note,""]
    for label,key in [("Kayıtlı","registered"),("Şu anda hesaplanabilir","available_now"),
                      ("Şu anda veri eksik","missing_now"),("En az bir kez hesaplanabilir","ever_available"),
                      ("İleri fiyat bekliyor","pending"),("Gerçek fiyatla sonuçlanmış yöntem","tested"),
                      ("Henüz fiyatlı sonucu olmayan","never_tested"),("Yalnız fiyatlanamayan pencere","only_unpriceable"),
                      ("Toplam fiyatlı yöntem-pencere","priced_method_windows")]:
        lines.append(f"| {label} | {total(key):,} |")
    lines+=["","Sütunlar farklı boyutlardır; mevcut veri eksikliği ve bekleyen/test edilmiş durumlar örtüşebilir.",
            "SGOV kendi nakit referansına karşı kontrol olarak ölçülür; yatırım adayı değildir.",
            "Eksik faktör nötr/başarısız sayılmaz; her gözlemde yeniden kontrol edilir.",
            "Her yöntem ayrı ilerler, kendi bekleyen fiyat penceresi bitmeden yeni pencere açmaz.",
            "Gerçekçi referans fiyat sonuçları 5/10/20/40 bp maliyet senaryosuyla ayrı gösterilir.",
            "Bu hat keşif amaçlıdır. Bağımsız doğrulama, Paper veya LIVE onayı değildir.",
            "", "| Varlık/vade | Kayıtlı | Hesaplanabilir | Eksik | Bekleyen | Fiyatlı yöntem | Hiç fiyatlanmamış |",
            "|---|---:|---:|---:|---:|---:|---:|"]
    for t in tracks:
        lines.append("| "+" | ".join(str(t[k]) for k in ("track","registered","available_now","missing_now","pending","tested","never_tested"))+" |")
    lines+=["","## Ayrıntı","",
            f"- [Yöntem listesi, durum grupları ve eksik faktör kodları]({lane.report_root}/report.json)",
            f"- [Değiştirilmeyen gerçek karar ve sonuç kayıtları]({lane.report_root}/events)",
            "- [Ana durum merkezi](STATUS.md)",
            "- [Gözlem çalışmaları ve hatalar](https://github.com/evsayar33-oss/temel_eaverse/actions/workflows/observe.yml)",
            "", ("Streamlit'te 'Eksik veri ve bağımsız ileri test' alanında varlık/vade seçerek her yöntemin durumunu, eksik faktörünü ve maliyet sonrası getirilerini gör."
                 if lane is DEFAULT else "Her yöntem için bitmask sonuçları ve eksik faktörler bu rapora bağlı JSON'da tutulur."),""]
    return "\n".join(lines)


def atomic(path, content):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(content,encoding="utf-8")
    tmp.replace(path)


def run(cells, now, source_sha, tier_sha, engine_sha, *, root=ROOT, report_path=Path("COVERAGE.md"),
        fixture=False, price_reader=_prices,lane=DEFAULT):
    if fixture:
        return None
    root.mkdir(parents=True,exist_ok=True)
    state=restore(root,lane)
    if state["observed_at"] is not None and int(now.timestamp())<=state["observed_at"]:
        atomic(root/"report.json",json.dumps(state,separators=(",",":"),allow_nan=False)+"\n")
        atomic(report_path,render(state,lane))
        return summary(state)
    # No later available value is allowed to change a frozen decision.
    record_event=settle(state,now,price_reader)
    if record_event:
        record(root,state,now,record_event,lane)
    event=register(state,cells,now,source_sha,tier_sha,engine_sha,lane)
    if event:
        record(root,state,now,event,lane)
    atomic(root/"report.json",json.dumps(state,separators=(",",":"),allow_nan=False)+"\n")
    atomic(report_path,render(state,lane))
    return summary(state)
