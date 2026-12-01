from datetime import datetime, timezone
from fusion import stamp

def inspect_sources(radar,tier):
    now=datetime.now(timezone.utc)
    issues=[]
    seen=stamp(radar.get("seen_at"))
    if not seen or not 0<=(now-seen).total_seconds()<=7*86400:issues.append("radar: güncel gözlem yok")
    if not ((radar.get("continuity") or {}).get("assets") or {}):issues.append("radar: varlık akışı yok")
    if not tier.get("calls"):issues.append("tier1: varlığa özel yön kaydı yok")
    return {"status":"DEGRADED" if issues else "PASS","issues":issues,"checked_at":now.isoformat()}
