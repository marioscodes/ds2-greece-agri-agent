"""obs_long (QC'd) -> SensorScorecard -> verdict -> facts/KPIs/ActionCard -> BundleState.

Verdict precedence (docs/SCIENCE_AND_PRESENTATION.md §1B, MVP): CHECK_SENSOR > WATER > NO_WATER.
Every number shown downstream is a GroundedFact with a deterministic fact_id.
"""

from __future__ import annotations

import hashlib
import json
import re
import statistics
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from contracts.models import (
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
)
from services.preprocess.qc import Event, QCResult

UTC = timezone.utc
ATHENS = ZoneInfo("Europe/Athens")
CONFIG = Path(__file__).with_name("parcels.yaml")
FAULTS = {"STUCK", "OUTAGE", "OUT_OF_RANGE", "SPIKE", "DUPLICATE_CONFLICT", "AIR_GAP"}
SCORE_WINDOW = timedelta(hours=48)
STALE = timedelta(hours=24)
SERIES_WINDOW = timedelta(days=14)  # the full real window: short windows left outage parcels with ~3 points
VERDICT_ORDER = {"CHECK_SENSOR": 0, "WATER": 1, "NO_WATER": 2}
CITATIONS = [
    Citation(short="Shock & Wang (2011), HortScience 46(2)", used_for_en="Watermark refill thresholds"),
    Citation(short="Pearson et al. (2016), EURASIP", used_for_en="Hampel spike filter"),
]


# --------------------------------------------------------------------------- config


def load_config(path: Path = CONFIG, extra: Path | None = None) -> dict:
    """Base defaults + parcels; `extra` (e.g. generated parcels_agronit.yaml) adds/overrides parcels."""
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    if extra:
        cfg.setdefault("parcels", {}).update(yaml.safe_load(extra.read_text(encoding="utf-8")).get("parcels", {}))
    return cfg


def parcel_meta(cfg: dict, pid: str) -> dict:
    d = dict(cfg["defaults"])
    d.update({"name_en": f"Parcel {pid}", "name_el": f"Αγροτεμάχιο {pid}", "crop_en": "unknown crop",
              "crop_el": "άγνωστη καλλιέργεια", "aliases": [], "primary_probe": None})
    d.update(cfg.get("parcels", {}).get(pid, {}))
    return d


def assumptions_of(m: dict) -> Assumptions:
    if not m["kpa_refill"] > m["kpa_fc"]:
        raise ValueError("kpa_refill must be > kpa_fc")
    return Assumptions(**{k: m[k] for k in Assumptions.model_fields if k != "origin"})


# --------------------------------------------------------------------------- helpers


def _fact(fid, pid, kind, en, el, value, unit=None, ts=None, origin="synthetic", badge="DS2-PATTERN"):
    return GroundedFact(fact_id=fid, parcel_id=pid, kind=kind, label_en=en, label_el=el,
                        value=value, unit=unit, ts_utc=ts, origin=origin, badge=badge)


