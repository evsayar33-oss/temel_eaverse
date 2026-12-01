from datetime import datetime,timezone

SOURCE_REGISTRY={
 "radar_primary":{"role":"flow_and_macro","provider":"Global Capital Radar"},
 "tier1":{"role":"asset_direction_not_entry_permission","provider":"Tier-1 ledger"},
 "forward_price":{"role":"REFERENCE_ONLY","provider":"Yahoo Chart"},
 "superlab":{"role":"pinned_independent_math_not_official_accept","provider":"Quant Superlab"},
}

def corroborate(radar,tier):
    secondary=radar.get("secondary_flow") or {}
    comparisons=int(secondary.get("same_date_comparisons") or 0)
    issues=[]
    if not comparisons:issues.append("aynı tarihli bağımsız akış karşılaştırması yok")
    if not tier.get("calls"):issues.append("Tier-1 varlık yön gözlemi yok")
    # Same-direction cross-source evidence is not verification of ETF cash amounts.
    return {"status":"PARTIAL" if issues else "COMPARISONS_AVAILABLE_NOT_INDEPENDENT_ACCEPT",
            "issues":issues,"secondary_observations":int(secondary.get("observed") or 0),
            "same_date_comparisons":comparisons,"checked_at":datetime.now(timezone.utc).isoformat(),"sources":SOURCE_REGISTRY}

def superlab_package(cells,methods,metadata):
    return {"schema_version":2,"purpose":"read_only_not_official_accept","metadata":metadata,
            "asset_horizon_count":len(cells),"methods_count":len(methods)}
