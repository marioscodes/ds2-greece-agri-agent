// AUTO-GENERATED from contracts/models.py — DO NOT EDIT.
// Regenerate: make contracts   |   Verify: make contract-check
export const CONTRACT_VERSION = "1.0.0";

// All datetime fields are ISO-8601 UTC strings; render in Europe/Athens.

export type Verdict = "NO_WATER" | "CHECK_SENSOR" | "WATER";
export type Locale = "en" | "el";
export type Origin = "real" | "assumed" | "synthetic";
export type Badge = "DS2-LIVE" | "DS2-PATTERN" | "METHOD-REF";
export type TrustGrade = "A" | "B" | "C" | "D";
export type KPIStatus = "ok" | "caution" | "flagged" | "unavailable";
export type KPIKey = "water_tank" | "sensor_trust" | "water_savings";
export type HeroNarrative = "fault" | "trust_certificate";
export type DataSource = "fixtures" | "snapshot" | "live";
export type QCFlagName = "OUT_OF_RANGE" | "OUTAGE" | "STUCK" | "SPIKE" | "AIR_GAP" | "GAP_SHORT" | "DUPLICATE_CONFLICT" | "PENDING_CONFIRMATION";
export type ToolName = "get_farm_status" | "get_parcel_diagnostics" | "simulate_irrigation_plan";
export type FactKind = "observed" | "derived" | "assumption" | "reference";
export type ToolErrorCode = "unknown_parcel" | "ambiguous_parcel" | "out_of_range" | "missing_data";
export type AskStatus = "answered" | "clarification" | "refusal" | "error";
export type FallbackReason = "no_key" | "timeout" | "rate_limit" | "invalid_args" | "provider_error";

/** One row of `obs_long` (also the Parquet data product schema). */
export interface Observation {
  ts_utc: string;
  parcel_id: string;
  sensor_id: string;
  variable: string;
  value: number | null;
  unit: string;
  source_dataset_id: string;
  uplink_id: string | null;
  expected_cadence_s: number | null;
  is_imputed: boolean;
  origin: Origin;
  qc_flags: QCFlagName[];
}

/** Every number the UI or the agent states must cite one of these by fact_id. */
export interface GroundedFact {
  fact_id: string;
  parcel_id: string | null;
  kind: FactKind;
  label_en: string;
  label_el: string;
  value: number | string | null;
  unit: string | null;
  ts_utc: string | null;
  origin: Origin;
  badge: Badge;
}

export interface SensorScorecard {
  sensor_id: string;
  variable: string;
  grade: TrustGrade;
  score: number;
  top_issue: QCFlagName | null;
  excluded_from_advice: boolean;
  flag_counts: Record<string, number>;
}

export interface KPIValue {
  key: KPIKey;
  status: KPIStatus;
  value: number | string | null;
  unit: string | null;
  display_en: string;
  display_el: string;
  detail_en: string | null;
  detail_el: string | null;
  estimated: boolean;
  fact_ids: string[];
}

export interface ActionParams {
  when_utc: string | null;
  mm: number | null;
  mm_source: "config_default" | "user" | "none";
  hours: number | null;
  eur: number | null;
}

export interface AudioClip {
  parcel_id: string;
  locale: Locale;
  final_spoken_text: string;
  caption_en: string;
  duration_s: number;
  audio_path: string;
  sha256: string;
}

export interface ActionCard {
  parcel_id: string;
  verdict: Verdict;
  urgency_rank: number;
  headline_en: string;
  headline_el: string;
  spoken_brief_en: string;
  spoken_brief_el: string;
  params: ActionParams;
  kpis: KPIValue[];
  fact_ids: string[];
  card_skeleton_hash: string;
  audio: AudioClip[];
}

export interface SeriesPoint {
  ts_utc: string;
  value: number | null;
  flagged: boolean;
  imputed: boolean;
}

export interface ChartSeries {
  sensor_id: string;
  variable: string;
  unit: string;
  raw: SeriesPoint[];
  cleaned: SeriesPoint[];
  callout_en: string | null;
  callout_el: string | null;
  callout_ts_utc: string | null;
}

/** What a naive system would say on raw data vs. what we say after QC. */
export interface VerdictPair {
  raw: Verdict;
  cleaned: Verdict;
}

/** Declared, unmeasured inputs. Rendered as one read-only chip. */
export interface Assumptions {
  area_ha: number;
  irrigation_type: "drip" | "sprinkler";
  tariff_eur_m3: number;
  baseline_mm: number;
  horizon_days: number;
  default_mm: number;
  kpa_fc: number;
  kpa_refill: number;
  flow_mm_per_hour: number;
  origin: "assumed";
}

