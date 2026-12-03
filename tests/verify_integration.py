"""Checks of a real, pinned source snapshot; no fabricated returns."""
import json
from pathlib import Path
p=json.loads(Path("state/latest.json").read_text())
assert len(p["cells"])==72
assert set(p["metadata"]["source_manifest"])=={"rotation","macro","native","adaptive"}
assert p["fusion_research"]["registered_methods"]==2126
assert p["fusion_research"]["decision_count"]==0
assert not Path("state/fusion_decisions.jsonl").exists()
assert not Path("state/fusion_outcomes.jsonl").exists()
assert not Path("state/coverage_cross_v1").exists()
assert not Path("COVERAGE_CROSS.md").exists()
assert p["coverage_cross"]["offline"] and p["coverage_cross"]["status"] == "CROSS_OFFLINE"
assert "totals" not in p["coverage_cross"]
assert sum(c["evidence"]["fusion_coverage"]["evaluated"] for c in p["cells"])>10000
assert any(c["evidence"]["tier1"].get("side") in (-1,1) for c in p["cells"])
for c in p["cells"]:
    assert c["tier1_hit"] is None and c["tier1_n"]==0
    if (c["flow_usd_m"] or 0)<0:
        assert all(m["signal"]!="LONG_CANDIDATE" for m in c["evidence"]["methods"] if m["method_id"]=="flow_percentile")
print("72 real frozen source cells, valid scope, no fabricated forward evidence")
