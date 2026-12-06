"""Frozen, signed research factors and finite synthesis catalogue.

Units and provenance remain explicit. A missing factor is not a neutral vote.
No factor, family, combination or source is asserted to be causal.
"""
from datetime import datetime, timezone, date
from itertools import combinations
from statistics import median, mean
import math
import hashlib
import json

VERSION = "CAPITAL_FUSION_V1"
FAMILIES = ("flow", "statistics", "liquidity", "macro", "position", "rotation",
            "technical", "native", "regime")
# Same upstream flow universe isn't counted twice in the majority vote;
# same for shared risk/macro source. Unanimity tests both hypotheses.
GROUPS = {"flow":"flow", "statistics":"flow", "liquidity":"liquidity",
          "macro":"macro", "position":"position", "rotation":"market_price",
          "technical":"market_price", "native":"native", "regime":"regime"}
CORE = ("flow", "macro", "technical")
VARIANTS = ("flow_percentile", "directional_pressure", "flow_aum", "robust_z",
            "signed_z", "ewma_z", "acceleration", "persistence", "cot_anomaly",
            "cross_rank", "funding_contrarian", "price_momentum", "tier_direction")
MACRO_KEYS=("FORTREASNET69995","FORLTEQTYNET69995","FORLTCORPNET69995","DTWEXBGS",
            "DEXJPUS","DEXUSEU","M2SL","TOTLL","DRTSCILM","BAMLH0A0HYM2","VIXCLS","NFCI",
            "DCOILBRENTEU","DHHNGSP","IR","CPIAUCSL","CPILFESL","PCEPILFE","PCEPI",
            "PPIACO","CES0500000003","T5YIE","DGS2","DFII10","DFF","BOPGIMP","BOPGEXP")
VARIANTS += tuple("macro_"+key for key in MACRO_KEYS) + ("pct60","pct90","pressure40","aum025","robust_z15","native_basis","native_inventory","native_curve","fed_futures_change")
COSTS = (5,10,20,40)
LONG, REDUCE, WAIT, MISSING = "LONG_CANDIDATE", "REDUCE_CANDIDATE", "WAIT", "UNAVAILABLE"


def num(x):
    return isinstance(x, (int,float)) and not isinstance(x,bool) and math.isfinite(x)


def sign(x):
    return (1 if x > 0 else -1 if x < 0 else 0) if num(x) else None


def stamp(x):
    try:
        dt=datetime.fromisoformat(x.replace("Z","+00:00"))
        return dt if dt.tzinfo else None
    except (AttributeError,TypeError,ValueError):
        return None


def fresh(value, now, days):
    try:
        d=date.fromisoformat(value[:10])
        return 0 <= (now.date()-d).days <= days
    except (TypeError,ValueError,AttributeError):
        return False


def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False,
                                     separators=(",",":"),allow_nan=False).encode()).hexdigest()


def source(bundle, name, now, max_days):
    item=(bundle.get("sources") or {}).get(name,{})
    seen=stamp(item.get("observed_at"))
    if (seen is None or not 0 <= (now-seen).total_seconds() <= max_days*86400
            or not isinstance(item.get("data"),dict) or digest(item["data"])!=item.get("sha256")):
        return {}, None
    return item["data"], seen.isoformat()


