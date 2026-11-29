"""Deterministic model catalogue and fail-closed comparison rules.

The current source payload is a cross-sectional snapshot. It cannot prove a
backtest result. The catalogue therefore records candidates as PENDING until
the forward ledger contains enough independent, costed observations.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any
import math
from forward import QUALIFICATION_VERSION
from validation import validation_gate, validation_metrics


MIN_OBSERVATIONS = 30
MIN_COVERAGE = 0.80
MIN_TEST_OBSERVATIONS = 20


@dataclass(frozen=True)
class MethodSpec:
    method_id: str
    name: str
    family: str
    description: str


METHODS = (
    MethodSpec("flow_percentile", "Akış yüzdeliği", "flow", "Mutlak akışı geçmiş eş uzunluklu dönemlerle karşılaştırır."),
    MethodSpec("directional_pressure", "Yön baskısı", "flow", "Net akışı mutlak akış toplamına oranlar."),
    MethodSpec("flow_percentile_pressure", "Akış + yön baskısı", "flow", "Yüzdeliği yön baskısıyla birleştirir."),
    MethodSpec("robust_z", "Robust z-score", "normalization", "Medyan ve MAD ile geçmiş uç değerleri ölçekler."),
    MethodSpec("tier1_gate", "Tier-1 teyit kapısı", "timing", "Kısa vadeli bağımsız denetim yeterli değilse bekler."),
    MethodSpec("flow_then_tier1", "Akış + Tier-1", "combined", "Temel akış yönünü zamanlama teyidiyle birleştirir."),
)


def _num(value: Any) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) else None


def current_signal(method_id: str, flow_percentile: Any, pressure: Any, tier_hit: Any, tier_n: int, *, robust_z: Any = None, flow: Any = None) -> str:
    pct, press, hit = _num(flow_percentile), _num(pressure), _num(tier_hit)
    if method_id == "flow_percentile":
        return "LONG_CANDIDATE" if pct is not None and pct >= 75 else "WAIT"
    if method_id == "directional_pressure":
        return "LONG_CANDIDATE" if press is not None and press >= 20 else "WAIT"
    if method_id == "flow_percentile_pressure":
        return "LONG_CANDIDATE" if pct is not None and pct >= 75 and press is not None and press > 0 else "WAIT"
    if method_id == "robust_z":
        z, net = _num(robust_z), _num(flow)
        if z is None or net is None:
            return "REQUIRES_HISTORY"
        # Frozen challenger: positive net inflow AND positive signed surprise.
        return "LONG_CANDIDATE" if z >= 2.0 and net > 0 else "WAIT"
    if method_id == "tier1_gate":
        return "LONG_CANDIDATE" if tier_n >= MIN_TEST_OBSERVATIONS and hit is not None and hit >= 0.55 else "WAIT"
    if method_id == "flow_then_tier1":
        return "LONG_CANDIDATE" if pct is not None and pct >= 75 and tier_n >= MIN_TEST_OBSERVATIONS and hit is not None and hit >= 0.55 else "WAIT"
    raise KeyError(method_id)


def compare_methods(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Rank only methods with a locked, sufficient forward sample.

    Records must contain method_id, net_excess_return, observation_id and
    coverage. No record is silently discarded for missing values.
    """
    results = []
    for spec in METHODS:
        rows = [r for r in records if r.get("method_id") == spec.method_id]
        # Old archived records have no decision-time regime or aligned entry
        # timestamps. WAIT is a decision, not a completed risk-taking sample.
        candidates = [r for r in rows
                      if r.get("qualification_version") == QUALIFICATION_VERSION
                      and r.get("signal") == "LONG_CANDIDATE"
                      and isinstance(r.get("net_excess_return"), (int, float))
                      and math.isfinite(r["net_excess_return"])
                      and isinstance(r.get("entry_ts"), int) and isinstance(r.get("exit_ts"), int)
                      and r["entry_ts"] < r["exit_ts"] and r.get("asset") and r.get("horizon")]
        valid, last_exit, seen = [], {}, set()
        for r in sorted(candidates, key=lambda row: (row["entry_ts"], row["exit_ts"], row.get("observation_id", ""))):
            track = (r["asset"], r["horizon"])
            oid = r.get("observation_id")
            if not oid or oid in seen or r["entry_ts"] <= last_exit.get(track, -1):
                continue
            valid.append(r)
            seen.add(oid)
            last_exit[track] = r["exit_ts"]
        coverage = min((float(r.get("coverage", 0)) for r in valid), default=0.0)
        metrics = validation_metrics(valid, len(METHODS))
        gate, failures = validation_gate(metrics, len(valid), coverage)
        mean_bps = metrics.get("mean_excess_bps")
        if not valid or len(valid) < MIN_OBSERVATIONS:
            status = "PENDING · ileri örnek yetersiz"
        elif mean_bps <= 0:
            status = "ELENEN · maliyet sonrası avantaj yok"
        elif gate == "VALIDATED":
            status = "VALIDATED · tüm doğrulama kapıları geçti"
        else:
            status = "PENDING · " + "; ".join(failures)
        results.append({
            **asdict(spec), "observations": len(valid), "coverage": coverage,
            "archived_or_overlapping_records": len(rows) - len(valid),
            "mean_excess_bps": round(mean_bps, 4) if mean_bps is not None else None,
            "status": status, "selected": False, "validation": metrics,
        })
    eligible = [r for r in results if r["status"].startswith("VALIDATED")]
    if eligible:
        best = max(eligible, key=lambda r: r["mean_excess_bps"])
        best["selected"] = True
    return results


def method_snapshot(cell: Any) -> list[dict[str, Any]]:
    return [{
        **asdict(spec),
        "signal": current_signal(spec.method_id, cell.flow_percentile, cell.flow_pressure_pct, cell.tier1_hit, cell.tier1_n,
                                 robust_z=getattr(cell, "robust_z", None), flow=getattr(cell, "flow", None)),
        "status": "PENDING · ileri test günlüğü bekleniyor",
        "observations": 0,
        "coverage": 0.0,
        "mean_excess_bps": None,
        "selected": False,
    } for spec in METHODS]
