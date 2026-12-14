"""Fail-closed statistical and operational gates for model selection."""
from __future__ import annotations
import math, random
from typing import Any

def _mean(v): return sum(v) / len(v) if v else 0.0
def _drawdown(values):
    wealth = peak = 1.0; worst = 0.0
    for value in values:
        wealth *= 1 + value; peak = max(peak, wealth); worst = min(worst, wealth / peak - 1)
    return worst
def bootstrap_ci(values, seed=17, samples=2000):
    if len(values) < 2: return None
    rng = random.Random(seed)
    means = sorted(_mean([rng.choice(values) for _ in values]) for _ in range(samples))
    return means[int(.025 * samples)], means[int(.975 * samples) - 1]
def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)

def validation_metrics(records: list[dict[str, Any]], total_trials: int):
    if type(total_trials) is not int or total_trials < 1:
        return {"status": "PENDING", "reason": "INVALID_TRIAL_COUNT", "observations": 0}
    if any(not _finite(r.get("net_excess_return")) for r in records):
        return {"status": "PENDING", "reason": "INVALID_OBSERVED_RETURN", "observations": 0}
    values = [float(r["net_excess_return"]) for r in records]
    if not values: return {"status": "PENDING", "reason": "maliyet sonrası ileri sonuç yok", "observations": 0}
    mean = _mean(values); sd = math.sqrt(_mean([(x - mean) ** 2 for x in values])); ci = bootstrap_ci(values)
    wins = sum(x > 0 for x in values)
    p = sum(math.comb(len(values), k) for k in range(wins, len(values) + 1)) / (2 ** len(values))
    return {"status": "MEASURED", "observations": len(values), "mean_excess_bps": mean * 10000,
            "ci95_low": ci[0] if ci else None, "ci95_high": ci[1] if ci else None,
            "win_rate": wins / len(values), "sharpe_proxy": mean / sd * math.sqrt(len(values)) if sd else None,
            "max_drawdown": _drawdown(values), "sign_test_p_bonferroni": min(1, p * max(1, total_trials)),
            "regime_count": len({r.get("regime") for r in records if r.get("regime")}), "pbo_proxy": None, "dsr_proxy": None,
            "assumption": "FIXED_LOOK_IID_DIAGNOSTIC_NOT_PROOF_OF_TEMPORAL_INDEPENDENCE",
            "independent_prospective_confirmation": False}
def validation_gate(metrics, observations: int, coverage: float):
    failures = []
    if metrics.get("status") != "MEASURED" or metrics.get("observations") != observations:
        failures.append("ölçülen sonuç sayısı doğrulanmadı")
    if type(observations) is not int or observations < 30: failures.append("en az 30 bağımsız ileri sonuç gerekli")
    if not _finite(coverage) or not .80 <= coverage <= 1: failures.append("veri kapsamı %80 altında veya geçersiz")
    if not _finite(metrics.get("ci95_low")) or metrics["ci95_low"] <= 0: failures.append("%95 güven aralığı pozitif değil")
    p = metrics.get("sign_test_p_bonferroni")
    if not _finite(p) or not 0 <= p <= .05: failures.append("çoklu test düzeltmesi sonrası anlamlılık yok")
    # Archived excess-return diagnostics cannot establish a real capital path.
    # Active fusion evaluation uses actual wealth and recovery, not a fixed drawdown percent.
    if metrics.get("regime_count", 0) < 3: failures.append("en az üç piyasa rejimi görülmedi")
    return ("VALIDATED", []) if not failures else ("PENDING", failures)


def deflated_sharpe_proxy(sharpes: list[float], observations: int) -> float | None:
    if not sharpes or observations < 2:
        return None
    best = max(sharpes)
    expected_max = math.sqrt(2 * math.log(max(1, len(sharpes))))
    return (best - expected_max) * math.sqrt(observations / max(1, observations - 1))


def pbo_proxy(train_scores: list[float], test_scores: list[float]) -> float | None:
    if len(train_scores) != len(test_scores) or len(train_scores) < 2:
        return None
    winner = max(range(len(train_scores)), key=train_scores.__getitem__)
    return 1.0 if test_scores[winner] <= 0 else 0.0
