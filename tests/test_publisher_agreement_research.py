import unittest
from copy import deepcopy
from datetime import datetime,timezone
from dataclasses import dataclass
from publisher_agreement_research import factors,inputs,LANE
from fusion import VERSION,FAMILIES,VARIANTS
from fusion_coverage import encoded,signals

NOW=datetime(2026,12,14,12,tzinfo=timezone.utc)
SEEN="2026-12-14T11:00:00+00:00"
DAY="2026-12-11"
@dataclass(frozen=True)
class Cell:
    asset:str
    horizon:str
    evidence:dict

def candidate(p,raw,day=DAY):
    return {"provider":p,"symbol":"SPY","status":"OBSERVED","stale":False,"flow_asof":day,
            "daily_flow_usd":raw*1e6,"provenance":{"units":"USD"},"horizons":{"1H":{
             "adaptive_version":"adaptive-flow-v2.0","adaptive_source_digest":"a"*64 if p=="ETFIQ_HISTORY" else "b"*64,
             "pressure_start":"2026-12-04","pressure_end":day,"directional_sessions":5,
             "adaptive_features":{"source_end":day,"raw":raw,"raw_only_v1":{"raw":raw,"robust":2,"ewma":2,"rank":90,"persistence":.8}},
             "adaptive_methods":{"UNTRUSTED_LABEL":"SELL"}}}}

def report(*rows):return {"seen_at":SEEN,"continuity":{"assets":{"SPY":{"candidates":list(rows)}}}}

class PeerAgreementTests(unittest.TestCase):
    def test_alignment_and_no_outcome_import(self):
        a,b=candidate("ETFIQ_HISTORY",10),candidate("STATE_STREET_HISTORY",12)
        r=report(a,b)
        f=factors(r,"SPY",SEEN,NOW)
        self.assertEqual(list(f["votes"].values()),[1]*5)
        self.assertFalse(f["independent_upstream_proven"])
        self.assertNotIn("adaptive_methods",str(f))
        b["flow_asof"]="2026-12-10"
        self.assertFalse(factors(r,"SPY",SEEN,NOW))
        self.assertFalse(factors(report(a), "SPY",SEEN,NOW))
        self.assertFalse(factors(report(a,candidate("STATE_STREET_HISTORY",2)), "SPY","2026-12-14T13:00:00+00:00",NOW))

    def test_conflict_and_local_independent_signals(self):
        r=report(candidate("ETFIQ_HISTORY",10),candidate("STATE_STREET_HISTORY",-12))
        self.assertEqual(factors(r,"SPY",SEEN,NOW)["votes"]["daily_direction"],0)
        ref={"asset":{"latest_ts":int(datetime(2026,12,11,20,30,tzinfo=timezone.utc).timestamp())}}
        cell=Cell("SPY","4S",{"fusion":{"version":VERSION,"families":{k:1 for k in FAMILIES},
                "variants":{k:1 for k in VARIANTS},"evidence":{"completed_session_sgov_excess":ref}}})
        original=deepcopy(cell)
        out,refs=inputs([cell],report(candidate("ETFIQ_HISTORY",10),candidate("STATE_STREET_HISTORY",12)),SEEN,NOW)
        self.assertEqual(cell,original)
        self.assertEqual(signals(encoded(out[0].evidence["fusion"]),LANE)[0].bit_count(),20)
        self.assertTrue(refs["SPY/4S"]["source"])
        ref["asset"]["latest_ts"]-=86400
        out,_=inputs([cell],r,SEEN,NOW)
        self.assertEqual(signals(encoded(out[0].evidence["fusion"]),LANE)[0],0)