def skeleton_hash(pid, verdict, params: ActionParams, fact_ids) -> str:
    blob = json.dumps([pid, verdict, params.model_dump(mode="json"), sorted(fact_ids)], sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def probe_no(sensor_id: str) -> str:
    g = re.match(r"gateway_(\d+)", sensor_id)  # AgroNIT "gateway_24/node_1" -> "24"
    if g:
        return g.group(1)
    m = re.search(r"(\d+)\D*$", sensor_id)
    return m.group(1) if m else sensor_id


def next_predawn(clock: datetime) -> datetime:
    local = clock.astimezone(ATHENS)
    at5 = local.replace(hour=5, minute=0, second=0, microsecond=0)
    if at5 <= local:
        at5 += timedelta(days=1)
    return at5.astimezone(UTC)


def _received(r: dict, has_uplinks: bool) -> bool:
    return r["value"] is not None and (r["uplink_id"] or not has_uplinks)


# --------------------------------------------------------------------------- scorecards


@dataclass
class SensorStats:
    card: SensorScorecard
    uplink_rate: float | None
    last_received: datetime | None
    latest: dict | None  # last row with a value
    last_valid: dict | None  # last row with no fault flag
    events: list[Event]


def score_sensor(series: list[dict], events: list[Event], clock: datetime) -> SensorStats:
    first = series[0]
    has_up = any(r["uplink_id"] for r in series)
    cad = next((r["expected_cadence_s"] for r in series if r["expected_cadence_s"]), None)
    recent = [r for r in series if r["ts_utc"] > clock - SCORE_WINDOW]
    rec = [r for r in recent if _received(r, has_up)]
    expected = SCORE_WINDOW.total_seconds() / cad if cad else None
    completeness = min(1.0, len(rec) / expected) if expected else 1.0
    fault_recent = sum(1 for r in recent if FAULTS & set(r["qc_flags"])) / max(1, len(recent))
    fault_all = sum(1 for r in series if FAULTS & set(r["qc_flags"])) / len(series)
    point_faults = sum(1 for r in series if {"SPIKE", "OUT_OF_RANGE", "DUPLICATE_CONFLICT"} & set(r["qc_flags"]))

    score = 100 * completeness * (1 - fault_recent) - 150 * fault_all - 4 * point_faults
    with_value = [r for r in series if r["value"] is not None]
    latest = with_value[-1] if with_value else None
    received_all = [r for r in series if _received(r, has_up)]
    last_received = received_all[-1]["ts_utc"] if received_all else None
    if latest and {"STUCK", "OUTAGE", "OUT_OF_RANGE"} & set(latest["qc_flags"]):
        score = min(score, 30)
    if last_received is None or clock - last_received > STALE:
        score = min(score, 40)
    score = int(max(0, min(100, round(score))))
    grade = "A" if score >= 90 else "B" if score >= 75 else "C" if score >= 50 else "D"

    counts = Counter(f for r in series for f in r["qc_flags"])
    faults = [f for f, _ in counts.most_common() if f in FAULTS]
    top = faults[0] if faults else (counts.most_common(1)[0][0] if counts else None)
    my_events = [e for e in events if e.sensor_id == first["sensor_id"] and e.variable == first["variable"]
                 and e.parcel_id == first["parcel_id"]]
    valid = [r for r in with_value if _received(r, has_up) and not r["is_imputed"]
             and r["ts_utc"] <= clock and not FAULTS & set(r["qc_flags"])]
    return SensorStats(
        card=SensorScorecard(sensor_id=first["sensor_id"], variable=first["variable"], grade=grade, score=score,
                             top_issue=top, excluded_from_advice=grade == "D", flag_counts=dict(counts)),
        uplink_rate=round(completeness, 2) if has_up and expected else None,
        last_received=last_received, latest=latest, last_valid=valid[-1] if valid else None,
        events=my_events,
    )


# --------------------------------------------------------------------------- KPIs


def kpi_tank(pct, fids, detail_en="Soil-tension reserve", detail_el="Απόθεμα τάσης εδάφους"):
    if pct is None:
        return KPIValue(key="water_tank", status="unavailable", value=None, unit="pct",
                        display_en="—", display_el="—",
                        detail_en="No trusted probe, no water-balance inputs",
                        detail_el="Χωρίς αξιόπιστο αισθητήρα ή ισοζύγιο νερού", fact_ids=fids)
    status = "flagged" if pct <= 25 else "caution" if pct <= 50 else "ok"
    return KPIValue(key="water_tank", status=status, value=pct, unit="pct",
                    display_en=f"{pct:.0f}%", display_el=f"{pct:.0f}%",
                    detail_en=detail_en, detail_el=detail_el, fact_ids=fids)


def kpi_trust(grade, fids):
    if grade is None:
        return KPIValue(key="sensor_trust", status="unavailable", value=None, unit=None,
                        display_en="—", display_el="—", detail_en="No soil probe", detail_el="Χωρίς αισθητήρα εδάφους",
                        fact_ids=fids)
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
        detail_el=f"έναντι σταθερού προγράμματος, {str(f'{a.area_ha:g}').replace('.', ',')} ha, επόμενες {a.horizon_days} ημ.",
        fact_ids=fids,
    )


# --------------------------------------------------------------------------- per parcel


