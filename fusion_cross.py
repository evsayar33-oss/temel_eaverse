"""Bounded technical × fundamental multi-transform prospective experiments.

The original family catalogue has unanimous/majority aggregate votes and
single raw variants. This separate lane crosses the individual available
technical features with the original causal cash-flow transforms, macro,
liquidity, positioning, native and regime features. Price momentum is not
pretended to be ETF flow; missing inputs are not neutral.
"""
from pathlib import Path

from fusion import VARIANTS, LONG, REDUCE, WAIT, MISSING
from fusion_coverage import CoverageLane

ROOT = Path("state/coverage_cross_v1")
REPORT = Path("COVERAGE_CROSS.md")
TECHNICAL = ("tier_direction", "price_momentum")
FUNDAMENTAL_FAMILIES = ("flow", "statistics", "liquidity", "macro", "position",
                        "native", "regime")
FUNDAMENTAL_VARIANTS = tuple(name for name in VARIANTS if name not in TECHNICAL)


def catalogue():
    targets = tuple(("families", f) for f in FUNDAMENTAL_FAMILIES)
    targets += tuple(("variants", f) for f in FUNDAMENTAL_VARIANTS)
    for technical in TECHNICAL:
        for field, fundamental in targets:
            for operator in ("confirm", "opposed"):
                for reverse in (False, True):
                    name = f"cross:{technical}:{field}:{fundamental}:{operator}"
                    yield (name+(":reverse" if reverse else ""), (technical, fundamental),
                           field+":"+operator, reverse)


def decide(snapshot, rule):
    _, (technical, fundamental), policy, reverse = rule
    field, operator = policy.split(":")
    a = snapshot["variants"].get(technical)
    b = snapshot[field].get(fundamental)
    if type(a) is not int or type(b) is not int or a not in (-1,0,1) or b not in (-1,0,1):
        return MISSING
    side = a if a and b and (a == b if operator == "confirm" else a == -b) else 0
    if reverse:
        side = -side
    return LONG if side > 0 else REDUCE if side < 0 else WAIT


CROSS = CoverageLane(
    "CAPITAL_TECH_FUND_CROSS_FORWARD_V1", tuple(catalogue()), decide, ROOT.as_posix(),
    "Teknik yön × tekil temel faktör veya hesaplama (uyum / karşıtlık / ters kontrol). "
    "Bu hat yalnız ileri gözlem; geçmiş arşiv bu kurallarla geriye dönük test sayılmaz.",
    sparse=True,
)
