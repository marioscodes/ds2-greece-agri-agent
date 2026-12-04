"""Build the frozen worked fixture: contracts/fixtures/bundle_state.json.

SHAPE is frozen; VALUES are synthetic placeholders that Person A's real pipeline replaces
(every observation/fact here is origin="synthetic" or "assumed").

Covers edge states on purpose:
  P1 hero  -> CHECK_SENSOR, probe stuck 31h (grade D), water_tank UNAVAILABLE, raw/cleaned verdict differ, audio EN+EL
  P2       -> WATER, grade A, audio EN+EL (backup)
  P3       -> NO_WATER, grade B, no audio (transcript only)

Usage: uv run python scripts/make_fixture.py
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from contracts.models import (  # noqa: E402
    CONTRACT_VERSION,
    ActionCard,
    ActionParams,
    Assumptions,
    AudioClip,
    BundleState,
    Capability,
    CapabilityReport,
    ChartSeries,
    Citation,
    GroundedFact,
    KPIValue,
    Manifest,
    Parcel,
    ProofStats,
    Provenance,
    SensorScorecard,
    SeriesPoint,
    VerdictPair,
    AskResponse,
    ErrorResponse,
    HealthResponse,
    ParcelsResponse,
    StatusResponse,
    ToolCall,
    VerifyLiveResponse,
)

OUT = ROOT / "contracts" / "fixtures" / "bundle_state.json"
UTC = timezone.utc
DEMO_CLOCK = datetime(2026, 7, 15, 9, 0, tzinfo=UTC)  # max observed ts_utc (summer window)
NEXT_PREDAWN = datetime(2026, 7, 16, 2, 0, tzinfo=UTC)  # 05:00 Europe/Athens (EEST, UTC+3)
DATASET = "agronit-thessaly-soil-tension-v1"
PLACEHOLDER_SHA = "0" * 64  # real MP3 hashes arrive with the release bundle


def fact(fid, pid, kind, en, el, value, unit=None, ts=None, origin="synthetic", badge="DS2-PATTERN"):
    return GroundedFact(
        fact_id=fid, parcel_id=pid, kind=kind, label_en=en, label_el=el,
        value=value, unit=unit, ts_utc=ts, origin=origin, badge=badge,
    )


def skeleton_hash(pid, verdict, params: ActionParams, fact_ids):
    blob = json.dumps([pid, verdict, params.model_dump(mode="json"), sorted(fact_ids)], sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def kpi_tank(pct, fids, estimated=False):
    if pct is None:
        return KPIValue(key="water_tank", status="unavailable", value=None, unit="pct",
                        display_en="—", display_el="—",
                        detail_en="No trusted probe, no water-balance inputs",
                        detail_el="Χωρίς αξιόπιστο αισθητήρα ή ισοζύγιο νερού", fact_ids=fids)
    status = "flagged" if pct <= 25 else "caution" if pct <= 50 else "ok"
    return KPIValue(key="water_tank", status=status, value=pct, unit="pct",
                    display_en=f"{pct:.0f}%", display_el=f"{pct:.0f}%",
                    detail_en="Soil-tension reserve", detail_el="Απόθεμα τάσης εδάφους",
                    estimated=estimated, fact_ids=fids)


def kpi_trust(grade, fids):
    status = {"A": "ok", "B": "ok", "C": "caution", "D": "flagged"}[grade]
    return KPIValue(key="sensor_trust", status=status, value=grade, unit=None,
                    display_en=f"Grade {grade}", display_el=f"Βαθμός {grade}", fact_ids=fids)


def kpi_savings(m3, a: Assumptions, fids):
    if m3 is None:
        return KPIValue(key="water_savings", status="unavailable", value=None, unit="m3",
                        display_en="—", display_el="—",
                        detail_en="Fix sensor first", detail_el="Πρώτα έλεγχος αισθητήρα", fact_ids=fids)
    sign = "+" if m3 >= 0 else "−"
    return KPIValue(
        key="water_savings", status="ok" if m3 >= 0 else "caution", value=m3, unit="m3",
        display_en=f"{sign}{abs(m3):.0f} m³", display_el=f"{sign}{abs(m3):.0f} m³",
        detail_en=f"vs calendar, {a.area_ha:g} ha, next {a.horizon_days} d",
        detail_el=f"έναντι ημερολογίου, {a.area_ha:g} ha, επόμενες {a.horizon_days} ημ.",
        fact_ids=fids,
    )


def assumptions(area, itype, default_mm):
    return Assumptions(area_ha=area, irrigation_type=itype, tariff_eur_m3=0.15, baseline_mm=35.0,
                       horizon_days=7, default_mm=default_mm, kpa_fc=20.0, kpa_refill=60.0,
                       flow_mm_per_hour=4.0)


def assumption_facts(pid, a: Assumptions):
    return [
        fact(f"{pid}.assume.area_ha", pid, "assumption", "Parcel area", "Έκταση αγροτεμαχίου", a.area_ha, "ha", origin="assumed"),
        fact(f"{pid}.assume.tariff", pid, "assumption", "Water tariff", "Τιμή νερού", a.tariff_eur_m3, "EUR/m3", origin="assumed"),
        fact(f"{pid}.assume.baseline_mm", pid, "assumption", "Calendar schedule dose", "Δόση ημερολογίου", a.baseline_mm, "mm", origin="assumed"),
    ]


def hero_series():
    raw, cleaned = [], []
    start = DEMO_CLOCK - timedelta(hours=47)
    for h in range(48):
        ts = start + timedelta(hours=h)
        stuck = h >= 17  # last 31 h flat
        v = 31.0 if stuck else round(18.0 + 0.75 * h, 1)
        raw.append(SeriesPoint(ts_utc=ts, value=v, flagged=stuck))
        cleaned.append(SeriesPoint(ts_utc=ts, value=None if stuck else v, flagged=stuck))
    return ChartSeries(
        sensor_id="WM-3", variable="soil_tension", unit="kPa", raw=raw, cleaned=cleaned,
        callout_en="Probe #3 flat 31h → excluded", callout_el="Αισθητήρας #3 σταθερός 31ω → εξαιρέθηκε",
        callout_ts_utc=start + timedelta(hours=17),
    )


def parcel_p1():
    pid = "P1"
    a = assumptions(1.2, "drip", 25.0)
    facts = [
        fact(f"{pid}.WM-3.latest", pid, "observed", "Soil tension (probe #3)", "Τάση εδάφους (αισθητήρας #3)", 31.0, "kPa", DEMO_CLOCK),
        fact(f"{pid}.WM-3.stuck_hours", pid, "derived", "Hours with zero variance", "Ώρες χωρίς μεταβολή", 31, "h", DEMO_CLOCK),
        fact(f"{pid}.WM-3.uplink_rate", pid, "derived", "Received uplinks vs expected", "Ληφθέντα πακέτα έναντι αναμενόμενων", 0.96, "ratio", DEMO_CLOCK),
        fact(f"{pid}.WM-3.grade", pid, "derived", "Sensor trust grade", "Βαθμός αξιοπιστίας", "D", None, DEMO_CLOCK),
        *assumption_facts(pid, a),
    ]
    params = ActionParams()
    fids = [f"{pid}.WM-3.stuck_hours", f"{pid}.WM-3.uplink_rate", f"{pid}.WM-3.grade"]
    card = ActionCard(
        parcel_id=pid, verdict="CHECK_SENSOR", urgency_rank=1,
        headline_en="Check probe #3 before watering",
        headline_el="Ελέγξτε τον αισθητήρα #3",
        spoken_brief_en="Probe three has been frozen for thirty-one hours. Check it before you water.",
        spoken_brief_el="Ο αισθητήρας τρία είναι κολλημένος 31 ώρες. Ελέγξτε τον πριν ποτίσετε.",
        params=params,
        kpis=[kpi_tank(None, []), kpi_trust("D", [f"{pid}.WM-3.grade"]), kpi_savings(None, a, [])],
        fact_ids=fids, card_skeleton_hash=skeleton_hash(pid, "CHECK_SENSOR", params, fids),
        audio=[
            AudioClip(parcel_id=pid, locale="el", final_spoken_text="Ο αισθητήρας τρία είναι κολλημένος 31 ώρες. Ελέγξτε τον πριν ποτίσετε.",
                      caption_en="Probe three has been frozen for 31 hours. Check it before you water.",
                      duration_s=7.2, audio_path="api/audio/P1_el.mp3", sha256=PLACEHOLDER_SHA),
            AudioClip(parcel_id=pid, locale="en", final_spoken_text="Probe three has been frozen for thirty-one hours. Check it before you water.",
                      caption_en="Probe three has been frozen for 31 hours. Check it before you water.",
                      duration_s=6.4, audio_path="api/audio/P1_en.mp3", sha256=PLACEHOLDER_SHA),
        ],
    )
    return Parcel(
        parcel_id=pid, name_en="North Peach Orchard", name_el="Βόρειος Οπωρώνας Ροδακινιάς",
        crop_en="peach", crop_el="ροδακινιά", aliases=["north", "βόρειος", "ροδάκινα", "peaches"],
        card=card, verdict_pair=VerdictPair(raw="NO_WATER", cleaned="CHECK_SENSOR"),
        scorecards=[SensorScorecard(sensor_id="WM-3", variable="soil_tension", grade="D", score=22,
                                    top_issue="STUCK", excluded_from_advice=True, flag_counts={"STUCK": 31})],
        facts=facts, series=hero_series(), assumptions=a, latest_obs_utc=DEMO_CLOCK,
    )


def parcel_simple(pid, name_en, name_el, crop_en, crop_el, aliases, kpa, grade, score, verdict, rank, with_audio):
    a = assumptions(2.0 if pid == "P2" else 1.5, "sprinkler" if pid == "P2" else "drip", 25.0)
    reserve = max(0.0, min(1.0, (a.kpa_refill - kpa) / (a.kpa_refill - a.kpa_fc))) * 100
    planned = a.default_mm if verdict == "WATER" else 0.0
    m3 = round((a.baseline_mm - planned) * 10 * a.area_ha, 1)
    facts = [
        fact(f"{pid}.WM-1.latest", pid, "observed", "Soil tension", "Τάση εδάφους", kpa, "kPa", DEMO_CLOCK),
        fact(f"{pid}.reserve_pct", pid, "derived", "Soil-tension reserve", "Απόθεμα τάσης εδάφους", round(reserve, 1), "pct", DEMO_CLOCK),
        fact(f"{pid}.WM-1.grade", pid, "derived", "Sensor trust grade", "Βαθμός αξιοπιστίας", grade, None, DEMO_CLOCK),
        fact(f"{pid}.savings_m3", pid, "derived", "Scenario difference vs calendar", "Διαφορά σεναρίου έναντι ημερολογίου", m3, "m3", DEMO_CLOCK),
        *assumption_facts(pid, a),
    ]
    if verdict == "WATER":
        params = ActionParams(when_utc=NEXT_PREDAWN, mm=a.default_mm, mm_source="config_default",
                              hours=a.default_mm / a.flow_mm_per_hour,
                              eur=round(a.default_mm * 10 * a.area_ha * a.tariff_eur_m3, 2))
        h_en, h_el = "Water 25 mm before dawn", "Ποτίστε 25 mm πριν ξημερώσει"
        s_en = "Soil is drying. Water twenty-five millimetres tomorrow at five in the morning."
        s_el = "Το χώμα στεγνώνει. Ποτίστε 25 χιλιοστά αύριο στις πέντε το πρωί."
    else:
        params = ActionParams()
        h_en, h_el = "No water needed today", "Δεν χρειάζεται πότισμα σήμερα"
        s_en = "Soil moisture is fine. No watering needed today."
        s_el = "Η υγρασία του εδάφους είναι καλή. Δεν χρειάζεται πότισμα σήμερα."
    fids = [f"{pid}.WM-1.latest", f"{pid}.reserve_pct", f"{pid}.WM-1.grade"]
    audio = []
    if with_audio:
        audio = [
            AudioClip(parcel_id=pid, locale="el", final_spoken_text=s_el, caption_en=s_en, duration_s=6.8,
                      audio_path=f"api/audio/{pid}_el.mp3", sha256=PLACEHOLDER_SHA),
            AudioClip(parcel_id=pid, locale="en", final_spoken_text=s_en, caption_en=s_en, duration_s=6.1,
                      audio_path=f"api/audio/{pid}_en.mp3", sha256=PLACEHOLDER_SHA),
        ]
    card = ActionCard(
        parcel_id=pid, verdict=verdict, urgency_rank=rank, headline_en=h_en, headline_el=h_el,
        spoken_brief_en=s_en, spoken_brief_el=s_el, params=params,
        kpis=[kpi_tank(round(reserve, 1), [f"{pid}.reserve_pct"]),
              kpi_trust(grade, [f"{pid}.WM-1.grade"]),
              kpi_savings(m3, a, [f"{pid}.savings_m3"])],
        fact_ids=fids, card_skeleton_hash=skeleton_hash(pid, verdict, params, fids), audio=audio,
    )
    return Parcel(
        parcel_id=pid, name_en=name_en, name_el=name_el, crop_en=crop_en, crop_el=crop_el, aliases=aliases,
        card=card, verdict_pair=VerdictPair(raw=verdict, cleaned=verdict),
        scorecards=[SensorScorecard(sensor_id="WM-1", variable="soil_tension", grade=grade, score=score,
                                    top_issue=None if grade == "A" else "GAP_SHORT", excluded_from_advice=False,
                                    flag_counts={} if grade == "A" else {"GAP_SHORT": 2})],
        facts=facts, series=None, assumptions=a, latest_obs_utc=DEMO_CLOCK,
    )


def build() -> BundleState:
    parcels = [
        parcel_p1(),
        parcel_simple("P2", "East Cotton Field", "Ανατολικό Χωράφι Βαμβακιού", "cotton", "βαμβάκι",
                      ["east", "ανατολικό", "βαμβάκια"], 55.0, "A", 94, "WATER", 2, True),
        parcel_simple("P3", "South Maize Field", "Νότιο Χωράφι Καλαμποκιού", "maize", "καλαμπόκι",
                      ["south", "νότιο", "corn"], 28.0, "B", 81, "NO_WATER", 3, False),
    ]
    return BundleState(
        manifest=Manifest(
            bundle_version="fixture-1.0.0", contract_version=CONTRACT_VERSION, data_source="fixtures",
            hero_parcel_id="P1", hero_narrative="fault", demo_clock_utc=DEMO_CLOCK,
            fetched_at_utc=None, data_span_days=14.0, cadence_s=900,
        ),
        capability_report=CapabilityReport(items=[
            Capability(capability="soil_tension", available=True),
            Capability(capability="stuck_vs_outage_test", available=True),
            Capability(capability="air_temp_rh", available=True),
            Capability(capability="irrigation_log", available=False, reason_en="Not in pilot feed"),
            Capability(capability="et0_comparison", available=False, reason_en="< 7 matched days with ET0 ≥ 2 mm/d"),
        ]),
        provenance=[Provenance(
            source_dataset_id=DATASET, title="AgroNIT Thessaly soil tension (synthetic fixture)",
            ds2_component=None, endpoint_path=None, fetched_at_utc=None,
            window_start_utc=DEMO_CLOCK - timedelta(days=14), window_end_utc=DEMO_CLOCK,
            origin="synthetic", badge="DS2-PATTERN",
        )],
        citations=[
            Citation(short="Shock & Wang (2011), HortScience 46(2)", used_for_en="Watermark refill thresholds"),
            Citation(short="Pearson et al. (2016), EURASIP", used_for_en="Hampel spike filter"),
        ],
        proof_stats=ProofStats(regression="not assessed", clean_false_events="not assessed"),
        parcels=parcels,
    )


def dump(path: Path, model) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(model.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n")
    print(f"wrote {path.relative_to(ROOT)}")


def api_examples(bundle: BundleState) -> dict[str, object]:
    """One example per /api/* response shape and edge state."""
    from services.preprocess import tools

    tools.load_bundle.cache_clear()
    farm = tools.get_farm_status()
    sim = tools.simulate_irrigation_plan("βαμβάκι", "25,5")
    hero = bundle.parcels[0]
    hero_facts = [f for f in hero.facts if f.fact_id in hero.card.fact_ids]
    checked = DEMO_CLOCK + timedelta(days=142)
    return {
        "health": HealthResponse(status="ok", contract_version=CONTRACT_VERSION,
                                 bundle_version=bundle.manifest.bundle_version),
        "status": StatusResponse(manifest=bundle.manifest, capability_report=bundle.capability_report,
                                 provenance=bundle.provenance, citations=bundle.citations,
                                 proof_stats=bundle.proof_stats),
        "parcels": ParcelsResponse(demo_clock_utc=farm.demo_clock_utc, parcels=farm.parcels),
        "parcel_detail_P1": hero,
        "error_404": ErrorResponse(error="not_found", message="Unknown parcel 'P9'"),
        "ask_answered_simulation_el": AskResponse(
            status="answered", planner_mode="deterministic_fallback", fallback_reason="no_key", locale="el",
            answer_text=f"Με 25,5 mm στο Ανατολικό Χωράφι Βαμβακιού εξοικονομείτε {sim.delta_m3:g} m³ "
                        f"(€{sim.delta_eur:g}) έναντι του ημερολογίου σε {sim.horizon_days} ημέρες.",
            tool_call=ToolCall(name="simulate_irrigation_plan",
                               args={"parcel": "βαμβάκι", "planned_mm": "25,5", "tariff_eur_m3": None},
                               ok=True, elapsed_ms=1.8),
            facts=sim.facts, fact_ids=sim.fact_ids, elapsed_ms=12.4),
        "ask_answered_diagnostics_en_llm": AskResponse(
            status="answered", planner_mode="llm", locale="en",
            answer_text="Don't water the North Peach Orchard yet: probe #3 has been flat for 31 hours "
                        "(grade D), so its reading is excluded. Check the probe first.",
            tool_call=ToolCall(name="get_parcel_diagnostics", args={"parcel": "peach"}, ok=True, elapsed_ms=2.1),
            facts=hero_facts, fact_ids=hero.card.fact_ids, elapsed_ms=1840.0),
        "ask_clarification": AskResponse(
            status="clarification", planner_mode="deterministic_fallback", fallback_reason="no_key", locale="en",
            answer_text="Which parcel do you mean?",
            tool_call=ToolCall(name="get_parcel_diagnostics", args={"parcel": "field"}, ok=False, elapsed_ms=0.9),
            facts=[], fact_ids=[], clarification_options=["East Cotton Field", "South Maize Field"], elapsed_ms=8.0),
        "ask_out_of_range": AskResponse(
            status="error", planner_mode="deterministic_fallback", fallback_reason="no_key", locale="en",
            answer_text="Dose must be a number from 0 to 100 mm.",
            tool_call=ToolCall(name="simulate_irrigation_plan", args={"parcel": "cotton", "planned_mm": "250"},
                               ok=False, elapsed_ms=0.7),
            facts=[], fact_ids=[], elapsed_ms=7.5),
        "ask_refusal": AskResponse(
            status="refusal", planner_mode="llm", locale="el",
            answer_text="Απαντώ μόνο σε ερωτήσεις για το πότισμα και τους αισθητήρες των αγροτεμαχίων σας.",
            tool_call=None, facts=[], fact_ids=[], elapsed_ms=950.0),
        "verify_live_comparable": VerifyLiveResponse(
            call_status="ok", coverage="comparable", ds2_component="DS2 Data Share (DSHARE)",
            endpoint_path="/dshare/api/v1/datasets/agronit-thessaly-soil-tension-v1/observations",
            window_start_utc=DEMO_CLOCK - timedelta(days=2), window_end_utc=DEMO_CLOCK,
            overlap_count=192, flags_agree=True,
            message_en="Live DS2 pull matches snapshot: 192 overlapping readings, same QC flags.",
            checked_at_utc=checked),
        "verify_live_unavailable": VerifyLiveResponse(
            call_status="unavailable", coverage=None, ds2_component="DS2 Data Share (DSHARE)",
            endpoint_path=None, window_start_utc=None, window_end_utc=None, overlap_count=0, flags_agree=None,
            message_en="DS2 endpoint unreachable within 5 s; serving verified snapshot.", checked_at_utc=checked),
    }


def main():
    bundle = build()
    dump(OUT, bundle)
    for name, model in api_examples(bundle).items():
        dump(OUT.parent / "api" / f"{name}.json", model)


if __name__ == "__main__":
    main()