def _series(rows: list[dict], sid: str, clock: datetime, ev: list[Event]) -> ChartSeries:
    win = [r for r in rows if r["ts_utc"] > clock - SERIES_WINDOW]
    raw, cleaned = [], []
    for r in win:
        bad = bool(FAULTS & set(r["qc_flags"]))
        raw.append(SeriesPoint(ts_utc=r["ts_utc"], value=r["value"], flagged=bad, imputed=r["is_imputed"]))
        cleaned.append(SeriesPoint(ts_utc=r["ts_utc"], value=None if bad else r["value"], flagged=bad,
                                   imputed=r["is_imputed"]))
    n = probe_no(sid)
    callout = (None, None, None)
    # without uplink IDs a "flat" run overlapping an outage is the forward-filled outage, so the outage wins
    no_uplinks = not any(r.get("uplink_id") for r in rows)
    order = {"AIR_GAP": -1, "STUCK": 0, "OUTAGE": 1, "SPIKE": 2} if not no_uplinks else {"AIR_GAP": -1, "OUTAGE": 0, "STUCK": 1, "SPIKE": 2}
    for e in sorted(ev, key=lambda e: (order.get(e.flag, 9), -e.end.timestamp())):  # most recent, as on the card
        if e.flag == "GAP_SHORT" or e.end <= clock - SERIES_WINDOW:
            continue
        mm = getattr(e, "irrigation_mm", 0)
        callout = {
            "AIR_GAP": (f"Probe #{n} ignored {mm:.0f} mm irrigation → excluded",
                        f"Αισθητήρας #{n}: δεν αντέδρασε σε πότισμα {mm:.0f} mm → εξαιρέθηκε"),
            "STUCK": (f"Probe #{n} flat {e.hours:.0f}h → excluded",
                      f"Αισθητήρας #{n} κολλημένος {e.hours:.0f} ώρες → εξαιρέθηκε"),
            "OUTAGE": (f"Probe #{n} silent {e.hours:.0f}h → outage, not stuck",
                       f"Αισθητήρας #{n} χωρίς σήμα {e.hours:.0f} ώρες → διακοπή, όχι κόλλημα"),
            "SPIKE": (f"Spike on probe #{n} → removed", f"Ακραία τιμή στον αισθητήρα #{n} → αφαιρέθηκε"),
        }[e.flag] + (e.start,)
        break
    return ChartSeries(sensor_id=sid, variable=rows[0]["variable"], unit=rows[0]["unit"], raw=raw, cleaned=cleaned,
                       callout_en=callout[0], callout_el=callout[1], callout_ts_utc=callout[2])


