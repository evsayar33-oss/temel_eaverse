"""Read coherent checked-out source snapshots. No network history reconstruction."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any
import subprocess
import sys
import requests
from datetime import datetime, timezone
from fusion import digest, stamp

from config import RADAR_URL

TIER_LEDGER_URL = "https://raw.githubusercontent.com/evsayar33-oss/tier1_quant_terminal/audit/30d-evidence/independent_audit/ledger.json"


class SourceError(RuntimeError):
    pass


def fetch_json(url: str, timeout: int = 25) -> dict[str, Any]:
    response = requests.get(url, timeout=timeout, headers={"User-Agent": "temel-eaverse/0.2"})
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict):
        raise SourceError("JSON object expected")
    return data


def git_sha(path):
    return subprocess.check_output(["git","-C",str(path),"rev-parse","HEAD"],text=True).strip()


def load_bundle(fixtures=None, radar_dir=None, tier_dir=None, exporter_dir=None):
    if fixtures:
        bundle=json.loads((fixtures/"bundle.json").read_text())
        tier=json.loads((fixtures/"tier.json").read_text())
        return bundle,tier
    if radar_dir:
        sha=git_sha(radar_dir)
        import importlib.util
        code=(exporter_dir or radar_dir)/"research_export.py"
        spec=importlib.util.spec_from_file_location("gcr_evidence_export",code)
        mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
        bundle=mod.export(radar_dir,sha)
        if bundle.get("schema")!="GCR_CAPITAL_EVIDENCE_V1" or bundle.get("source_sha")!=sha:
            raise SourceError("Wrong Radar contract")
    else:
        # Legacy local direct mode: only rotation, explicitly unpinned; no
        # qualification. Scheduled workflow uses exact repository snapshots.
        bundle={"schema":"GCR_CAPITAL_EVIDENCE_V1","source_sha":None,"sources":{},"unavailable":{}}
        try:
            r=fetch_json(RADAR_URL)
            bundle["sources"]["rotation"]={"data":r,"sha256":digest(r),"observed_at":r["seen_at"]}
        except (requests.RequestException,ValueError,KeyError,SourceError):
            bundle["unavailable"]["rotation"]="FETCH_FAILED"
    if tier_dir:
        tier=json.loads((tier_dir/"independent_audit/ledger.json").read_text())
        tier["_source_sha"]=git_sha(tier_dir)
    else:
        try:tier=fetch_json(TIER_LEDGER_URL)
        except (requests.RequestException,ValueError,SourceError):tier={}
    return bundle,tier


def load_sources(fixtures=None):
    """Compatibility for old offline callers; not active research runner."""
    if fixtures and (fixtures/"radar.json").exists():
        return json.loads((fixtures/"radar.json").read_text()),json.loads((fixtures/"tier.json").read_text())
    bundle,tier=load_bundle(fixtures)
    return (bundle.get("sources",{}).get("rotation",{}).get("data",{}),tier)
