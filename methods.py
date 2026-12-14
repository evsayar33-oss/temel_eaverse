"""Deterministic model catalogue and fail-closed comparison rules.

The current source payload is a cross-sectional snapshot. It cannot prove a
backtest result. The catalogue therefore records candidates as PENDING until
the forward ledger contains enough independent, costed observations.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Iterable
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


def current_signal(method_id: str, flow_percentile: Any, pressure: Any, tier_hit: Any, tier_n: int, *, robust_z: Any = None, flow: Any = None, tier_side: Any = None) -> str:
    """Signed direction; aggregate hit rates are not timing signals."""
    pct, press, net = _num(flow_percentile), _num(pressure), _num(flow)
    from fusion import LONG, REDUCE, WAIT, MISSING, sign
    def direction(value):
        return LONG if value > 0 else REDUCE if value < 0 else WAIT
    if method_id == "flow_percentile":
        return MISSING if pct is None or net is None else direction(net) if pct >= 75 else WAIT
    if method_id == "directional_pressure":
        return MISSING if press is None else direction(press) if abs(press)>=20 else WAIT
    if method_id == "flow_percentile_pressure":
        if pct is None or net is None or press is None: return MISSING
        return direction(net) if pct >= 75 and sign(net)==sign(press) else WAIT
    if method_id == "robust_z":
        z = _num(robust_z)
        if z is None or net is None: return "REQUIRES_HISTORY"
        return direction(net) if abs(z)>=2 and sign(z)==sign(net) else WAIT
    if method_id == "tier1_gate":
        return direction(tier_side) if type(tier_side) is int and tier_side in (-1,0,1) else MISSING
    if method_id == "flow_then_tier1":
        if pct is None or net is None or type(tier_side) is not int or tier_side not in (-1,0,1): return MISSING
        return direction(net) if pct>=75 and sign(net)==tier_side else WAIT
    raise KeyError(method_id)


def nonoverlapping_validation_sample(rows):
    """Outcome-blind interval scheduling across ALL assets and horizons.

    One price path cannot count as many independent trials merely because
    it is represented by multiple instruments or horizon labels. Preserve
    the raw per-track outcomes in diagnostics; use maximum nonoverlapping
    chronological windows for the statistical gate. Temporal separation
    is necessary but does not prove independence.
    """
    result = []
    last = -1
    for row in sorted(rows, key=lambda r: (r["exit_ts"], r["entry_ts"],
                    str(r["asset"]), str(r["horizon"]), str(r["observation_id"]))):
        if row["entry_ts"] <= last:
            continue
        result.append(row)
        last = row["exit_ts"]
    return result


def compare_methods(records: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Rank only methods with a locked, sufficient forward sample.

    Records must contain method_id, net_excess_return, observation_id and
    coverage. No record is silently discarded for missing values.
    """
    # One pass over the ledger. Preserve counts for archived and overlapping
    # records; keep every qualified candidate for the original chronological
    # selection and validation, without retaining ineligible payloads.
    counts={spec.method_id:0 for spec in METHODS}
    groups={spec.method_id:[] for spec in METHODS}
    for r in records:
        mid=r.get("method_id")
        if mid not in counts:continue
        counts[mid]+=1
        if (r.get("qualification_version") == QUALIFICATION_VERSION
            and r.get("signal") == "LONG_CANDIDATE"
            and _num(r.get("net_excess_return")) is not None
            and type(r.get("entry_ts")) is int and type(r.get("exit_ts")) is int
            and r["entry_ts"] < r["exit_ts"] and r.get("asset") and r.get("horizon")):
            groups[mid].append(r)
    results = []
    for spec in METHODS:
        candidates=groups.pop(spec.method_id)
        valid, last_exit, seen = [], {}, set()
        for r in sorted(candidates, key=lambda row: (row["entry_ts"], row["exit_ts"], row.get("observation_id", ""))):
            track = (r["asset"], r["horizon"])
            oid = r.get("observation_id")
            if not oid or oid in seen or r["entry_ts"] <= last_exit.get(track, -1):
                continue
            valid.append(r)
            seen.add(oid)
            last_exit[track] = r["exit_ts"]
        coverage = min((_num(r.get("coverage")) if _num(r.get("coverage")) is not None
                        and 0 <= r["coverage"] <= 1 else 0.0 for r in valid), default=0.0)
        statistical = nonoverlapping_validation_sample(valid)
        metrics = validation_metrics(statistical, len(METHODS))
        gate, failures = validation_gate(metrics, len(statistical), coverage)
        mean_bps = metrics.get("mean_excess_bps")
        if not statistical or len(statistical) < MIN_OBSERVATIONS or mean_bps is None:
            status = "PENDING · ileri örnek yetersiz"
        elif mean_bps <= 0:
            status = "ELENEN · maliyet sonrası avantaj yok"
        elif gate == "VALIDATED":
            status = "VALIDATED · tüm doğrulama kapıları geçti"
        else:
            status = "PENDING · " + "; ".join(failures)
        results.append({
            **asdict(spec), "observations": len(valid), "coverage": coverage,
            "nonoverlapping_validation_observations": len(statistical),
            "concurrent_windows_excluded_from_statistics": len(valid)-len(statistical),
            "selection_scope": "EXPLORATORY_FORWARD_RANKING_NOT_UNTOUCHED_CONFIRMATION",
            "trade_authorized": False,
            "archived_or_overlapping_records": counts[spec.method_id] - len(valid),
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
                                 robust_z=getattr(cell, "robust_z", None), flow=getattr(cell, "flow", None), tier_side=getattr(cell,"tier_side",None)),
        "status": "PENDING · ileri test günlüğü bekleniyor",
        "observations": 0,
        "coverage": 0.0,
        "mean_excess_bps": None,
        "selected": False,
    } for spec in METHODS]
