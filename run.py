from __future__ import annotations

import argparse
from pathlib import Path
from datetime import datetime, timezone

from engine import build_matrix, summary, observed_market_regime
from forward import settle_forward
from sources import load_sources
from storage import persist
from orchestrator import build_research_controls
from storage import load_latest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixtures", type=Path)
    args = parser.parse_args()
    radar, tier = load_sources(args.fixtures)
    observed_at = datetime.now(timezone.utc)
    cells = build_matrix(radar, tier, observed_at=observed_at)
    settled = settle_forward()
    metadata = summary(cells) | {"source_as_of": max(cell.as_of for cell in cells),
                                 "observed_at": observed_at.isoformat(),
                                 "market_regime": observed_market_regime(radar, observed_at)}
    metadata["forward_results_added"] = settled
    persist(cells, metadata)
    latest = load_latest()
    latest["controls"] = build_research_controls(radar, tier, cells, latest.get("methods", []))
    import json
    Path("state/latest.json").write_text(json.dumps(latest, ensure_ascii=False, indent=2) + "\n")
    Path("state/superlab_package.json").write_text(json.dumps(latest["controls"]["superlab_package"], ensure_ascii=False, indent=2) + "\n")
    print(metadata)


if __name__ == "__main__":
    main()

