"""Read-only verified context consumer. A missing/stale/mismatched QS receipt is never authorized."""
from datetime import datetime,timedelta
from pathlib import Path
import hashlib,json

def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def valid(x,schema):return x.get('schema')==schema and x.get('research_only') is True and x.get('trade_authorized') is False and x.get('paper_approved') is False and digest({k:v for k,v in x.items() if k!='sha256'})==x.get('sha256')
def context(radar_root,audit_root,observed_at,source_sha,offline=False):
 base={'research_only':True,'trade_authorized':False,'paper_approved':False,'direction_authorized':False,'source_sha':source_sha,'status':'UNVERIFIED_OR_MISSING'}
 if offline:return {**base,'status':'OFFLINE_NOT_REGISTERED'}
 if not radar_root or not audit_root:return base
 try:
  root=Path(radar_root)/'history/usd_fiscal_stablecoin/regime_v2';r=json.loads((root/'latest.json').read_bytes());s=json.loads((root/'summary.json').read_bytes());a=json.loads((Path(audit_root)/'decisions/usd/fiscal_regime_audit.json').read_bytes())
  if not valid(r,'GCR.usd-regime.v2') or not valid(s,'GCR.usd-regime.v2') or not valid(a,'QS.usd-regime-audit.v2'):return base
  if a.get('status')!='VERIFIED_RESEARCH_ONLY' or a.get('source_event_sha256')!=r['sha256'] or a.get('source_summary_sha256')!=s['sha256'] or s.get('latest_event_sha256')!=r['sha256']:return {**base,'status':'WAITING_MATCHED_INDEPENDENT_AUDIT'}
  source_time=datetime.fromisoformat(r['observed_at']);audit_time=datetime.fromisoformat(a['checked_at']);
  if not (source_time<=audit_time<=observed_at and observed_at-source_time<=timedelta(days=3) and source_time.utcoffset()==audit_time.utcoffset()==timedelta(0)):return {**base,'status':'STALE_OR_FUTURE'}
  if not any(json.loads(p.read_bytes())==r for p in (root/'events').glob(r['observed_at'][:10]+'-*.json')):return base
  return {**base,'status':'VERIFIED_RESEARCH_ONLY','source_status':r['status'],'source_event_sha256':r['sha256'],'source_summary_sha256':s['sha256'],'audit_sha256':a['sha256'],'observed_at':r['observed_at'],'audit_checked_at':a['checked_at'],'regimes':r['regimes'],'missing_features':r['missing_features'],'unresolved':r['unresolved'],'registered_tracks':s['registered_tracks'],'pending_tracks':s['pending_tracks'],'formula_checks':a['formula_checks'],'scenario_not_forecast':r['scenario_not_forecast'],'note':'Independent arithmetic + manifest only; no direction or trade authorization.'}
 except (OSError,ValueError,TypeError,KeyError,AttributeError):return base