def selected_flow(radar,symbol,horizon,now):
    record=(((radar.get("continuity") or {}).get("assets") or {}).get(symbol) or {})
    seen=stamp(radar.get("seen_at"))
    if seen is None or not 0 <= (now-seen).total_seconds() <= 7*86400:
        return {},{}

    def usable(item):
        if (not isinstance(item,dict) or item.get("status")!="OBSERVED"
                or item.get("stale") is not False or not fresh(item.get("flow_asof"),now,7)
                or not fresh(item.get("flow_asof"),seen,7)):
            return {},{}
        if item.get("symbol") not in (None,symbol):
            return {},{}
        if horizon in ("4S","1G"):
            row=dict(item.get("daily_observation") or {})
            v=item.get("daily_flow_usd")
            row["net_usd_m"]=v/1e6 if num(v) else None
        else:
            row=dict((item.get("horizons") or {}).get(horizon) or {})
        return (item,row) if num(row.get("net_usd_m")) else ({},{})

    # Preserve the selected source whenever it has the requested horizon.
    # Otherwise use ONE valid source-native candidate for the entire horizon,
    # never construct a longer window by stitching observations.
    selected,row=usable(record.get("selected"))
    if selected:
        return selected,row
    alternatives=[]
    for item in record.get("candidates") or []:
        if not isinstance(item,dict) or item.get("symbol")!=symbol or not item.get("provider"):
            continue
        selected,row=usable(item)
        if selected:
            alternatives.append((selected,row))
    if not alternatives:
        return {},{}
    return max(alternatives,key=lambda x:(x[0]["flow_asof"],
                                           x[0].get("daily_count") or 0,
                                           x[0]["provider"]))


def tier_direction(tier,key,horizon,now):
    if not key or horizon not in ("4S","1G"):
        return {}
    calls=tier.get("calls") or []
    eligible=[]
    for row in calls:
        if row.get("asset")!=key:
            continue
        pub,seen=stamp(row.get("publication_utc")),stamp(row.get("observed_utc"))
        if pub is None or seen is None or not pub<=seen<=now:
            continue
        eligible.append((seen,pub,row))
    if not eligible:
        return {}
    seen,pub,row=max(eligible,key=lambda x:(x[0],x[1]))
    limit=6 if horizon=="4S" else 30
    if (now-pub).total_seconds()>limit*3600 or not isinstance(row.get("source_hash"),str) or len(row["source_hash"])!=64 or type(row.get("side")) is not int or row["side"] not in (-1,0,1):
        return {}
    # Directional hypothesis only, even when original model forbids entry.
    # No graded returns, hit rates or other future outcomes enter features.
    return {"side":row["side"],"asset":key,"publication_utc":pub.isoformat(),
            "observed_utc":seen.isoformat(),"source_hash":row.get("source_hash"),
            "entry_allowed":row.get("entry_allowed") is True,"model_stage":row.get("model_stage"),
            "role":"DIRECTION_ONLY_NOT_ENTRY_PERMISSION"}


def _row(data,symbol):
    return next((r for r in data.get("assets",[]) if r.get("symbol")==symbol),{})


def _votes(values):
    values=[v for v in values if v is not None]
    return sign(sum(values)) if values else None


def _threshold(value,threshold,direction=1):
    return None if not num(value) else direction*sign(value) if abs(value)>=threshold else 0


