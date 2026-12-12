from __future__ import annotations

import json
import os
import hashlib
from pathlib import Path

from models import Cell
from methods import compare_methods


STATE_DIR = Path("state")


def iter_records(path: Path):
    if path.exists():
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    yield json.loads(line)


def last_record(path: Path):
    """Read only the last nonempty line, with bounded blocks and linear IO."""
    if not path.exists():
        return None
    with path.open("rb") as handle:
        pos=handle.seek(0,os.SEEK_END)
        pieces=[]
        while pos:
            n=min(pos,65536);pos-=n;handle.seek(pos)
            chunk=handle.read(n)
            end=len(chunk)
            if not pieces:
                end=len(chunk.rstrip(b" \t\r\n"))
                if not end:continue
            chunk=chunk[:end]
            at=chunk.rfind(b"\n")
            if at>=0:
                pieces.append(chunk[at+1:])
                return json.loads(b"".join(reversed(pieces)))
            pieces.append(chunk)
        return json.loads(b"".join(reversed(pieces))) if pieces else None


def persist(cells: list[Cell], metadata: dict) -> None:
    STATE_DIR.mkdir(exist_ok=True)
    history = STATE_DIR / "forward_ledger.jsonl"
    payload = {"metadata": metadata, "cells": [cell.to_dict() for cell in cells],
               "methods": compare_methods(iter_records(history))}
    target = STATE_DIR / "latest.json"
    temporary = STATE_DIR / "latest.tmp"
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    os.replace(temporary, target)
    evidence = [{"asset": c.asset, "horizon": c.horizon, "as_of": c.as_of,
                 "evidence": c.evidence} for c in cells]
    fingerprint = hashlib.sha256(
        json.dumps({"cells": evidence, "market_regime": metadata.get("market_regime")},
                   ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()
    ledger = STATE_DIR / "observations.jsonl"
    previous = (last_record(ledger) or {}).get("fingerprint", "")
    if fingerprint != previous and not metadata.get("offline") and not metadata.get("fusion_version"):
        record = {"fingerprint": fingerprint, "metadata": metadata,
                  "cells": [cell.to_dict() for cell in cells]}
        with ledger.open("a") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")


def load_latest() -> dict:
    path = STATE_DIR / "latest.json"
    return json.loads(path.read_text()) if path.exists() else {"metadata": {}, "cells": []}

