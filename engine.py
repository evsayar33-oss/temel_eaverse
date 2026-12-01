from __future__ import annotations

from datetime import date, datetime, timezone
import math
from typing import Any

from config import ASSETS, HORIZONS
from models import Cell
from methods import method_snapshot
from fusion import factor_snapshot, tier_direction, coverage, selected_flow, sign, stamp, num


def observed_market_regime(radar: dict[str, Any], observed_at: datetime) -> dict[str, Any] | None:
    """Frozen regime from the already-published SPY one-month price return."""
    try:
        seen = datetime.fromisoformat(radar["seen_at"].replace("Z", "+00:00"))
        if seen.tzinfo is None or seen > observed_at:
            return None
        spy = next(a for a in radar.get("assets", []) if a.get("symbol") == "SPY")
        asof = date.fromisoformat(spy["price_asof"])
        change = spy["horizons"]["1A"]["total_return_pct"]
        if (not isinstance(change, (int, float)) or isinstance(change, bool)
                or not math.isfinite(change) or not 0 <= (seen.date() - asof).days <= 5
                or (observed_at.date() - asof).days > 5):
            return None
    except (KeyError, TypeError, ValueError, StopIteration):
        return None
    return {"regime": "UP" if change >= 2 else "DOWN" if change <= -2 else "SIDEWAYS",
            "source": "GCR_SPY_1A_PUBLISHED_PRICE_RETURN", "price_asof": str(asof),
            "source_observed_at": seen.isoformat(), "return_pct": change}


def _selected(radar: dict[str, Any], symbol: str) -> dict[str, Any] | None:
    assets = ((radar.get("continuity") or {}).get("assets") or {})
    item = assets.get(symbol) or {}
    selected = item.get("selected")
    return selected if isinstance(selected, dict) else None


def _radar_data(selected: dict[str, Any] | None, horizon: str) -> dict[str, Any]:
    if selected is None:
        return {}
    if horizon == "1G":
        observation = dict(selected.get("daily_observation") or {})
        value = selected.get("daily_flow_usd")
        observation["net_usd_m"] = value / 1_000_000 if isinstance(value, (int, float)) else None
        observation.setdefault("action", selected.get("action", "BEKLE"))
        return observation
    key = HORIZONS[horizon].get("radar")
    return dict(((selected.get("horizons") or {}).get(key) or {})) if key else {}


def _tier_data(tier: dict, tier_key: str | None, horizon: str, now: datetime) -> dict:
    direction = tier_direction(tier, tier_key, horizon, now)
    if not direction:
        return {}
    # Only the actual contemporaneous asset direction is exposed. Whole
    # universe hit rates must never be copied into an asset cell.
    return dict(direction, verdict="DIRECTION_ONLY", independent_by_asset_n=0)


def _combined(radar_h: dict[str, Any], tier_h: dict[str, Any], horizon: str) -> str:
    if horizon in ("4S", "1G"):
        if not tier_h:
            return "ÖLÇÜLEMEDİ · Tier-1 eşleşmesi yok"
        if tier_h.get("verdict") != "SUFFICIENT":
            return "YÖN GÖZLEMİ VAR · bağımsız başarı kanıtı değil"
        return "TIER-1 KISA VADE KANITI VAR"
    if not radar_h:
        return "ÖLÇÜLEMEDİ · temel akış yok"
    if int(radar_h.get("reference_count") or 0) < 5:
        return "KANIT YETERSİZ · tarihsel dönem az"
    return "TEMEL GÖZLEM VAR · sonuç vadesi bekleniyor"


