"""The 3 allowlisted deterministic tools (frozen signatures — Person A owns internals).

Person B's `POST /api/ask` calls ONLY these three functions. They never raise for user
input problems: they return `ToolError` (unknown/ambiguous parcel, out-of-range dose).

Data source: `bundle_state.json` from SNAPSHOT_DIR (DATA_SOURCE=snapshot|live) or the
frozen fixture (DATA_SOURCE=fixtures, default). Person A may later back these with DuckDB;
the signatures and return shapes must not change.
"""

from __future__ import annotations

import math
import os
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from contracts.models import (
    BundleState,
    FarmStatus,
    GroundedFact,
    Parcel,
    ParcelSummary,
    SimulationResult,
    ToolError,
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "contracts" / "fixtures" / "bundle_state.json"
MM_MIN, MM_MAX = 0.0, 100.0


# --------------------------------------------------------------------------- loading


def bundle_path() -> Path:
    if os.environ.get("DATA_SOURCE", "fixtures") == "fixtures":
        return FIXTURE
    snap = Path(os.environ.get("SNAPSHOT_DIR", "data/snapshots/latest"))
    if not snap.is_absolute():
        snap = ROOT / snap
    return snap / "bundle_state.json"


@lru_cache(maxsize=1)
def load_bundle() -> BundleState:
    return BundleState.model_validate_json(bundle_path().read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- helpers


def normalize(text: str) -> str:
    """Lowercase, strip accents (EN+EL), final sigma -> sigma, collapse spaces."""
    t = unicodedata.normalize("NFD", text.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn").replace("ς", "σ")
    return re.sub(r"\s+", " ", t).strip()


def parse_mm(value: str | float | int) -> float | None:
    """Accepts 25, 25.5, '25,5', '25,5 mm'. Returns None if not a finite number."""
    if isinstance(value, (int, float)):
        f = float(value)
    else:
        m = re.fullmatch(r"\s*([+-]?\d+(?:[.,]\d+)?)\s*(?:mm|χιλ\.?|χιλιοστ[άαόο])?\s*", value, re.IGNORECASE)
        if not m:
            return None
        f = float(m.group(1).replace(",", "."))
    return f if math.isfinite(f) else None


def _names(p: Parcel) -> list[str]:
    return [normalize(x) for x in (p.parcel_id, p.name_en, p.name_el, p.crop_en, p.crop_el, *p.aliases)]


def resolve_parcel(query: str) -> Parcel | ToolError:
    """Resolve by ID, EN/EL name, crop or alias, accent-insensitive."""
    q = normalize(query)
    parcels = load_bundle().parcels
    exact = [p for p in parcels if q in _names(p)]
    if len(exact) == 1:
        return exact[0]
    loose = exact or [p for p in parcels if any(q and (q in n or n in q) for n in _names(p) if len(n) > 2)]
    if len(loose) == 1:
        return loose[0]
    if not loose:
        return ToolError(
            code="unknown_parcel",
            message_en=f"No parcel matches '{query}'.",
            message_el=f"Δεν βρέθηκε αγροτεμάχιο για «{query}».",
            candidates=[p.parcel_id for p in parcels],
        )
    return ToolError(
        code="ambiguous_parcel",
        message_en=f"'{query}' matches several parcels.",
        message_el=f"Το «{query}» αντιστοιχεί σε περισσότερα από ένα αγροτεμάχια.",
        candidates=[p.parcel_id for p in loose],
    )


# --------------------------------------------------------------------------- the 3 tools


def get_farm_status() -> FarmStatus:
    b = load_bundle()
    rows = []
    for p in sorted(b.parcels, key=lambda p: p.card.urgency_rank):
        tank = next(k for k in p.card.kpis if k.key == "water_tank")
        trust = next(k for k in p.card.kpis if k.key == "sensor_trust")
        latest = next((f for f in p.facts if f.fact_id.endswith(".latest") and f.unit == "kPa"), None)
        rows.append(
            ParcelSummary(
                parcel_id=p.parcel_id, name_en=p.name_en, name_el=p.name_el,
                crop_en=p.crop_en, crop_el=p.crop_el, verdict=p.card.verdict,
                urgency_rank=p.card.urgency_rank,
                reserve_pct=tank.value if isinstance(tank.value, (int, float)) else None,
                trust_grade=trust.value if trust.value in ("A", "B", "C", "D") else None,
                latest_value_kpa=latest.value if latest and isinstance(latest.value, (int, float)) else None,
                headline_en=p.card.headline_en, headline_el=p.card.headline_el,
                fact_ids=p.card.fact_ids,
            )
        )
    return FarmStatus(demo_clock_utc=b.manifest.demo_clock_utc, parcels=rows)


def get_parcel_diagnostics(parcel: str) -> Parcel | ToolError:
    return resolve_parcel(parcel)


def simulate_irrigation_plan(
    parcel: str, planned_mm: str | float, tariff_eur_m3: float | None = None
) -> SimulationResult | ToolError:
    p = resolve_parcel(parcel)
    if isinstance(p, ToolError):
        return p
    mm = parse_mm(planned_mm)
    if mm is None or not (MM_MIN <= mm <= MM_MAX):
        return ToolError(
            code="out_of_range",
            message_en=f"Dose must be a number from {MM_MIN:g} to {MM_MAX:g} mm.",
            message_el=f"Η δόση πρέπει να είναι αριθμός από {MM_MIN:g} έως {MM_MAX:g} mm.",
        )
    a = p.assumptions
    tariff = a.tariff_eur_m3 if tariff_eur_m3 is None else float(tariff_eur_m3)
    delta_mm = round(a.baseline_mm - mm, 2)
    delta_m3 = round(delta_mm * 10 * a.area_ha, 1)
    delta_eur = round(delta_m3 * tariff, 2)
    hours = round(mm / a.flow_mm_per_hour, 2)
    pid, key = p.parcel_id, f"{mm:g}".replace(".", "_")

    def f(name, en, el, value, unit, kind="derived", origin="synthetic"):
        return GroundedFact(
            fact_id=f"{pid}.sim.{key}.{name}", parcel_id=pid, kind=kind, label_en=en, label_el=el,
            value=value, unit=unit, origin=origin, badge="DS2-PATTERN",
        )

    facts = [
        f("planned_mm", "Planned dose", "Προγραμματισμένη δόση", mm, "mm", kind="assumption", origin="assumed"),
        f("delta_m3", "Water difference vs calendar", "Διαφορά νερού έναντι σταθερού προγράμματος", delta_m3, "m3"),
        f("delta_eur", "Cost difference vs calendar", "Διαφορά κόστους έναντι σταθερού προγράμματος", delta_eur, "EUR"),
        f("hours", "Irrigation run time", "Διάρκεια ποτίσματος", hours, "h"),
        f("baseline_mm", "Calendar schedule dose (config default)", "Δόση σταθερού προγράμματος (προεπιλεγμένη ρύθμιση)",
          a.baseline_mm, "mm", kind="assumption", origin="assumed"),
        f("area_ha", "Parcel area", "Έκταση αγροτεμαχίου", a.area_ha, "ha", kind="assumption", origin="assumed"),
        f("horizon_days", "Scenario horizon", "Χρονικός ορίζοντας σεναρίου", a.horizon_days, "days",
          kind="assumption", origin="assumed"),
    ]
    return SimulationResult(
        parcel_id=pid, planned_mm=mm, baseline_mm=a.baseline_mm, delta_mm=delta_mm,
        area_ha=a.area_ha, delta_m3=delta_m3, delta_eur=delta_eur, tariff_eur_m3=tariff,
        irrigation_hours=hours, horizon_days=a.horizon_days, facts=facts,
        fact_ids=[x.fact_id for x in facts],
    )


TOOLS = {
    "get_farm_status": get_farm_status,
    "get_parcel_diagnostics": get_parcel_diagnostics,
    "simulate_irrigation_plan": simulate_irrigation_plan,
}