def build_parcel(pid: str, rows: list[dict], events: list[Event], clock: datetime, meta: dict,
                 audio_dir: Path | None, history_by_probe: dict[tuple[str, str], dict] | None = None
                 ) -> tuple[Parcel, bool]:
    a = assumptions_of(meta)
    origin = rows[0]["origin"]
    badge = "DS2-PATTERN"
    groups: dict[tuple, list[dict]] = {}
    for r in rows:
        if r["variable"] != "irrigation":  # event log, not a sensor: no scorecard
            groups.setdefault((r["sensor_id"], r["variable"]), []).append(r)
    stats = {k: score_sensor(sorted(v, key=lambda r: r["ts_utc"]), events, clock) for k, v in groups.items()}

    soil_var = "soil_tension"
    soil = {sid: s for (sid, var), s in stats.items() if var == soil_var}
    if not soil:
        soil_var = "soil_moisture"
        soil = {sid: s for (sid, var), s in stats.items() if var == soil_var}
    primary = meta.get("primary_probe") if meta.get("primary_probe") in soil else (
        max(soil, key=lambda sid: len(groups[(sid, soil_var)])) if soil else None)
    P = soil.get(primary)
    n = probe_no(primary) if primary else "?"
    is_vwc = P is not None and soil_var == "soil_moisture"
    fc, refill = (meta["vwc_fc"], meta["vwc_refill"]) if is_vwc else (a.kpa_fc, a.kpa_refill)
    if is_vwc and not fc > refill:
        raise ValueError("vwc_fc must be > vwc_refill")
    reserve_labels = ("Soil-moisture reserve", "Απόθεμα υγρασίας εδάφους") if is_vwc else (
        "Soil-tension reserve", "Απόθεμα τάσης εδάφους")

    def needs_water(value):
        return value <= refill if is_vwc else value >= refill

    def F(suffix, kind, en, el, value, unit=None, ts=None, o=origin):
        return _fact(f"{pid}.{suffix}", pid, kind, en, el, value, unit, ts, o, badge)

    facts: list[GroundedFact] = []
    for (sid, var), s in stats.items():
        is_primary_vwc = is_vwc and (sid, var) == (primary, soil_var)
        tag = sid if var == "soil_tension" or is_primary_vwc else f"{sid}.{var}"
        facts.append(F(f"{tag}.grade", "derived", f"Sensor trust grade ({sid} {var})",
                       f"Βαθμός αξιοπιστίας ({sid} {var})", s.card.grade, None, clock))
        if var != "soil_tension" and not is_primary_vwc and s.latest:
            last = s.last_valid  # never surface a rejected reading (e.g. the -1000 "no data" code) as "latest"
            facts.append(F(f"{tag}.latest", "observed", f"Latest valid {var} ({sid})",
                           f"Τελευταία έγκυρη τιμή {var} ({sid})", last["value"] if last else None,
                           s.latest["unit"], last["ts_utc"] if last else None))
        rejected = s.card.flag_counts.get("OUT_OF_RANGE", 0)
        if rejected:
            facts.append(F(f"{tag}.rejected_count", "derived", f"Readings rejected as out of range ({var})",
                           f"Μετρήσεις εκτός ορίων που απορρίφθηκαν ({var})", rejected, None, clock))
        for e in sorted(s.events, key=lambda e: e.end, reverse=True):  # most recent event wins
            if e.flag == "AIR_GAP" and (sid, var) == (primary, soil_var):
                facts.append(F(f"{tag}.air_gap_hours", "derived", "Hours pinned at dry ceiling after irrigation",
                               "Ώρες στο ανώτατο όριο ξηρότητας μετά το πότισμα", e.hours, "h", e.end))
                facts.append(F("irrigation_mm", "observed", "Irrigation logged (DS2 irrigation dataset)",
                               "Καταγεγραμμένο πότισμα (δεδομένα ποτίσματος DS2)", e.irrigation_mm, "mm", e.start))
                continue
            if e.flag not in ("STUCK", "OUTAGE"):
                continue
            key = "stuck_hours" if e.flag == "STUCK" else "outage_hours"
            if not any(f.fact_id == f"{pid}.{tag}.{key}" for f in facts):
                en, el = (("Hours with zero variance", "Ώρες χωρίς μεταβολή") if e.flag == "STUCK"
                          else ("Hours without received data", "Ώρες χωρίς λήψη δεδομένων"))
                facts.append(F(f"{tag}.{key}", "derived", en, el, e.hours, "h", e.end))
        spikes = sum(1 for e in s.events if e.flag == "SPIKE")
        if spikes:
            facts.append(F(f"{tag}.spike_count", "derived", "Spikes removed", "Ακραίες τιμές που αφαιρέθηκαν", spikes, None, clock))

    verdict_raw = "CHECK_SENSOR"
    reserve = None
    reason = "no_probe"
    if P:
        if P.uplink_rate is not None:
            facts.append(F(f"{primary}.uplink_rate", "derived", "Received uplinks vs expected (48 h)",
                           "Πακέτα που λήφθηκαν έναντι αναμενόμενων (48 ώρες)", P.uplink_rate, "ratio", clock))
        label_en, label_el, unit = ("Soil moisture", "Υγρασία εδάφους", "pct") if is_vwc else (
            "Soil tension", "Τάση εδάφους", "kPa")
        facts.append(F(f"{primary}.latest", "observed", f"{label_en} (probe #{n}), last reading",
                       f"{label_el} (αισθητήρας #{n}), τελευταία μέτρηση",
                       P.latest["value"] if P.latest else None, unit, P.latest["ts_utc"] if P.latest else None))
        if P.latest and P.latest["value"] is not None:
            verdict_raw = "WATER" if needs_water(P.latest["value"]) else "NO_WATER"
        stale = P.last_received is None or clock - P.last_received > STALE
        latest_flags = set(P.latest["qc_flags"]) if P.latest else set()
        if P.card.grade == "D" or stale or {"STUCK", "OUTAGE", "OUT_OF_RANGE", "AIR_GAP"} & latest_flags:
            current_run = next((e for e in P.events if "STUCK" in latest_flags
                                and e.flag == "STUCK" and e.end == P.latest["ts_utc"]), None)
            outage_in_run = current_run is not None and any(
                e.flag == "OUTAGE" and e.start < current_run.end and e.end > current_run.start
                for e in P.events
            )
            reason = ("outage" if "OUTAGE" in latest_flags or stale
                      else "air_gap" if "AIR_GAP" in latest_flags
                      else "outage" if outage_in_run else "stuck" if "STUCK" in latest_flags else "unreliable")
            if stale and P.last_received:
                hrs = round((clock - P.last_received).total_seconds() / 3600, 1)
                facts.append(F(f"{primary}.hours_since_data", "derived", "Hours since last received reading",
                               "Ώρες από την τελευταία μέτρηση", hrs, "h", clock))
        elif P.last_valid:
            reason = None
            value = P.last_valid["value"]
            fraction = (value - refill) / (fc - refill) if is_vwc else (refill - value) / (refill - fc)
            reserve = round(max(0.0, min(1.0, fraction)) * 100, 1)
            facts.append(F("reserve_pct", "derived", *reserve_labels, reserve, "pct",
                           P.last_valid["ts_utc"]))
            if P.last_valid is not P.latest:
                valid_key = "valid_vwc" if is_vwc else "valid_kpa"
                facts.append(F(f"{primary}.{valid_key}", "observed", f"Last trusted reading (probe #{n})",
                               f"Τελευταία αξιόπιστη μέτρηση (αισθητήρας #{n})", value, unit, P.last_valid["ts_utc"]))
        else:
            reason = "unreliable"
    verdict = "CHECK_SENSOR" if reason else ("WATER" if needs_water(P.last_valid["value"]) else "NO_WATER")
    pinned_fact_id = None
    history = history_by_probe.get((pid, primary)) if history_by_probe else None
    if reason in ("air_gap", "stuck") and history and history.get("pinned_since_utc"):
        pinned_since = datetime.fromisoformat(history["pinned_since_utc"])
        irrigations = history["irrigations_while_pinned"]
        pinned = F(f"{primary}.pinned_since", "derived", "At the dry ceiling (>=199 kPa) since",
                   "Στο όριο ξηρότητας (>=199 kPa) από",
                   pinned_since.astimezone(ATHENS).date().isoformat(), ts=pinned_since, o="real")
        facts.extend([
            pinned,
            F("irrigations_ignored", "derived", "Logged irrigations since then (probe did not react)",
              "Καταγεγραμμένα ποτίσματα από τότε (ο αισθητήρας δεν αντέδρασε)", irrigations["count"], o="real"),
            F("irrigation_ignored_mm", "derived", "Irrigation depth logged since then",
              "Ύψος ποτίσματος από τότε", irrigations["total_mm"], "mm", o="real"),
        ])
        pinned_fact_id = pinned.fact_id
        if history.get("pinned_share") is not None:
            facts.append(F(f"{primary}.pinned_share", "derived", "Share of hourly readings at the dry ceiling since then",
                           "Ποσοστό ωριαίων μετρήσεων στο όριο ξηρότητας από τότε",
                           round(history["pinned_share"] * 100, 1), "pct", o="real"))

    for key, en, el, val, unit in [
        ("area_ha", "Parcel area", "Έκταση αγροτεμαχίου", a.area_ha, "ha"),
        ("horizon_days", "Scenario horizon", "Χρονικός ορίζοντας σεναρίου", a.horizon_days, "days"),
        ("tariff", "Water tariff", "Τιμή νερού", a.tariff_eur_m3, "EUR/m3"),
        ("baseline_mm", "Calendar schedule dose", "Δόση σταθερού προγράμματος", a.baseline_mm, "mm"),
        ("kpa_refill", "Refill threshold", "Όριο ποτίσματος", a.kpa_refill, "kPa"),
        ("kpa_fc", "Field-capacity tension", "Τάση υδατοϊκανότητας", a.kpa_fc, "kPa"),
    ]:
        facts.append(_fact(f"{pid}.assume.{key}", pid, "assumption", en, el, val, unit, None, "assumed", "DS2-PATTERN"))
    if is_vwc:
        facts.append(F("assume.vwc_fc", "assumption", "Field-capacity moisture", "Υγρασία υδατοϊκανότητας",
                       fc, "pct", o="assumed"))
        facts.append(F("assume.vwc_refill", "assumption", "Refill threshold", "Όριο ποτίσματος",
                       refill, "pct", o="assumed"))

    # ---- card
    grade_fid = f"{pid}.{primary}.grade" if P else None
    if verdict == "CHECK_SENSOR":
        params, m3 = ActionParams(), None
        wanted = {"air_gap": ["air_gap_hours"], "stuck": ["stuck_hours"], "outage": ["hours_since_data", "outage_hours"]}.get(reason, [])
        have = {f.fact_id for f in facts}
        ev_key = next((f"{pid}.{primary}.{k}" for k in wanted if f"{pid}.{primary}.{k}" in have), None)
        hrs = next((f.value for f in facts if f.fact_id == ev_key), None)
        hrs_txt = f"{hrs:.0f}" if isinstance(hrs, (int, float)) else None
        irr = next((f for f in facts if f.fact_id == f"{pid}.irrigation_mm"), None)
        if reason == "air_gap" and irr:
            day = irr.ts_utc.astimezone(ATHENS)
            s_en = f"Probe {n} stayed bone-dry after {irr.value:.0f} mm of irrigation on {day:%-d %B}. Check it before you water."
            s_el = f"Ο αισθητήρας {n} δεν αντέδρασε σε πότισμα {irr.value:.0f} mm. Ελέγξτε τον πριν ποτίσετε."
        elif reason == "stuck" and hrs_txt:
            s_en = f"Probe {n} has been frozen for {hrs_txt} hours. Check it before you water."
            s_el = f"Ο αισθητήρας {n} είναι κολλημένος {hrs_txt} ώρες. Ελέγξτε τον πριν ποτίσετε."
        elif reason == "outage" and hrs_txt:
            s_en = f"Probe {n} has sent no data for {hrs_txt} hours. Check it before you water."
            s_el = f"Ο αισθητήρας {n} δεν στέλνει δεδομένα {hrs_txt} ώρες. Ελέγξτε τον πριν ποτίσετε."
        elif reason == "no_probe":
            s_en = "No soil probe reports for this field. Check the sensors before you water."
            s_el = "Κανένας αισθητήρας εδάφους δεν στέλνει δεδομένα. Ελέγξτε τους πριν ποτίσετε."
        else:
            s_en = f"Probe {n} readings are unreliable. Check it before you water."
            s_el = f"Οι μετρήσεις του αισθητήρα {n} δεν είναι αξιόπιστες. Ελέγξτε τον πριν ποτίσετε."
        h_en = f"Check probe #{n} before watering" if P else "Check soil sensors before watering"
        h_el = f"Ελέγξτε τον αισθητήρα #{n} πριν ποτίσετε" if P else "Ελέγξτε τους αισθητήρες εδάφους πριν ποτίσετε"
        fids = [x for x in (ev_key, f"{pid}.irrigation_mm" if reason == "air_gap" else None,
                            f"{pid}.{primary}.uplink_rate", grade_fid) if x and any(f.fact_id == x for f in facts)]
        if reason == "air_gap" and pinned_fact_id:
            fids.append(pinned_fact_id)
    else:
        planned = a.default_mm if verdict == "WATER" else 0.0
        m3 = round((a.baseline_mm - planned) * 10 * a.area_ha, 1)
        facts.append(F("savings_m3", "derived", "Scenario difference vs calendar",
                       "Διαφορά σεναρίου έναντι σταθερού προγράμματος", m3, "m3", clock))
        facts.append(F("savings_eur", "derived", "Cost difference vs calendar", "Διαφορά κόστους έναντι σταθερού προγράμματος",
                       round(m3 * a.tariff_eur_m3, 2), "EUR", clock))
        if verdict == "WATER":
            when = next_predawn(clock)
            params = ActionParams(when_utc=when, mm=a.default_mm, mm_source="config_default",
                                  hours=round(a.default_mm / a.flow_mm_per_hour, 2),
                                  eur=round(a.default_mm * 10 * a.area_ha * a.tariff_eur_m3, 2))
            mm = f"{a.default_mm:g}"
            h_en, h_el = f"Water {mm} mm before dawn", f"Ποτίστε {mm} mm πριν ξημερώσει"
            s_en = f"Soil is drying. Water {mm} millimetres before dawn, at 5 a.m."
            s_el = f"Το χώμα στεγνώνει. Ποτίστε {mm} χιλιοστά πριν ξημερώσει, στις 5 το πρωί."
        else:
            params = ActionParams()
            h_en, h_el = "No water needed today", "Δεν χρειάζεται πότισμα σήμερα"
            s_en = "Soil moisture is fine. No watering needed today."
            s_el = "Η υγρασία του εδάφους είναι καλή. Δεν χρειάζεται πότισμα σήμερα."
        fids = [f"{pid}.{primary}.latest", f"{pid}.reserve_pct", grade_fid]
        if verdict == "WATER":
            facts.append(F("plan.mm", "assumption", "Planned dose (config default)",
                           "Προγραμματισμένη δόση (προεπιλεγμένη ρύθμιση)", params.mm, "mm", o="assumed"))
            facts.append(F("plan.when", "derived", "Scheduled irrigation time", "Προγραμματισμένη ώρα ποτίσματος",
                           f"{when.astimezone(ATHENS):%H:%M} Europe/Athens", ts=when))
            fids.extend([f"{pid}.plan.mm", f"{pid}.plan.when"])

    kpis = [
        kpi_tank(reserve, [f"{pid}.reserve_pct"] if reserve is not None else [], *reserve_labels),
        kpi_trust(P.card.grade if P else None, [grade_fid] if grade_fid else []),
        kpi_savings(m3, a, [f"{pid}.savings_m3", f"{pid}.assume.area_ha", f"{pid}.assume.horizon_days",
                            f"{pid}.assume.baseline_mm"] if m3 is not None else []),
    ]
    audio = []
    for loc, text in (("el", s_el), ("en", s_en)):
        mp3 = audio_dir / f"{pid}_{loc}.mp3" if audio_dir else None
        if mp3 and mp3.exists():
            side = mp3.with_suffix(".json")
            dur = json.loads(side.read_text())["duration_s"] if side.exists() else round(len(text) / 14, 1)
            audio.append(AudioClip(parcel_id=pid, locale=loc, final_spoken_text=text, caption_en=s_en,
                                   duration_s=dur, audio_path=f"api/audio/{mp3.name}",
                                   sha256=hashlib.sha256(mp3.read_bytes()).hexdigest()))
    card = ActionCard(parcel_id=pid, verdict=verdict, urgency_rank=0, headline_en=h_en, headline_el=h_el,
                      spoken_brief_en=s_en, spoken_brief_el=s_el, params=params, kpis=kpis, fact_ids=fids,
                      card_skeleton_hash=skeleton_hash(pid, verdict, params, fids), audio=audio)
    soil_rows = groups.get((primary, soil_var), [])
    parcel = Parcel(
        parcel_id=pid, name_en=meta["name_en"], name_el=meta["name_el"], crop_en=meta["crop_en"],
        crop_el=meta["crop_el"], aliases=meta["aliases"], card=card,
        verdict_pair=VerdictPair(raw=verdict_raw, cleaned=verdict),
        scorecards=sorted((s.card for s in stats.values()), key=lambda c: (c.variable != soil_var, c.sensor_id)),
        facts=facts,
        series=_series(sorted(soil_rows, key=lambda r: r["ts_utc"]), primary, clock, P.events) if P else None,
        assumptions=a, latest_obs_utc=max((r["ts_utc"] for r in rows), default=None),
    )
    has_fault = bool(P and any(e.flag in ("STUCK", "OUTAGE", "SPIKE") for e in P.events))
    return parcel, has_fault


