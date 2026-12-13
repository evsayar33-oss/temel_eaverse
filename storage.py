from __future__ import annotations

import json
import os
import hashlib
import gzip
import re
import tempfile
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


# Each new observation is an immutable independently restorable segment.
# Legacy JSONL remains the initial history; no existing observation is rewritten.
SEGMENT = re.compile(r"(\\d{12})-([a-f0-9]{64})\\.json(?:\\.gz)?")
MAX_OBSERVATION_BYTES = 32 * 1024 * 1024

def observation_segments(root):
    folder=Path(root)/"observation_segments"
    if not folder.exists():return []
    paths=sorted(folder.iterdir())
    for i,p in enumerate(paths,1):
        m=SEGMENT.fullmatch(p.name)
        if p.is_symlink() or not p.is_file() or not m or int(m[1])!=i:
            raise ValueError("observation segment continuity")
    return paths

def read_observation_segment(path):
    m=SEGMENT.fullmatch(path.name)
    if not m or path.is_symlink():raise ValueError("observation segment identity")
    opener=gzip.open if path.suffix==".gz" else open
    with opener(path,"rb") as f:raw=f.read(MAX_OBSERVATION_BYTES+1)
    if len(raw)>MAX_OBSERVATION_BYTES or hashlib.sha256(raw).hexdigest()!=m[2]:
        raise ValueError("observation segment integrity")
    return json.loads(raw)

def iter_observations(root):
    yield from iter_records(Path(root)/"observations.jsonl")
    for path in observation_segments(root):yield read_observation_segment(path)

def last_observation(root):
    paths=observation_segments(root)
    return read_observation_segment(paths[-1]) if paths else last_record(Path(root)/"observations.jsonl")

def append_observation(root,record):
    root=Path(root);paths=observation_segments(root)
    folder=root/"observation_segments";folder.mkdir(parents=True,exist_ok=True)
    raw=(json.dumps(record,ensure_ascii=False,sort_keys=True)+"\n").encode()
    if not 0<len(raw)<=MAX_OBSERVATION_BYTES:raise ValueError("observation segment capacity")
    digest=hashlib.sha256(raw).hexdigest()
    packed=gzip.compress(raw,compresslevel=9,mtime=0)
    compressed=len(packed)<len(raw)*.75
    data=packed if compressed else raw
    name=f"{len(paths)+1:012d}-{digest}.json"+(".gz" if compressed else "")
    target=folder/name
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        candidate=Path(tmp)/name
        candidate.write_bytes(data)
        if read_observation_segment(candidate)!=json.loads(raw):
            raise ValueError("observation roundtrip")
        os.link(candidate,target)
    print("OBSERVATION_STORAGE",{"raw_bytes":len(raw),"stored_bytes":len(data),"sha256":digest,"compressed":compressed})
    return target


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
    previous = (last_observation(STATE_DIR) or {}).get("fingerprint", "")
    if fingerprint != previous and not metadata.get("offline") and not metadata.get("fusion_version"):
        record = {"fingerprint": fingerprint, "metadata": metadata,
                  "cells": [cell.to_dict() for cell in cells]}
        append_observation(STATE_DIR,record)


def load_latest() -> dict:
    path = STATE_DIR / "latest.json"
    return json.loads(path.read_text()) if path.exists() else {"metadata": {}, "cells": []}

