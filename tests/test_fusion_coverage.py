from datetime import datetime, timezone, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json
import unittest

from config import ASSETS, HORIZONS
from fusion import CATALOGUE, FAMILIES, VARIANTS, VERSION
import fusion_coverage as cv

NOW=datetime(2026,12,1,12,tzinfo=timezone.utc)
SHA=("a"*40,"b"*40,"c"*40)

def matrix(macro=None):
    f=dict.fromkeys(FAMILIES)
    f.update(flow=1,macro=macro)
    return [SimpleNamespace(asset=a.symbol,horizon=h,evidence={"fusion":{
        "version":VERSION,"families":f,"variants":dict.fromkeys(VARIANTS),"evidence":{}}})
            for a in ASSETS for h in HORIZONS]

def details(state, key, method):
    return next(x for x in cv.method_details(state,key) if x["method"]==method)

class Coverage(unittest.TestCase):
    def test_entire_catalogue_rechecked_and_late_data_opens_new_window(self):
        state=cv.fresh_state()
        event=cv.register(state,matrix(),NOW,*SHA)
        cv.apply(state,{"schema":cv.SCHEMA_ID,"catalogue_sha":cv.CATALOGUE_SHA,**event})
        self.assertEqual(len(state["tracks"]),72)
        self.assertEqual(sum(r["registered"] for r in cv.summary(state)),72*len(CATALOGUE))
        track="SPY/1Y"; key="flow+macro:all"
        old=details(state,track,key)
        self.assertFalse(old["available_now"])
        self.assertFalse(old["pending"])
        self.assertEqual(old["missing_factors"],["macro"])
        self.assertEqual(old["priced_windows"],0)
        self.assertIsNone(old["mean_excess_by_cost_bps"]["20"])
        self.assertTrue(details(state,track,"flow:all")["pending"])
        event2=cv.register(state,matrix(1),NOW+timedelta(hours=4),*SHA)
        cv.apply(state,{"schema":cv.SCHEMA_ID,"catalogue_sha":cv.CATALOGUE_SHA,**event2})
        new=details(state,track,key)
        self.assertTrue(new["pending"])
        self.assertTrue(new["ever_available"])
        self.assertEqual(len(state["tracks"][track]["pending"]),2)
        self.assertEqual(sum(len(x["missing_factors"]) for x in cv.method_details(state,track) if not x["available_now"])>0, True)
        # Repeated observation with same factors does not duplicate pending methods.
        event3=cv.register(state,matrix(1),NOW+timedelta(hours=8),*SHA)
        self.assertTrue(all(x[3] is None for x in event3["cells"]))

    def test_settlement_frozen_values_costs_and_retry_after_failed_prices(self):
        state=cv.fresh_state()
        event=cv.register(state,matrix(1),NOW,*SHA)
        cv.apply(state,{"schema":cv.SCHEMA_ID,"catalogue_sha":cv.CATALOGUE_SHA,**event})
        track="SPY/4S"
        row=state["tracks"][track]["pending"][0]
        start=row["observed_ts"]+1
        marks={start+3600*i:100+float(i) for i in range(5)}
        cash={t:100.0 for t in marks}
        outcome=cv.settle_one(row,marks,cash,start+14400)
        event={"schema":cv.SCHEMA_ID,"catalogue_sha":cv.CATALOGUE_SHA,
               "kind":"settlement","outcomes":[[track,outcome]]}
        cv.apply(state,event)
        d=details(state,track,"flow+macro:all")
        self.assertEqual(d["priced_windows"],1)
        self.assertAlmostEqual(d["mean_excess_by_cost_bps"]["20"],.038)
        self.assertEqual(d["risk_asset_reference_fraction"],1.)
        self.assertEqual(d["cash_reference_windows"],0)
        rev=details(state,track,"flow+macro:all:reverse")
        self.assertEqual(rev["risk_asset_reference_fraction"],0.)
        self.assertEqual(rev["cash_reference_windows"],1)
        self.assertAlmostEqual(d["mean_excess_by_cost_bps"]["40"],.036)
        self.assertFalse(d["pending"])
        self.assertEqual(details(state,track,"flow+macro:all:reverse")["mean_excess_by_cost_bps"]["20"],0)
        # Missing result is not priced or zero. It frees only its own window.
        track2="QQQ/4S"
        r2=state["tracks"][track2]["pending"][0]
        fail=cv.settle_one(r2,{}, {},start+20*86400)
        cv.apply(state,{"schema":cv.SCHEMA_ID,"catalogue_sha":cv.CATALOGUE_SHA,
                        "kind":"settlement","outcomes":[[track2,fail]]})
        d2=details(state,track2,"flow+macro:all")
        self.assertEqual(d2["unpriceable_windows"],1)
        self.assertEqual(d2["priced_windows"],0)
        self.assertIsNone(d2["mean_excess_by_cost_bps"]["20"])
        nxt=cv.register(state,matrix(1),NOW+timedelta(days=21),*SHA)
        cv.apply(state,{"schema":cv.SCHEMA_ID,"catalogue_sha":cv.CATALOGUE_SHA,**nxt})
        self.assertTrue(details(state,track2,"flow+macro:all")["pending"])

    def test_no_fixture_writes_and_journal_recovery(self):
        with TemporaryDirectory() as td:
            root=Path(td)/"coverage"; report=Path(td)/"COVERAGE.md"
            self.assertIsNone(cv.run(matrix(),NOW,*SHA,root=root,report_path=report,fixture=True))
            self.assertFalse(root.exists())
            cv.run(matrix(),NOW,*SHA,root=root,report_path=report,
                   price_reader=lambda *a: self.fail("No matured window yet"))
            state=cv.restore(root)
            self.assertEqual(state["observed_at"],int(NOW.timestamp()))
            self.assertTrue(report.exists())
            before=(root/"report.json").read_text()
            cv.run(matrix(),NOW,*SHA,root=root,report_path=report)
            self.assertEqual(before,(root/"report.json").read_text())
            (root/"report.json").unlink()
            self.assertEqual(cv.restore(root),state)
            self.assertFalse(state["selection_permitted"])
            self.assertFalse(state["paper_approved"])
            self.assertFalse(state["live_allowed"])

    def test_all_mask_groups_partition_catalogue(self):
        state=cv.fresh_state()
        event=cv.register(state,matrix(1),NOW,*SHA)
        cv.apply(state,{"schema":cv.SCHEMA_ID,"catalogue_sha":cv.CATALOGUE_SHA,**event})
        for row in cv.summary(state):
            self.assertEqual(row["available_now"]+row["missing_now"],row["registered"])
            self.assertEqual(row["tested"]+row["never_tested"],row["registered"])
        for t in state["tracks"].values():
            seen=0
            for bits,*_ in t["groups"]:
                m=cv.mask(bits)
                self.assertFalse(seen&m)
                seen|=m
            self.assertEqual(seen,cv.ALL)