def factor_snapshot(bundle,tier,asset,horizon,now):
    radar,rs=source(bundle,"rotation",now,7)
    macro,ms=source(bundle,"macro",now,10)
    native,ns=source(bundle,"native",now,7)
    adaptive,ads=source(bundle,"adaptive",now,7)
    symbol=asset.symbol
    sel,rh=selected_flow(radar,symbol,horizon,now)
    ar=_row(radar,symbol)
    ah=(ar.get("horizons") or {}).get(horizon,{})
    row=_row(adaptive,symbol)
    ad=(row.get("horizons") or {}).get(horizon,{}).get("adaptive_features",{}) if fresh(row.get("flow_asof"),now,7) else {}
    f={}; v={}; evidence={}
    def setf(name, value, data):
        f[name]=value; evidence[name]=data
    raw=rh.get("net_usd_m"); direction=sign(raw); pct=rh.get("magnitude_percentile")
    v["flow_percentile"]=direction if direction is not None and num(pct) and pct>=75 else 0 if direction is not None and num(pct) else None
    v["directional_pressure"]=_threshold(rh.get("directional_pressure_pct"),20)
    v["flow_aum"]=_threshold(rh.get("flow_aum_pct"),.1)
    v["pct60"]=direction if direction is not None and num(pct) and pct>=60 else 0 if direction is not None and num(pct) else None
    v["pct90"]=direction if direction is not None and num(pct) and pct>=90 else 0 if direction is not None and num(pct) else None
    v["pressure40"]=_threshold(rh.get("directional_pressure_pct"),40)
    v["aum025"]=_threshold(rh.get("flow_aum_pct"),.25)
    z=rh.get("robust_z_signed")
    valid_z=(rh.get("robust_z_basis")=="SIGNED_NONOVERLAPPING_MEDIAN_MAD_V1"
             and type(rh.get("robust_z_reference_count")) is int and rh["robust_z_reference_count"]>=10
             and (sel.get("provenance") or {}).get("precision")!="PUBLISHER_ROUNDED")
    v["robust_z"]=(_threshold(z,2) if sign(z)==direction else 0) if valid_z and num(z) and direction is not None else None
    setf("flow",_votes([direction,v["flow_percentile"],v["directional_pressure"],v["flow_aum"]]),
         {"source":"GCR_SELECTED_FLOW","observed_at":rs,"date":sel.get("flow_asof"),"provider":sel.get("provider"),"context_horizon":"1G" if horizon=="4S" else horizon,"net_usd_m":raw,"percentile":pct,"pressure":rh.get("directional_pressure_pct"),"flow_aum_pct":rh.get("flow_aum_pct")})
    v["signed_z"]=_threshold(ad.get("z"),1.5)
    v["ewma_z"]=_threshold(ad.get("ewma_z"),1.5)
    v["acceleration"]=_threshold(ad.get("acceleration_z"),1.5)
    v["persistence"]=sign(ad.get("raw")) if num(ad.get("persistence")) and ad["persistence"]>=.65 else 0 if num(ad.get("persistence")) and num(ad.get("raw")) else None
    v["robust_z15"]=(_threshold(z,1.5) if sign(z)==direction else 0) if valid_z and num(z) and direction is not None else None
    setf("statistics",_votes([v[k] for k in ("robust_z","signed_z","ewma_z","acceleration","persistence")]),
         {"source":"GCR_SIGNED_MAD_AND_ADAPTIVE_ETFIQ","observed_at":ads,"selected_observed_at":rs,"selected_flow_date":sel.get("flow_asof"),"adaptive_date":row.get("flow_asof"),"robust_z":z if valid_z else None,"adaptive":ad})
    # Explicit directional hypotheses, not claimed causal effects. Slow series
    # retain their own source period and may act only as known context.
    mr={r.get("id"):r for r in macro.get("indicators",[]) if isinstance(r,dict)}
    def change(key,lookback):
        r=mr.get(key,{})
        try: age=int(r["max_age"])
        except (ValueError,KeyError,TypeError):return None
        if r.get("stale") is not False or r.get("error") or not fresh(r.get("period"),now,age):
            return None
        value=(r.get("changes") or {}).get(lookback)
        return value if num(value) else None
    h="1G" if horizon=="4S" else horizon
    slow=h if h in ("1A","3A","1Y") else "1A"
    liq={k:change(k,slow) for k in ("M2SL","TOTLL")}
    liq["DRTSCILM"]=change("DRTSCILM","3A" if slow=="1A" else slow)
    setf("liquidity",_votes([sign(liq["M2SL"]),sign(liq["TOTLL"]),sign(-liq["DRTSCILM"]) if num(liq["DRTSCILM"]) else None]),
         {"source":"GCR_FRED_LIQUIDITY","observed_at":ms,"lookback_context":slow,"changes":liq,"periods":{k:mr.get(k,{}).get("period") for k in liq},"hypothesis":"more liquidity supports risk assets; test, not fact"})
    macro_keys=("DFII10","DGS2","DTWEXBGS","T5YIE","CPIAUCSL","PCEPI","BOPGIMP","BOPGEXP","DCOILBRENTEU","FORLTEQTYNET69995","FORTREASNET69995","FORLTCORPNET69995")
    mv={k:change(k,h if mr.get(k,{}).get("freq")=="D" else slow if mr.get(k,{}).get("freq") in ("M","Y") else "3A" if mr.get(k,{}).get("freq")=="Q" and slow=="1A" else "1H" if h=="1G" else h) for k in MACRO_KEYS}
    for key,value in mv.items():v["macro_"+key]=sign(value)
    fed=(macro.get("expectations") or {}).get("Vadeli Fed fonları (%)") or {}
    v["fed_futures_change"]=sign((fed.get("changes") or {}).get(h)) if fed.get("stale") is False and fresh(fed.get("period"),now,7) else None
    sensitivities={"DFII10":-1,"DTWEXBGS":-1}
    if symbol in ("SPY","QQQ","IWM","DIA","IBIT","ETHA"): sensitivities.update(DGS2=-1,FORLTEQTYNET69995=1)
    if symbol=="SHY":sensitivities={"DGS2":-1,"DFII10":-1,"FORTREASNET69995":1}
    if symbol in ("CPER","USO"):sensitivities.update(BOPGIMP=1,BOPGEXP=1)
    setf("macro",_votes([s*sign(mv[k]) for k,s in sensitivities.items() if num(mv[k])]),
         {"source":"GCR_MACRO","observed_at":ms,"changes":mv,"periods":{k:mr.get(k,{}).get("period") for k in mv},"hypothesis_weights":sensitivities})
    cot=ah.get("cot_change_pp")
    cot_date=ah.get("cot_end")
    if horizon in ("4S","1G","1H") and not num(cot):
        cot,cot_date=ar.get("cot_change_pp"),ar.get("cot_asof")
    if not fresh(cot_date,now,12):cot=None
    v["cot_anomaly"]=_threshold(ad.get("cot_z"),1.5)
    setf("position",_votes([sign(cot),v["cot_anomaly"]]),{"source":"GCR_CFTC","observed_at":rs,"date":cot_date,"change_pp":cot,"cot_z":ad.get("cot_z"),"scope":"futures position, not cash flow"})
    price_fresh=fresh(ar.get("price_asof"),now,5)
    price=ah.get("total_return_pct") if price_fresh else None
    excess=ah.get("excess_sgov_pp") if price_fresh else None
    v["cross_rank"]=_threshold(ad.get("cross_rank"),.6)
    setf("rotation",_votes([sign(excess),v["cross_rank"]]),{"source":"GCR_RELATIVE_RETURNS_AND_CROSS_FLOW","observed_at":rs,"price_asof":ar.get("price_asof"),"excess_sgov_pp":excess,"cross_rank":ad.get("cross_rank"),"relative_rank":ah.get("relative_rank")})
    td=tier_direction(tier,asset.tier1_key,horizon,now)
    v["tier_direction"]=td.get("side");v["price_momentum"]=sign(price)
    setf("technical",v["tier_direction"] if horizon in ("4S","1G") else v["price_momentum"],
         {"source":"TIER1_DIRECTION" if horizon in ("4S","1G") else "GCR_PRICE_RETURN","tier":td,"price_return_pct":price,"price_asof":ar.get("price_asof"),"observed_at":rs})
    ni={}; nv=None
    if symbol in ("IBIT","ETHA"):
        ni=native.get("BTC" if symbol=="IBIT" else "ETH",{})
        funding=stamp(ni.get("funding_asof"))
        if ni.get("status")=="OBSERVED" and funding and 0 <= (now-funding).total_seconds()<=86400 and num(ni.get("funding_rate")):
            nv=-sign(ni["funding_rate"]) # contrarian funding hypothesis
    elif symbol=="CPER":
        ni=native.get("SHFE_copper_warrant",{})
        if ni.get("status")=="OBSERVED" and fresh(ni.get("source_date"),now,5) and num(ni.get("change_tonnes")):
            nv=-sign(ni["change_tonnes"])
    elif symbol=="USO":
        ni=native.get("WTI_CLOSE_PAIR",{})
        if ni.get("status")=="OBSERVED_DELAYED_CLOSE_PAIR" and fresh(ni.get("source_date"),now,5):
            nv=sign(ni.get("front_minus_next_usd_per_barrel"))
    elif symbol=="SGOV":
        ni=native.get("TBILL_AUCTION",{})
    v["funding_contrarian"]=nv if symbol in ("IBIT","ETHA") else None
    basis=stamp(ni.get("basis_asof"))
    v["native_basis"]=sign(ni.get("basis_pct")) if symbol in ("IBIT","ETHA") and basis and 0<=(now-basis).total_seconds()<=86400 and ni.get("basis_status")=="OBSERVED" else None
    v["native_inventory"]=nv if symbol=="CPER" else None
    v["native_curve"]=nv if symbol=="USO" else None
    setf("native",nv,{"source":"GCR_NATIVE_CONTEXT_ONLY","observed_at":ns,"context":ni,"not_independent_price_confirmation":symbol=="USO"})
    rv={k:change(k,h if k!="NFCI" or h not in ("1G","4S") else "1H") for k in ("VIXCLS","BAMLH0A0HYM2","NFCI")}
    setf("regime",_votes([-sign(x) for x in rv.values() if num(x)]),{"source":"GCR_RISK_CONDITIONS","observed_at":ms,"changes":rv,"periods":{k:mr.get(k,{}).get("period") for k in rv}})
    # Sources sharing upstream inputs are expressly related, not independent votes.
    return {"version":VERSION,"families":f,"variants":v,"evidence":evidence,
            "source_sha":bundle.get("source_sha"),"tier_sha":tier.get("_source_sha")}


