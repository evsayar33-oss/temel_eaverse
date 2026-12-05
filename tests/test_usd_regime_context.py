import json,tempfile,unittest
from datetime import datetime,timezone
from pathlib import Path
from usd_regime_context import context,digest
T=datetime(2026,12,5,tzinfo=timezone.utc)
def seal(x):return {**x,'sha256':digest(x)}
class Tests(unittest.TestCase):
 def test_match_and_refuse(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d)/'history/usd_fiscal_stablecoin/regime_v2';(root/'events').mkdir(parents=True);aud=Path(d)/'decisions/usd';aud.mkdir(parents=True)
   b={'research_only':True,'trade_authorized':False,'paper_approved':False};r=seal(b|{'schema':'GCR.usd-regime.v2','observed_at':T.isoformat(),'status':'PARTIAL','regimes':{},'missing_features':['x'],'unresolved':{},'scenario_not_forecast':[]});s=seal(b|{'schema':'GCR.usd-regime.v2','latest_event_sha256':r['sha256'],'registered_tracks':10,'pending_tracks':2});a=seal(b|{'schema':'QS.usd-regime-audit.v2','status':'VERIFIED_RESEARCH_ONLY','checked_at':T.isoformat(),'source_event_sha256':r['sha256'],'source_summary_sha256':s['sha256'],'formula_checks':24});
   for p,x in [(root/'latest.json',r),(root/'summary.json',s),(root/'events/2026-12-05-x.json',r),(aud/'fiscal_regime_audit.json',a)]:p.write_text(json.dumps(x))
   self.assertEqual(context(d,d,T,'commit')['status'],'VERIFIED_RESEARCH_ONLY');self.assertFalse(context(d,d,T,'commit')['direction_authorized']);a=seal({k:v for k,v in a.items() if k!='sha256'}|{'source_event_sha256':'mismatch'});(aud/'fiscal_regime_audit.json').write_text(json.dumps(a));self.assertEqual(context(d,d,T,'commit')['status'],'WAITING_MATCHED_INDEPENDENT_AUDIT');self.assertEqual(context(d,d,T,'commit',True)['status'],'OFFLINE_NOT_REGISTERED')
if __name__=='__main__':unittest.main()
