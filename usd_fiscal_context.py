"""Read-only, provenance-checked GCR USD fiscal context; never a trade factor."""
from datetime import datetime, timedelta
from pathlib import Path
import hashlib
import json

SCHEMA="GCR.usd-fiscal-stablecoin.v1"

def sha(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def verified(row):
    return (row.get("schema")==SCHEMA and row.get("research_only") is True
            and row.get("trade_authorized") is False and row.get("paper_approved") is False
            and sha({k:v for k,v in row.items() if k!="sha256"})==row.get("sha256"))

def context(radar_root, observed_at, source_sha, offline=False):
    base={"research_only":True,"trade_authorized":False,"paper_approved":False,
          "source_sha":source_sha,"status":"UNAVAILABLE","direction_authorized":False}
    if offline:return {**base,"status":"OFFLINE_NOT_REGISTERED"}
    if not radar_root:return base
    root=Path(radar_root)/"history/usd_fiscal_stablecoin"
    try:
        row=json.loads((root/"latest.json").read_bytes());summary=json.loads((root/"summary.json").read_bytes())
        if not verified(row) or not verified(summary) or summary["latest_event_sha256"]!=row["sha256"]:raise ValueError("integrity")
        t=datetime.fromisoformat(row["observed_at"])
        if t.utcoffset()!=timedelta(0) or t>observed_at or observed_at-t>timedelta(days=3):
            return {**base,"status":"STALE_OR_FUTURE","source_observed_at":row["observed_at"]}
        # Require immutable event matching source snapshot; do not copy all history.
        day=row["observed_at"][:10]
        if not any(json.loads(p.read_bytes())==row for p in (root/"events").glob(day+"-*.json")):
            raise ValueError("no original event")
        vals=row["market_values"]
        return {**base,"status":row["status"],"source_observed_at":row["observed_at"],
                "source_event_sha256":row["sha256"],"summary_sha256":summary["sha256"],
                "features":row["features"],"fiscal_context":row["fiscal_context"],
                "rate_and_fx_context":{k:vals[k] for k in ("bill_policy_spread_bp","term_10y_3m_bp","DFII10","DTWEXBGS","T10YIE") if k in vals},
                "missing":row["missing"],"first_observed_days":summary["first_observed_days"],
                "registered_tracks":summary["registered_tracks"],"pending_tracks":summary["pending_tracks"],
                "measured_track_count":sum(x.get("nonoverlap_matched_n",0)>0 for x in summary["tracks"]),
                "note":"Observational source context only; reserve scenarios not measured demand; not a new paper/live signal."}
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        return {**base,"status":"UNVERIFIED_OR_MISSING"}
