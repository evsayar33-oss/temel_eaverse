import unittest
from copy import deepcopy
from datetime import datetime,timezone
from dataclasses import dataclass
from publisher_agreement_research import inputs,source_pair,LANE
from fusion import VERSION,FAMILIES,VARIANTS
from fusion_coverage import encoded,signals

NOW=datetime(2026,12,14,12,tzinfo=timezone.utc)
STAMP="2026-12-14T11:00:00+00:00"
SESSION="2026-12-11"
TS=int(datetime(2026,12,11,20,30,tzinfo=timezone.utc).timestamp())

@dataclass(frozen=True)
class Cell:
    asset:str
    horizon:str
    evidence:dict

def candidate(p,v,day=SESSION):
    return {"symbol":"SPY","provider":p,"flow_asof":day,"status":"OBSERVED","stale":False,
            "provenance":{"units":"USD"},"daily_flow_usd":v}

def report(*rows):
    return {"seen_at":STAMP,"continuity":{"assets":{"SPY":{"candidates":list(rows)}}}}

def cell(asset="SPY",horizon="4S",ts=TS):
    mark={"latest_ts":ts,"prior_ts":ts-14400,"horizon":horizon}
    return Cell(asset,horizon,{"fusion":{"version":VERSION,"families":{k:1 for k in FAMILIES},
            "variants":{k:1 for k in VARIANTS},"evidence":{"completed_session_sgov_excess":{
                "asset":mark,"benchmark":dict(mark),"side":1}}}})

class PublisherAgreementTests(unittest.TestCase):
    def test_matched_local_lane_never_changes_original(self):
        r=report(candidate("ETFIQ_HISTORY",100),candidate("STATE_STREET_HISTORY",101))
        cells=[cell(),cell("SGOV"),cell("SPY","1H")];before=deepcopy(cells)
        adjusted,refs=inputs(cells,r,STAMP,NOW)
        self.assertEqual(cells,before)
        self.assertEqual(len(LANE.catalogue),16)
        self.assertEqual(signals(encoded(adjusted[0].evidence["fusion"]),LANE)[0].bit_count(),16)
        self.assertEqual(signals(encoded(adjusted[1].evidence["fusion"]),LANE)[0],0)
        self.assertEqual(signals(encoded(adjusted[2].evidence["fusion"]),LANE)[0],0)
        self.assertFalse(refs["SPY/4S"]["source"]["independent_upstream_proven"])
        self.assertEqual(refs["SPY/4S"]["source"]["factors"]["persistence"],1)

    def test_conflict_is_a_measured_distinct_case_not_missing(self):
        r=report(candidate("ETFIQ_HISTORY",-40),candidate("STATE_STREET_HISTORY",116))
        p=source_pair(r,"SPY",SESSION,NOW,STAMP)
        self.assertEqual(p["factors"],{"signed_z":0,"ewma_z":1,"acceleration":-1,"persistence":0})
        self.assertEqual(signals(encoded(inputs([cell()],r,STAMP,NOW)[0][0].evidence["fusion"]),LANE)[0].bit_count(),16)

    def test_future_duplicate_date_mismatch_and_unavailable_source_are_missing(self):
        a=candidate("ETFIQ_HISTORY",100);b=candidate("STATE_STREET_HISTORY",101)
        self.assertIsNone(source_pair(report(a,b,b),"SPY",SESSION,NOW,STAMP))
        self.assertIsNone(source_pair(report(a,{**b,"flow_asof":"2026-12-10"}),"SPY",SESSION,NOW,STAMP))
        self.assertIsNone(source_pair(report(a,b),"SPY",SESSION,NOW,"2026-12-15T12:00:00+00:00"))
        self.assertIsNone(source_pair(report(a,b),"SPY",SESSION,NOW,None))
        adjusted,_=inputs([cell(ts=TS-86400)],report(a,b),STAMP,NOW)
        self.assertEqual(signals(encoded(adjusted[0].evidence["fusion"]),LANE)[0],0)