# --------------------------------------------------------------------------- bundle


def demo_clock(rows: list[dict]) -> datetime:
    """Max accepted observed ts_utc (received, in range). Never NOW()."""
    has_up = any(r["uplink_id"] for r in rows)
    ok = [r["ts_utc"] for r in rows if r["value"] is not None and not r["is_imputed"]
          and "OUT_OF_RANGE" not in r["qc_flags"] and (r["uplink_id"] or not has_up)]
    if not ok:
        raise ValueError("no accepted observations")
    return max(ok)


def build_bundle(qc: QCResult, *, data_source: str = "snapshot", provenance: list[Provenance] | None = None,
                 proof: ProofStats | None = None, audio_dir: Path | None = None, cfg: dict | None = None,
                 hero: str | None = None, history: list[dict] | None = None) -> BundleState:
    cfg = cfg or load_config()
    rows = qc.rows
    clock = demo_clock(rows)
    by_parcel: dict[str, list[dict]] = {}
    for r in rows:
        by_parcel.setdefault(r["parcel_id"], []).append(r)
    history_by_probe = {(entry["parcel_id"], entry["sensor_id"]): entry for entry in history or []}
    built = [build_parcel(pid, prs, qc.events, clock, parcel_meta(cfg, pid), audio_dir, history_by_probe)
             for pid, prs in sorted(by_parcel.items())]

    def urgency(item):
        p, _ = item
        tank = p.card.kpis[0].value
        return (VERDICT_ORDER[p.card.verdict], p.parcel_id != hero, tank if isinstance(tank, (int, float)) else -1,
                p.parcel_id)

    built.sort(key=urgency)
    parcels = []
    for rank, (p, _) in enumerate(built, 1):
        p.card.urgency_rank = rank
        parcels.append(p)
    faulted = [p.parcel_id for p, f in built if f and p.card.verdict == "CHECK_SENSOR"]
    if hero and hero in by_parcel:
        hero_id, narrative = hero, ("fault" if hero in faulted else "trust_certificate")
    elif faulted:
        hero_id, narrative = faulted[0], "fault"
    else:
        hero_id = max(parcels, key=lambda p: p.scorecards[0].score if p.scorecards else 0).parcel_id
        narrative = "trust_certificate"

    t0 = min(r["ts_utc"] for r in rows)
    cads = [r["expected_cadence_s"] for r in rows if r["expected_cadence_s"]]
    variables = {r["variable"] for r in rows}
    digest = hashlib.sha256(json.dumps(
        [[str(r["ts_utc"]), r["sensor_id"], r["variable"], r["value"], r["qc_flags"]] for r in rows]).encode()).hexdigest()
    origins = {r["origin"] for r in rows}
    if provenance is None:
        provenance = [Provenance(
            source_dataset_id=ds, title=f"{ds} (obs_long)", ds2_component=None, endpoint_path=None,
            fetched_at_utc=None, window_start_utc=t0, window_end_utc=clock,
            origin="synthetic" if "synthetic" in origins else "real", badge="DS2-PATTERN")
            for ds in sorted({r["source_dataset_id"] for r in rows})]
    return BundleState(
        manifest=Manifest(
            bundle_version=f"{data_source}-{clock:%Y%m%dT%H%MZ}-{digest[:8]}", contract_version=CONTRACT_VERSION,
            data_source=data_source, hero_parcel_id=hero_id, hero_narrative=narrative, demo_clock_utc=clock,
            fetched_at_utc=max((p.fetched_at_utc for p in provenance if p.fetched_at_utc), default=None),
            data_span_days=round((clock - t0).total_seconds() / 86400, 1),
            cadence_s=int(statistics.median(cads)) if cads else None,
        ),
        capability_report=CapabilityReport(items=[
            Capability(capability="soil_tension", available="soil_tension" in variables,
                       reason_en=None if "soil_tension" in variables else
                       "No soil tension in feed" if "soil_moisture" in variables else "No soil probe in feed"),
            # Report VWC when present while preserving existing tension-only snapshots.
            *([Capability(capability="soil_moisture", available=True)] if "soil_moisture" in variables else []),
            Capability(capability="stuck_vs_outage_test", available=qc.uplink_test_available,
                       reason_en=None if qc.uplink_test_available else "Feed has no uplink IDs"),
            Capability(capability="air_temp_rh", available={"air_temp", "rh"} <= variables,
                       reason_en=None if {"air_temp", "rh"} <= variables else "Not in feed"),
            Capability(capability="rain", available="rain" in variables,
                       reason_en=None if "rain" in variables else "Not in feed (never filled with 0)"),
            Capability(capability="irrigation_log", available="irrigation" in variables,
                       reason_en=None if "irrigation" in variables else "Not in pilot feed"),
            Capability(capability="et0_comparison", available=False, reason_en="Not assessed in MVP"),
        ]),
        provenance=provenance,
        citations=CITATIONS,
        proof_stats=proof or ProofStats(regression="not assessed", clean_false_events="not assessed"),
        parcels=parcels,
    )
