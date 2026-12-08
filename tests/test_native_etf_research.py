import unittest
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace
from dataclasses import dataclass
from copy import deepcopy
from config import ASSETS,HORIZONS
from fusion import VERSION,FAMILIES,VARIANTS
from fusion_coverage import fresh_state,register
from native_etf_research import signal,collect,LANE,scoped_report

@dataclass(frozen=True)
class Cell:
    asset:str
    horizon:str
    evidence:dict

class NativeETF(unittest.TestCase):
    def test_exact_asof_and_no_gap_imputation(self):
        # 15:30 ET Friday and exact 11:30 ET prior; a 16:00 ET terminal
        # quote is not a valid hourly opening mark.
        t=int(datetime(2026,12,4,20,30,tzinfo=timezone.utc).timestamp())
        bars=[(t-4*3600,100),(t,102),(t+1800,103),(t+86400,1000)]
        r=signal(bars,4,t+1800,t+1800)
        self.assertEqual(r["side"],1)
        self.assertEqual(r["latest_ts"],t)
        self.assertIsNone(signal(bars,4,t+7200,t+1800))
        self.assertIsNone(signal([(t,102)],4,t+1800,t+1800))
        self.assertIsNone(signal(bars+[(t,103)],4,t+1800,t+1800))

    def test_direct_unmapped_asset_and_original_untouched(self):
        now=datetime(2026,12,4,20,40,tzinfo=timezone.utc);ts=int(now.timestamp())-600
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

    def test_out_of_scope_horizons_not_counted_as_missing(self):
        def row(track):
            return {"track":track,"registered":216,"available_now":0,"missing_now":216,
                    "pending":0,"tested":0,"priced_method_windows":0}
        sums,md=scoped_report([row("DIA/4S"),row("DIA/1Y")])
        self.assertEqual(sums["registered"],216)
        self.assertNotIn("DIA/1Y",md)

    def test_relative_uses_exact_cash_pair_and_no_self_signal(self):
        from native_etf_research import relative_cells,RELATIVE_LANE,LANE
        cells=[Cell(sym,"4S",{"fusion":{"variants":{"price_momentum":1},"evidence":{}}}) for sym in ("SPY","DIA","SGOV")]
        a={"prior_ts":1,"latest_ts":14401,"hours":4,"return":.02}
        b=dict(a,**{"return":.03})
        receipts={"SPY/4S":a,"SGOV/4S":b,"DIA/4S":dict(a,latest_ts=14402)}
        old=deepcopy(cells)
        new,marks=relative_cells(cells,receipts)
        self.assertEqual(old,cells)
        self.assertEqual(marks["SPY/4S"]["side"],-1)
        self.assertIsNone(marks["DIA/4S"])
        self.assertIsNone(marks["SGOV/4S"])
        self.assertNotEqual(RELATIVE_LANE.catalogue_sha,LANE.catalogue_sha)

    def test_completed_session_is_distinct_and_weekend_is_not_24h(self):
        from native_etf_research import session_signal, session_relative, SESSION_LANE, RELATIVE_LANE, NY
        def session(day,base):
            return [(int(datetime(2026,12,day,h,30,tzinfo=NY).timestamp()),base+h) for h in range(9,16)]
        cutoff=int(datetime(2026,12,7,17,tzinfo=NY).timestamp())
        bars=session(4,100)+session(7,110)
        r=session_signal(bars,"1G",cutoff)
        self.assertEqual(r["hours"],72)
        self.assertGreater(r["return_value"],0)
        self.assertIsNone(signal(bars,24,cutoff,cutoff))
        self.assertIsNone(session_signal(bars[:-1],"1G",cutoff))
        self.assertEqual(session_signal(bars,"4S",cutoff)["hours"],4)
        self.assertIsNone(session_relative(r,dict(r,latest_ts=r["latest_ts"]+3600)))
        self.assertNotEqual(SESSION_LANE.catalogue_sha,RELATIVE_LANE.catalogue_sha)
        self.assertIsNone(session_signal(bars+[bars[-1]],"4S",cutoff))
        # An unfinished Monday afternoon does not become a completed session.
        earlier=int(datetime(2026,12,7,14,tzinfo=NY).timestamp())
        self.assertEqual(session_signal(bars,"4S",earlier)["latest_ts"],bars[6][0])

    def test_session_relative_full_matrix_preserves_factors(self):
        from native_etf_research import session_inputs, SESSION_LANE, NY
        from fusion_coverage import fresh_state,register
        now=datetime(2026,12,8,8,tzinfo=NY)
        cells=[Cell(a.symbol,h,{"fusion":{"version":VERSION,
               "families":{k:1 for k in FAMILIES},"variants":{k:1 for k in VARIANTS},"evidence":{}}})
               for a in ASSETS for h in HORIZONS]
        before=deepcopy(cells)
        rows={}
        for sym in [a.symbol for a in ASSETS]:
            rows[sym]=[(int(datetime(2026,12,day,h,30,tzinfo=NY).timestamp()),100+day+h*(1 if sym=="SGOV" else 2))
                      for day in (4,7) for h in range(9,16)]
        adjusted,marks=session_inputs(cells,rows,int(now.timestamp()))
        self.assertEqual(before,cells)
        self.assertEqual(sum(m is not None for m in marks.values()),22)
        self.assertIsNone(marks["SGOV/4S"])
        reg=register(fresh_state(SESSION_LANE),adjusted,now,"a"*40,None,"b"*40,SESSION_LANE)
        self.assertEqual(len([r for r in reg["cells"] if r[3] is not None]),22)
