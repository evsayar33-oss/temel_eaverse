import json
import tempfile
import unittest
from pathlib import Path
from datetime import datetime,timedelta,timezone
from usd_fiscal_context import context,sha,SCHEMA
T=datetime(2026,12,5,tzinfo=timezone.utc)

def sealed(d):return {**d,"sha256":sha(d)}
class Tests(unittest.TestCase):
    def test_publication_and_digest_boundaries(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"history/usd_fiscal_stablecoin";(root/"events").mkdir(parents=True)
            base={"schema":SCHEMA,"research_only":True,"paper_approved":False,"trade_authorized":False}
            row=sealed(base|{"observed_at":T.isoformat(),"status":"PARTIAL","features":{"flow_7d":5},"fiscal_context":{},"market_values":{},"missing":["DFF"]})
            summary=sealed(base|{"latest_event_sha256":row["sha256"],"first_observed_days":1,"registered_tracks":2,"pending_tracks":2,"tracks":[]})
            for p,v in [(root/"latest.json",row),(root/"events/2026-12-05-abc.json",row),(root/"summary.json",summary)]:p.write_text(json.dumps(v))
            x=context(d,T,"source")
            self.assertEqual(x["status"],"PARTIAL");self.assertFalse(x["trade_authorized"]);self.assertEqual(x["features"]["flow_7d"],5)
            self.assertEqual(context(d,T-timedelta(minutes=1),"source")["status"],"STALE_OR_FUTURE")
            self.assertEqual(context(d,T+timedelta(days=4),"source")["status"],"STALE_OR_FUTURE")
            self.assertEqual(context(d,T,"source",offline=True)["status"],"OFFLINE_NOT_REGISTERED")
            row["features"]["flow_7d"]=999;(root/"latest.json").write_text(json.dumps(row))
            self.assertEqual(context(d,T,"source")["status"],"UNVERIFIED_OR_MISSING")
if __name__=="__main__":unittest.main()