def catalogue():
    # Finite, stable catalogue. All nonempty subsets, two operators for
    # multi-family combinations, plus reverse hypothesis and each raw variant.
    for size in range(1,len(FAMILIES)+1):
        for group in combinations(FAMILIES,size):
            for op in ("all",) if size==1 else ("all","majority"):
                for reverse in (False,True):
                    yield ("+".join(group)+":"+op+(":reverse" if reverse else ""),group,op,reverse)
    for name in VARIANTS:
        yield ("variant:"+name,(name,),"variant",False)
        yield ("variant:"+name+":reverse",(name,),"variant",True)
    yield ("baseline:always_asset",(),"always",False)
    yield ("baseline:cash",(),"cash",False)

CATALOGUE=tuple(catalogue())
RULES={rule[0]:rule for rule in CATALOGUE}


def decision(snapshot,rule):
    _,keys,op,reverse=rule
    if op=="always":return LONG
    if op=="cash":return WAIT
    values=[snapshot["variants" if op=="variant" else "families"].get(k) for k in keys]
    if any(v is None or type(v) is not int or v not in (-1,0,1) for v in values):return MISSING
    if op=="all": side=values[0] if all(v==values[0] for v in values) else 0
    elif op=="majority":
        groups={}
        for k,v in zip(keys,values):groups.setdefault(GROUPS[k],[]).append(v)
        votes=[sign(sum(v)) for v in groups.values()]
        positive,negative=votes.count(1),votes.count(-1)
        side=1 if positive>len(votes)/2 else -1 if negative>len(votes)/2 else 0
    else:side=values[0]
    if reverse:side=-side
    return LONG if side>0 else REDUCE if side<0 else WAIT


def coverage(snapshot):
    available=sum(decision(snapshot,r)!=MISSING for r in CATALOGUE)
    return {"registered":len(CATALOGUE),"evaluated":available,"missing":len(CATALOGUE)-available,
            "available_families":sum(v is not None for v in snapshot["families"].values())}
