"""Frozen consumer-facing contract (freeze: Fri 2026-12-04 10:15 EET).

Single source of truth for:
  * the snapshot bundle (`data/snapshots/latest/bundle_state.json` -> `BundleState`)
  * every `/api/*` request/response/error shape
  * the 3 deterministic tool signatures' return shapes

`frontend/src/types/contracts.ts` is GENERATED from this file:
    make contracts        # regenerate
    make contract-check   # fail if TS is stale or fixtures no longer validate

Changing a shape after the freeze requires BOTH people to agree out loud, then:
bump CONTRACT_VERSION -> regenerate fixtures + TS -> commit together.
Values (numbers, names, texts) in fixtures are replaceable; shapes are not.

Conventions: all datetimes are UTC (ISO-8601 with `Z`). UI renders Europe/Athens.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

CONTRACT_VERSION = "1.0.0"

# --------------------------------------------------------------------------- enums

Verdict = Literal["NO_WATER", "CHECK_SENSOR", "WATER"]
Locale = Literal["en", "el"]
Origin = Literal["real", "assumed", "synthetic"]
Badge = Literal["DS2-LIVE", "DS2-PATTERN", "METHOD-REF"]
TrustGrade = Literal["A", "B", "C", "D"]
# UI glyphs: ok -> ✓, caution -> ⚠, flagged -> ✕, unavailable -> "—"
KPIStatus = Literal["ok", "caution", "flagged", "unavailable"]
KPIKey = Literal["water_tank", "sensor_trust", "water_savings"]
HeroNarrative = Literal["fault", "trust_certificate"]
DataSource = Literal["fixtures", "snapshot", "live"]
QCFlagName = Literal[
    "OUT_OF_RANGE",
    "OUTAGE",
    "STUCK",
    "SPIKE",
    "AIR_GAP",
    "GAP_SHORT",
    "DUPLICATE_CONFLICT",
    "PENDING_CONFIRMATION",
]
ToolName = Literal["get_farm_status", "get_parcel_diagnostics", "simulate_irrigation_plan"]
FactKind = Literal["observed", "derived", "assumption", "reference"]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_serialization_defaults_required=True)


# --------------------------------------------------------------------------- domain


class Observation(_Model):
    """One row of `obs_long` (also the Parquet data product schema)."""

    ts_utc: datetime
    parcel_id: str
    sensor_id: str
    variable: str  # e.g. soil_tension, air_temp, rh, rain, irrigation
    value: float | None
    unit: str  # canonical: kPa, degC, pct, mm
    source_dataset_id: str
    uplink_id: str | None
    expected_cadence_s: int | None
    is_imputed: bool = False
    origin: Origin
    qc_flags: list[QCFlagName] = Field(default_factory=list)


class GroundedFact(_Model):
    """Every number the UI or the agent states must cite one of these by fact_id."""

    fact_id: str  # stable, deterministic, e.g. "P1.soil_tension.latest"
    parcel_id: str | None
    kind: FactKind
    label_en: str
    label_el: str
    value: float | str | None
    unit: str | None = None
    ts_utc: datetime | None = None
    origin: Origin
    badge: Badge


class SensorScorecard(_Model):
    sensor_id: str
    variable: str
    grade: TrustGrade
    score: Annotated[int, Field(ge=0, le=100)]
    top_issue: QCFlagName | None
    excluded_from_advice: bool  # True for grade D
    flag_counts: dict[str, int] = Field(default_factory=dict)  # QCFlagName -> count


class KPIValue(_Model):
    key: KPIKey
    status: KPIStatus
    value: float | str | None  # water_tank: 0-100 pct; sensor_trust: "A".."D"; water_savings: signed m3
    unit: str | None
    display_en: str  # short, pre-formatted, e.g. "38%", "Grade D", "+12 m³ / 7 d"
    display_el: str
    detail_en: str | None = None  # e.g. "over 1.2 ha, next 7 days"
    detail_el: str | None = None
    estimated: bool = False  # True when from FAO-56 fallback, not a probe
    fact_ids: list[str] = Field(default_factory=list)


class ActionParams(_Model):
    when_utc: datetime | None = None
    mm: float | None = None
    mm_source: Literal["config_default", "user", "none"] = "none"
    hours: float | None = None
    eur: float | None = None


class AudioClip(_Model):
    parcel_id: str
    locale: Locale
    final_spoken_text: str
    caption_en: str
    duration_s: float
    audio_path: str  # relative to API base, e.g. "api/audio/P1_el.mp3"
    sha256: str


class ActionCard(_Model):
    parcel_id: str
    verdict: Verdict
    urgency_rank: int  # 1 = most urgent
    headline_en: Annotated[str, Field(max_length=60)]  # <= 8 words
    headline_el: Annotated[str, Field(max_length=70)]
    spoken_brief_en: Annotated[str, Field(max_length=140)]  # ~8 s audio
    spoken_brief_el: Annotated[str, Field(max_length=120)]  # stricter for Greek
    params: ActionParams
    kpis: Annotated[list[KPIValue], Field(min_length=3, max_length=3)]  # order: water_tank, sensor_trust, water_savings
    fact_ids: list[str]
    card_skeleton_hash: str
    audio: list[AudioClip] = Field(default_factory=list)  # empty -> transcript only, no 🔊


class SeriesPoint(_Model):
    ts_utc: datetime
    value: float | None
    flagged: bool = False
    imputed: bool = False


class ChartSeries(_Model):
    sensor_id: str
    variable: str
    unit: str
    raw: list[SeriesPoint]
    cleaned: list[SeriesPoint]
    callout_en: str | None = None  # 1 static on-curve callout, e.g. "Probe #3 flat 31h → excluded"
    callout_el: str | None = None
    callout_ts_utc: datetime | None = None


class VerdictPair(_Model):
    """What a naive system would say on raw data vs. what we say after QC."""

    raw: Verdict
    cleaned: Verdict


class Assumptions(_Model):
    """Declared, unmeasured inputs. Rendered as one read-only chip."""

    area_ha: float
    irrigation_type: Literal["drip", "sprinkler"]
    tariff_eur_m3: float
    baseline_mm: float  # calendar schedule dose over horizon
    horizon_days: int
    default_mm: float
    kpa_fc: float
    kpa_refill: float
    flow_mm_per_hour: float
    origin: Literal["assumed"] = "assumed"


class Parcel(_Model):
    parcel_id: str
    name_en: str
    name_el: str
    crop_en: str
    crop_el: str
    aliases: list[str]  # extra lowercase EN/EL names, accent-free variants allowed
    card: ActionCard
    verdict_pair: VerdictPair
    scorecards: list[SensorScorecard]
    facts: list[GroundedFact]
    series: ChartSeries | None
    assumptions: Assumptions
    latest_obs_utc: datetime | None


class Capability(_Model):
    capability: str  # e.g. "soil_tension", "stuck_vs_outage_test", "et0_comparison"
    available: bool
    reason_en: str | None = None


class CapabilityReport(_Model):
    items: list[Capability]


class Provenance(_Model):
    source_dataset_id: str
    title: str
    ds2_component: str | None  # e.g. "DS2 Data Share (DSHARE)"
    endpoint_path: str | None
    fetched_at_utc: datetime | None
    window_start_utc: datetime | None
    window_end_utc: datetime | None
    origin: Origin
    badge: Badge


class Citation(_Model):
    short: str  # "Shock & Wang (2011), HortScience 46(2)"
    used_for_en: str


class ProofStats(_Model):
    regression: str  # "P=0.92 R=0.88 (11/12) synthetic held-out seed @ abc123" or "not assessed"
    clean_false_events: str  # or "not assessed"
    llm_context_tokens: int | None = None


class Manifest(_Model):
    bundle_version: str
    contract_version: str
    data_source: DataSource
    hero_parcel_id: str
    hero_narrative: HeroNarrative
    demo_clock_utc: datetime  # max accepted observed ts_utc; never NOW()
    fetched_at_utc: datetime | None
    data_span_days: float
    cadence_s: int | None
    checksums: dict[str, str] = Field(default_factory=dict)  # optional in MVP


class BundleState(_Model):
    """data/snapshots/latest/bundle_state.json — produced by Person A, served by Person B."""

    manifest: Manifest
    capability_report: CapabilityReport
    provenance: list[Provenance]
    citations: Annotated[list[Citation], Field(max_length=2)]
    proof_stats: ProofStats
    parcels: list[Parcel]  # sorted by card.urgency_rank


# --------------------------------------------------------------------------- tools


class ParcelSummary(_Model):
    """One row of get_farm_status(); also GET /api/parcels item."""

    parcel_id: str
    name_en: str
    name_el: str
    crop_en: str
    crop_el: str
    verdict: Verdict
    urgency_rank: int
    reserve_pct: float | None
    trust_grade: TrustGrade | None
    latest_value_kpa: float | None
    headline_en: str
    headline_el: str
    fact_ids: list[str]


class FarmStatus(_Model):
    demo_clock_utc: datetime
    parcels: list[ParcelSummary]


class SimulationResult(_Model):
    parcel_id: str
    planned_mm: float
    baseline_mm: float
    delta_mm: float  # baseline - planned (positive = saving)
    area_ha: float
    delta_m3: float  # delta_mm * 10 * area_ha
    delta_eur: float  # delta_m3 * tariff
    tariff_eur_m3: float
    irrigation_hours: float
    horizon_days: int
    facts: list[GroundedFact]
    fact_ids: list[str]


ToolErrorCode = Literal["unknown_parcel", "ambiguous_parcel", "out_of_range", "missing_data"]


class ToolError(_Model):
    code: ToolErrorCode
    message_en: str
    message_el: str
    candidates: list[str] = Field(default_factory=list)  # parcel_ids for ambiguous


# --------------------------------------------------------------------------- API


class ErrorResponse(_Model):
    error: Literal["not_found", "bad_request", "unavailable", "internal"]
    message: str


class StatusResponse(_Model):
    """GET /api/status"""

    manifest: Manifest
    capability_report: CapabilityReport
    provenance: list[Provenance]
    citations: list[Citation]
    proof_stats: ProofStats


class ParcelsResponse(_Model):
    """GET /api/parcels"""

    demo_clock_utc: datetime
    parcels: list[ParcelSummary]


# GET /api/parcels/{parcel_id} -> Parcel


class AskRequest(_Model):
    """POST /api/ask"""

    question: Annotated[str, Field(min_length=1, max_length=500)]
    locale: Locale | None = None  # None = auto-detect (Greek script -> el)
    parcel_id: str | None = None  # optional UI context hint
    history: Annotated[list[Annotated[str, Field(max_length=700)]], Field(max_length=8)] = Field(
        default_factory=list)  # recent turns, oldest first, "Q: ..." / "A: ..." (context for follow-ups only)


class ToolCall(_Model):
    name: ToolName
    args: dict[str, str | float | int | None]
    ok: bool
    elapsed_ms: float


AskStatus = Literal["answered", "clarification", "refusal", "error"]
FallbackReason = Literal["no_key", "timeout", "rate_limit", "invalid_args", "provider_error"]


class AskResponse(_Model):
    status: AskStatus
    planner_mode: Literal["llm", "deterministic_fallback"]
    fallback_reason: FallbackReason | None = None
    locale: Locale
    answer_text: str
    tool_call: ToolCall | None  # max 1 tool per question
    facts: list[GroundedFact]  # the facts the answer cites
    fact_ids: list[str]
    clarification_options: list[str] = Field(default_factory=list)  # parcel names to pick
    elapsed_ms: float  # whole request; budget 3000


class VerifyLiveResponse(_Model):
    """POST /api/ds2/verify-live"""

    call_status: Literal["ok", "unavailable"]
    coverage: Literal["comparable", "not_comparable"] | None
    ds2_component: str | None
    endpoint_path: str | None
    window_start_utc: datetime | None
    window_end_utc: datetime | None
    overlap_count: int
    flags_agree: bool | None
    message_en: str
    checked_at_utc: datetime


class HealthResponse(_Model):
    status: Literal["ok"]
    contract_version: str
    bundle_version: str


# Exported in this order to TypeScript.
EXPORTED_MODELS: list[type[BaseModel]] = [
    Observation,
    GroundedFact,
    SensorScorecard,
    KPIValue,
    ActionParams,
    AudioClip,
    ActionCard,
    SeriesPoint,
    ChartSeries,
    VerdictPair,
    Assumptions,
    Parcel,
    Capability,
    CapabilityReport,
    Provenance,
    Citation,
    ProofStats,
    Manifest,
    BundleState,
    ParcelSummary,
    FarmStatus,
    SimulationResult,
    ToolError,
    ErrorResponse,
    StatusResponse,
    ParcelsResponse,
    AskRequest,
    ToolCall,
    AskResponse,
    VerifyLiveResponse,
    HealthResponse,
]
