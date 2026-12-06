from datetime import datetime, timezone
from config import ASSETS, HORIZONS
from fusion import stamp, selected_flow, tier_direction

def inspect_sources(radar,tier,now=None):
    now=now or datetime.now(timezone.utc)
    issues=[]
    seen=stamp(radar.get("seen_at"))
    snapshot_current=bool(seen and 0<=(now-seen).total_seconds()<=7*86400)
    if not snapshot_current:issues.append("radar: güncel gözlem yok")
    records=((radar.get("continuity") or {}).get("assets") or {})
    if not records:issues.append("radar: varlık akışı yok")
    primary_missing=[];flow_missing=[];tier_missing=[]
    primary_current=0; flow_available=0; expected_flow=len(ASSETS)*5
    for a in ASSETS:
        if snapshot_current and (records.get(a.symbol) or {}).get("primary_usable") is True:
            primary_current+=1
        else:primary_missing.append(a.symbol)
        for h in HORIZONS:
            if h=="4S":continue # published daily observation is context, not 4h flow
            if selected_flow(radar,a.symbol,h,now)[0]:flow_available+=1
            else:flow_missing.append(f"{a.symbol}/{h}")
        if a.tier1_key:
            for h in ("4S","1G"):
                if not tier_direction(tier,a.tier1_key,h,now):tier_missing.append(f"{a.symbol}/{h}")
    if primary_missing:issues.append("radar: birincil akış doğrulanamadı: "+", ".join(primary_missing))
    if flow_missing:issues.append("radar: vade bazlı güncel veri eksik: "+", ".join(flow_missing))
    if tier_missing:issues.append("tier1: güncel varlık/vade yön kaydı eksik: "+", ".join(tier_missing))
    return {"status":"DEGRADED" if issues else "PASS","issues":issues,"checked_at":now.isoformat(),
            "primary_current":primary_current,"primary_expected":len(ASSETS),
            "flow_horizons_available":flow_available,"flow_horizons_expected":expected_flow,
            "flow_missing":flow_missing,"tier_missing":tier_missing}