export interface Parcel {
  parcel_id: string;
  name_en: string;
  name_el: string;
  crop_en: string;
  crop_el: string;
  aliases: string[];
  card: ActionCard;
  verdict_pair: VerdictPair;
  scorecards: SensorScorecard[];
  facts: GroundedFact[];
  series: ChartSeries | null;
  assumptions: Assumptions;
  latest_obs_utc: string | null;
}

export interface Capability {
  capability: string;
  available: boolean;
  reason_en: string | null;
}

export interface CapabilityReport {
  items: Capability[];
}

export interface Provenance {
  source_dataset_id: string;
  title: string;
  ds2_component: string | null;
  endpoint_path: string | null;
  fetched_at_utc: string | null;
  window_start_utc: string | null;
  window_end_utc: string | null;
  origin: Origin;
  badge: Badge;
}

export interface Citation {
  short: string;
  used_for_en: string;
}

export interface ProofStats {
  regression: string;
  clean_false_events: string;
  llm_context_tokens: number | null;
}

export interface Manifest {
  bundle_version: string;
  contract_version: string;
  data_source: DataSource;
  hero_parcel_id: string;
  hero_narrative: HeroNarrative;
  demo_clock_utc: string;
  fetched_at_utc: string | null;
  data_span_days: number;
  cadence_s: number | null;
  checksums: Record<string, string>;
}

/** data/snapshots/latest/bundle_state.json — produced by Person A, served by Person B. */
export interface BundleState {
  manifest: Manifest;
  capability_report: CapabilityReport;
  provenance: Provenance[];
  citations: Citation[];
  proof_stats: ProofStats;
  parcels: Parcel[];
}

/** One row of get_farm_status(); also GET /api/parcels item. */
export interface ParcelSummary {
  parcel_id: string;
  name_en: string;
  name_el: string;
  crop_en: string;
  crop_el: string;
  verdict: Verdict;
  urgency_rank: number;
  reserve_pct: number | null;
  trust_grade: TrustGrade | null;
  latest_value_kpa: number | null;
  headline_en: string;
  headline_el: string;
  fact_ids: string[];
}

export interface FarmStatus {
  demo_clock_utc: string;
  parcels: ParcelSummary[];
}

export interface SimulationResult {
  parcel_id: string;
  planned_mm: number;
  baseline_mm: number;
  delta_mm: number;
  area_ha: number;
  delta_m3: number;
  delta_eur: number;
  tariff_eur_m3: number;
  irrigation_hours: number;
  horizon_days: number;
  facts: GroundedFact[];
  fact_ids: string[];
}

export interface ToolError {
  code: ToolErrorCode;
  message_en: string;
  message_el: string;
  candidates: string[];
}

export interface ErrorResponse {
  error: "not_found" | "bad_request" | "unavailable" | "internal";
  message: string;
}

/** GET /api/status */
export interface StatusResponse {
  manifest: Manifest;
  capability_report: CapabilityReport;
  provenance: Provenance[];
  citations: Citation[];
  proof_stats: ProofStats;
}

/** GET /api/parcels */
export interface ParcelsResponse {
  demo_clock_utc: string;
  parcels: ParcelSummary[];
}

/** POST /api/ask */
export interface AskRequest {
  question: string;
  locale: Locale | null;
  parcel_id: string | null;
  history: string[];
}

export interface ToolCall {
  name: ToolName;
  args: Record<string, string | number | null>;
  ok: boolean;
  elapsed_ms: number;
}

export interface AskResponse {
  status: AskStatus;
  planner_mode: "llm" | "deterministic_fallback";
  fallback_reason: FallbackReason | null;
  locale: Locale;
  answer_text: string;
  tool_call: ToolCall | null;
  facts: GroundedFact[];
  fact_ids: string[];
  clarification_options: string[];
  elapsed_ms: number;
}

/** POST /api/ds2/verify-live */
export interface VerifyLiveResponse {
  call_status: "ok" | "unavailable";
  coverage: "comparable" | "not_comparable" | null;
  ds2_component: string | null;
  endpoint_path: string | null;
  window_start_utc: string | null;
  window_end_utc: string | null;
  overlap_count: number;
  flags_agree: boolean | null;
  message_en: string;
  checked_at_utc: string;
}

export interface HealthResponse {
  status: "ok";
  contract_version: string;
  bundle_version: string;
}
