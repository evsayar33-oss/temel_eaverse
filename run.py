from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from functools import lru_cache
from datetime import datetime, timezone
import sys
import os

from usd_fiscal_context import context as usd_fiscal_context
from usd_regime_context import context as usd_regime_context
from engine import build_matrix, summary, observed_market_regime
from sources import load_bundle, git_sha
from storage import persist, load_latest
from orchestrator import build_research_controls
from fusion import source, VERSION, CATALOGUE
from fusion_forward import register, settle
from fusion_evaluate import evaluate
from archive_replay import replay, REPLAY_SCHEMA
from status_report import write as write_status
from fusion_coverage import run as coverage_run
from forward import _prices
from fusion_cross import CROSS, ROOT as CROSS_ROOT, REPORT as CROSS_REPORT


def superlab(path):
    if not path:
        return None
    sys.path.insert(0,str(path.resolve()))
    from research.portfolio_qualification.eaverse_bridge import reproduce_pbo,reproduce_dsr
    from research.portfolio_qualification.robustness import review
    return {"sha":git_sha(path),"pbo":reproduce_pbo,"dsr":reproduce_dsr,"review":review}


def atomic(path,payload):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
    os.replace(tmp,path)


def cross_summary(cells, observed_at, source_sha, tier_sha, engine_sha, *, offline, prices):
    result = {"report": CROSS_REPORT.as_posix(), "catalogue_sha": CROSS.catalogue_sha,
              "research_only": True, "paper_approved": False, "live_allowed": False,
              "offline": offline}
    if offline:
        return result | {"status": "CROSS_OFFLINE", "reason": "Cross research is not run on fixtures"}
    try:
        tracks = coverage_run(cells, observed_at, source_sha, tier_sha, engine_sha,
                              price_reader=prices, root=CROSS_ROOT, report_path=CROSS_REPORT, lane=CROSS)
        if not tracks:
            raise ValueError("cross coverage produced no tracks")
        fields = ("registered", "available_now", "missing_now", "pending", "tested", "priced_method_windows")
        return result | {"status": "CROSS_OBSERVED",
                         "totals": {key: sum(row[key] for row in tracks) for key in fields}}
    except Exception as exc:
        # A research failure is not a zero observation and may not stop legacy publication.
        # Avoid putting arbitrary provider details or credentials into the committed snapshot.
        reason = "Cross observation or report failed (" + type(exc).__name__[:64] + ")"
        logging.getLogger(__name__).warning("CROSS_UNVERIFIED: %s", reason)
        return result | {"status": "CROSS_UNVERIFIED", "reason": reason}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixtures", type=Path)
    parser.add_argument("--radar-dir", type=Path)
    parser.add_argument("--tier-dir", type=Path)
    parser.add_argument("--superlab-dir", type=Path)
    parser.add_argument("--regime-audit-dir", type=Path)
    parser.add_argument("--exporter-dir", type=Path)
    parser.add_argument("--offline", action="store_true", help="Never register or settle synthetic/local fixtures")
    parser.add_argument("--as-of", help="Fixed timestamp for offline reproduction only")
    args = parser.parse_args()
    bundle,tier=load_bundle(args.fixtures,args.radar_dir,args.tier_dir,args.exporter_dir)
    offline=args.offline or args.fixtures is not None
    if args.as_of and not offline:parser.error("--as-of requires offline mode")
    observed_at=datetime.fromisoformat(args.as_of.replace("Z","+00:00")) if args.as_of else datetime.now(timezone.utc)
    if observed_at.tzinfo is None:parser.error("timezone required")
    radar,_=source(bundle,"rotation",observed_at,7)
    cells=build_matrix(radar,tier,observed_at=observed_at,bundle=bundle)
    engine_sha=git_sha(Path(__file__).parent) if not offline else None
    # Each coverage lane still batches by symbol/interval. Identical read-only
    # price queries share a per-run cache; no older price is reused as current.
    prices=lru_cache(maxsize=64)(_prices)
    coverage_tracks=coverage_run(cells,observed_at,bundle.get('source_sha'),tier.get('_source_sha'),engine_sha,
                                 fixture=offline,price_reader=prices)
    settled=0 if offline else settle(observed_at)
    registered=register(cells,observed_at,source_sha=bundle.get("source_sha"),
                        tier_sha=tier.get("_source_sha"),engine_sha=engine_sha,
                        fixture=offline)
    research={"version":VERSION,"registered_methods":len(CATALOGUE),"tracks":[],"decision_count":0,"outcome_count":0,"paper_approved":False,"live_allowed":False} if offline else evaluate(qs=superlab(args.superlab_dir),now=observed_at)
    replay_path=Path("state/fusion_replay.json")
    archived=json.loads(replay_path.read_text()) if replay_path.exists() else {}
    if (not offline and args.radar_dir and (archived.get("schema")!=REPLAY_SCHEMA or
            archived.get("as_of","")[:10]!=observed_at.date().isoformat())):
        archived=replay(args.radar_dir,tier,bundle["source_sha"],observed_at)
        replay_path.parent.mkdir(exist_ok=True)
        atomic(replay_path,archived)
    meta=summary(cells)|{"source_as_of":radar.get("seen_at"),"observed_at":observed_at.isoformat(),
                         "market_regime":observed_market_regime(radar,observed_at),
                         "fusion_version":VERSION,"fusion_registered":registered,"fusion_settled":settled,
                         "source_sha":bundle.get("source_sha"),"tier_sha":tier.get("_source_sha"),
                         "source_manifest":{k:{kk:vv for kk,vv in v.items() if kk!="data"} for k,v in bundle.get("sources",{}).items()},
                         "source_unavailable":bundle.get("unavailable",{}),"offline":offline}
    persist(cells,meta)
    latest=load_latest()
    latest["controls"]=build_research_controls(radar,tier,cells,latest.get("methods",[]),observed_at)
    latest["controls"]["promotion"]={"status":"RESEARCH_ONLY","reason":"Only locked matched holdouts can request independent review; no automatic live/paper approval"}
    latest["fusion_research"]=research
    latest["coverage_forward"]={"tracks":coverage_tracks or [],"research_only":True,"offline":offline}
    latest["coverage_cross"]=cross_summary(cells,observed_at,bundle.get("source_sha"),tier.get("_source_sha"),
                                          engine_sha,offline=offline,prices=prices)
    latest["native_etf_research"]={"status":"OFFLINE","research_only":True}
    if not offline:
        try:
            from native_etf_research import observe as observe_native
            latest["native_etf_research"]=observe_native(cells,observed_at,bundle.get("source_sha"),
                tier.get("_source_sha"),engine_sha,prices,daily_context=source(bundle,"adaptive",observed_at,7),
                agreement_context=source(bundle,"rotation",observed_at,7))
        except Exception as exc:
            latest["native_etf_research"]={"status":"UNVERIFIED","research_only":True,
                                           "reason":type(exc).__name__}
    latest["archive_replay"]={k:v for k,v in archived.items() if k!="tracks"}
    macro_context,_=source(bundle,"macro",observed_at,10)
    latest["source_context"]={"macro_expectations":macro_context.get("expectations",{}),
                              "note":"Published level/snapshot context only; not a tested directional change unless specified in the factor."}
    latest["source_context"]["usd_fiscal_stablecoin"]=usd_fiscal_context(args.radar_dir,observed_at,bundle.get("source_sha"),offline=offline)
    latest["source_context"]["usd_regime_v2"]=usd_regime_context(args.radar_dir,args.regime_audit_dir,observed_at,bundle.get("source_sha"),offline=offline)
    latest["methods_legacy_archive"]=latest.pop("methods")
    from fusion import FAMILIES
    latest["methods"]= [{"method_id":family,"status":"REGISTERED_FAMILY_SHADOW_ONLY"} for family in FAMILIES]
    atomic(Path("state/latest.json"),latest)
    if not offline:write_status(latest,archived)
    # Full evidence remains in the immutable observation ledger. The current
    # report includes independent receipt and compact method-level results.
    print(meta | {"registered_methods":len(CATALOGUE),"tracks":len(research["tracks"]) })


if __name__=="__main__":
    main()

