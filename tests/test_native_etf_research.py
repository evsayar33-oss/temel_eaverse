import unittest
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace
from dataclasses import dataclass
from copy import deepcopy
from config import ASSETS,HORIZONS
from fusion import VERSION,FAMILIES,VARIANTS
from fusion_coverage import fresh_state,register
from native_etf_research import signal,collect,LANE

@dataclass(frozen=True)
class Cell:
    asset:str
    horizon:str
    evidence:dict

class NativeETF(unittest.TestCase):
    def test_exact_asof_and_no_gap_imputation(self):
        bars=[(0,100),(14400,102),(18000,103),(36000,1000)]
        r=signal(bars,4,15000,15000)
        self.assertEqual(r["side"],1)
        self.assertEqual(r["latest_ts"],14400)
        self.assertIsNone(signal(bars,4,20000,20000)) # latest has no exact prior
        self.assertIsNone(signal(bars,4,21000,15000)) # stale
        self.assertIsNone(signal([(14400,102)],4,15000,15000))

    def test_direct_unmapped_asset_and_original_untouched(self):
        now=datetime(2026,12,4,20,17,tzinfo=timezone.utc);ts=int(now.timestamp())-600
        cells=[Cell(a.symbol,h,{"fusion":{"version":VERSION,
               "families":{k:1 for k in FAMILIES},"variants":{k:1 for k in VARIANTS},
               "evidence":{}}}) for a in ASSETS for h in HORIZONS]
        before=deepcopy(cells)
        def prices(sym,start,end,interval):
            if sym!="DIA":return []
            return [(ts-24*3600,100),(ts-4*3600,102),(ts,103)]
        new,seen,receipts=collect(cells,now,prices,lambda:now+timedelta(seconds=30))
        self.assertEqual(cells,before)
        self.assertEqual(receipts["DIA/4S"]["side"],1)
        self.assertEqual(receipts["DIA/1G"]["side"],1)
        self.assertIsNone(receipts["SPY/4S"])
        reg=register(fresh_state(LANE),new,seen,"a"*40,None,"b"*40,LANE)
        dated={r[0] for r in reg["cells"] if r[3] is not None}
        self.assertEqual(dated,{"DIA/4S","DIA/1G"})
        self.assertTrue(all(x[0].startswith("native_etf_open_return:") for x in LANE.catalogue))