def robust_reference(selected: dict | None, rh: dict, as_of: str,
                     observed_at: datetime | None) -> float | None:
    """Only accept prospective, same-source observed signed MAD evidence."""
    if not selected or selected.get("status") != "OBSERVED" or selected.get("stale") is not False:
        return None
    if selected.get("provider") not in {"ETFIQ_HISTORY","ETFIQ_DAILY","USCF_CREATION","ISHARES_HISTORY","SPDR_GOLD_HISTORY"}:
        return None
    if (selected.get("provenance") or {}).get("precision") == "PUBLISHER_ROUNDED":
        return None
    try:
        seen = datetime.fromisoformat(as_of.replace("Z", "+00:00"))
        day = date.fromisoformat(selected["flow_asof"])
        now = observed_at or seen
        if seen.tzinfo is None or now < seen or not 0 <= (now.date()-day).days <= 7:
            return None
        z, count = rh["robust_z_signed"], rh["robust_z_reference_count"]
        if (rh.get("robust_z_basis") != "SIGNED_NONOVERLAPPING_MEDIAN_MAD_V1"
                or type(count) is not int or count < 10
                or not isinstance(z, (float,int)) or isinstance(z,bool) or not math.isfinite(z)):
            return None
        return float(z)
    except (KeyError, TypeError, ValueError):
        return None


def build_matrix(radar: dict[str, Any], tier: dict[str, Any], *, observed_at: datetime | None = None, bundle: dict | None = None) -> list[Cell]:
    as_of = str(radar.get("seen_at") or tier.get("as_of_utc") or datetime.now(timezone.utc).isoformat())
    now = observed_at or stamp(as_of) or datetime.now(timezone.utc)
    cells: list[Cell] = []
    for asset in ASSETS:
        for horizon, spec in HORIZONS.items():
            selected, rh = selected_flow(radar, asset.symbol, horizon, now)
            th = _tier_data(tier, asset.tier1_key, horizon, now)
            fusion = factor_snapshot(bundle, tier, asset, horizon, now) if bundle else None
            flow = rh.get("net_usd_m")
            cells.append(Cell(
                asset=asset.symbol,
                label=asset.label,
                horizon=horizon,
                horizon_label=spec["label"],
                radar_status="VAR" if rh else "YOK",
                radar_action=str(rh.get("action") or "BEKLE · veri yok"),
                flow_usd_m=float(flow) if isinstance(flow, (int, float)) else None,
                flow_percentile=rh.get("magnitude_percentile"),
                flow_pressure_pct=rh.get("directional_pressure_pct"),
                reference_count=int(rh.get("reference_count") or 0),
                tier1_status=str(th.get("verdict") or ("EŞLEŞME YOK" if asset.tier1_key is None else "VADE YOK")),
                tier1_n=int(th.get("independent_by_asset_n") or 0),
                tier1_hit=th.get("model_hit"),
                combined_status=("FÜZYON GÖZLEMİ VAR · doğrulama bekleniyor" if any(v is not None for v in fusion["families"].values()) else "ÖLÇÜLEMEDİ · geçerli faktör yok") if fusion else _combined(rh, th, horizon),
                as_of=as_of,
                evidence={"radar": rh, "tier1": th, "tier1_key": asset.tier1_key,
                          "fusion": fusion, "fusion_coverage": coverage(fusion) if fusion else None,
                          "methods": method_snapshot(type("Signal", (), {
                              "flow_percentile": rh.get("magnitude_percentile"),
                              "flow_pressure_pct": rh.get("directional_pressure_pct"),
                              "tier1_hit": th.get("model_hit"), "tier1_n": int(th.get("independent_by_asset_n") or 0),
                              "robust_z": robust_reference(selected, rh, as_of, observed_at), "flow": flow, "tier_side":th.get("side"),
                          })())},
            ))
    return cells


def summary(cells: list[Cell]) -> dict[str, Any]:
    expected = len(ASSETS) * len(HORIZONS)
    return {
        "cell_count": len(cells),
        "expected_cell_count": expected,
        "radar_observed": sum(c.radar_status == "VAR" for c in cells),
        "tier1_observed": sum(bool(c.evidence.get("tier1")) for c in cells),
        "observable_cells": sum("ÖLÇÜLEMEDİ" not in c.combined_status for c in cells),
        "proven_cells": 0,
    }

