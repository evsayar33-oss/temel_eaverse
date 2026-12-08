import unittest
from copy import deepcopy
from datetime import datetime,timezone
from dataclasses import dataclass

@dataclass(frozen=True)
class Cell:
    asset:str
    horizon:str
    evidence:dict
from daily_session_research import inputs,LANE
from fusion import VERSION,FAMILIES,VARIANTS
from fusion_coverage import encoded,signals

class DailySessionResearch(unittest.TestCase):
    def test_exact_symbol_date_distinct_formulas_and_catalogue(self):
        now=datetime(2026,12,8,tzinfo=timezone.utc)
        cells=[Cell(sym,"4S",{"fusion":{"version":VERSION,"families":{k:1 for k in FAMILIES},
                 "variants":{k:1 for k in VARIANTS},"evidence":{"completed_session_sgov_excess":{"side":1}}}})
               for sym in ("SPY","QQQ","SGOV")]
        before=deepcopy(cells)
        f={"schema":"ETFIQ_DAILY_FLOW_CONTEXT_V1","status":"OBSERVED","source":"ETFIQ","source_date":"2026-12-07",
            "source_digest":"a"*64,"signed_raw_z":2.0,"ewma_raw_z":-.5,"same_date_z_rank_signed":.8,
            "same_date_rank_count":3}
        report={"assets":[{"symbol":"SPY","source_status":"OBSERVED","flow_asof":"2026-12-07","daily_research_context":f},
                          {"symbol":"QQQ","source_status":"OBSERVED","flow_asof":"2026-12-06","daily_research_context":f}]}
        adjusted,refs=inputs(cells,report,now,now.isoformat())
        self.assertEqual(cells,before)
        self.assertEqual(adjusted[0].evidence["fusion"]["variants"]["signed_z"],1)
        self.assertEqual(adjusted[0].evidence["fusion"]["variants"]["ewma_z"],0)
        self.assertIsNone(adjusted[0].evidence["fusion"]["variants"]["cross_rank"])
        self.assertIsNone(adjusted[1].evidence["fusion"]["variants"]["signed_z"])
        self.assertIsNone(adjusted[2].evidence["fusion"]["variants"]["signed_z"])
        self.assertEqual(signals(encoded(adjusted[0].evidence["fusion"]),LANE)[0].bit_count(),8)
        self.assertEqual(len(LANE.catalogue),28)
