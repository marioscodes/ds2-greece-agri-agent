"""Deterministic QC on obs_long rows (runs BEFORE any gap fill).

Rules (MVP subset of docs/SCIENCE_AND_PRESENTATION.md):
  OUT_OF_RANGE  physical bounds; Watermark: 200 kPa = dry reporting ceiling (valid), >200 invalid, <0 fault
  GAP_SHORT     missing data <= 6 h (only <= 2 h is ever imputed, and only in the cleaned view)
  OUTAGE        missing data > 6 h, or a flat run whose received-uplink rate is < 50 % of expected
  STUCK         zero variance >= 18 h soil / 6 h air WITH >= 50 % received uplinks (rain==0, RH==100 exempt)
  SPIKE         time-indexed Hampel, |x-med| > 3*max(1.4826*MAD, floor) over +-3 h, >= 5 points support;
                a level shift whose next-6 h median keeps > 50 % of the jump is a wetting step, not a spike
  PENDING_CONFIRMATION  Hampel outlier in the newest 6 h (no future samples to judge persistence yet)
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field
from datetime import datetime, timedelta

H = timedelta(hours=1)


@dataclass(frozen=True)
class VarRule:
    lo: float
    hi: float
    stuck_h: float | None
    mad_floor: float
    exempt_value: float | None = None
    valid_hi: float | None = None  # values in (valid_hi, hi] are invalid, not faults


RULES = {
    "soil_tension": VarRule(lo=0, hi=239, valid_hi=200, stuck_h=18, mad_floor=2.0),
    "soil_moisture": VarRule(lo=0, hi=60, stuck_h=18, mad_floor=1.0),
    "air_temp": VarRule(lo=-40, hi=55, stuck_h=6, mad_floor=0.8),
    "rh": VarRule(lo=0, hi=100, stuck_h=6, mad_floor=3.0, exempt_value=100),
    "rain": VarRule(lo=0, hi=200, stuck_h=None, mad_floor=1e9, exempt_value=0),
    # bounds only (the AgroNIT -1000 sentinel averaged into hourly means gives e.g. -270.7 or 2707 degC)
    "soil_temp": VarRule(lo=-20, hi=60, stuck_h=None, mad_floor=1e9),
    "leaf_wet": VarRule(lo=0, hi=100, stuck_h=None, mad_floor=1e9),
}
DEFAULT_RULE = VarRule(lo=float("-inf"), hi=float("inf"), stuck_h=None, mad_floor=1e9)
HAMPEL_HALF, HAMPEL_K, MIN_SUPPORT, TAIL = 3 * H, 3.0, 5, 6 * H
GAP_SHORT_MAX, OUTAGE_MIN = 6 * H, 6 * H
STUCK_MIN_RATE = 0.5
AIR_GAP_KPA, AIR_GAP_HOLD = 199.0, 24 * H  # pinned at the dry ceiling through an observed irrigation


@dataclass
class Event:
    parcel_id: str
    sensor_id: str
    variable: str
    flag: str
    start: datetime
    end: datetime
    uplink_rate: float | None = None

    @property
    def hours(self) -> float:
        return round((self.end - self.start).total_seconds() / 3600, 1)


@dataclass
class QCResult:
    rows: list[dict]
    events: list[Event] = field(default_factory=list)
    uplink_test_available: bool = True


def _add(r: dict, flag: str) -> None:
    if flag not in r["qc_flags"]:
        r["qc_flags"].append(flag)


def _cadence(series: list[dict]) -> float | None:
    c = next((r["expected_cadence_s"] for r in series if r.get("expected_cadence_s")), None)
    if c:
        return float(c)
    if len(series) < 3:
        return None
    return statistics.median((b["ts_utc"] - a["ts_utc"]).total_seconds() for a, b in zip(series, series[1:]))


def _qc_series(series: list[dict], events: list[Event]) -> bool:
    """Flag one (parcel, sensor, variable) series in place. Returns whether the uplink test ran."""
    first = series[0]
    key = (first["parcel_id"], first["sensor_id"], first["variable"])
    rule = RULES.get(first["variable"], DEFAULT_RULE)
    cad = _cadence(series)
    has_uplinks = any(r["uplink_id"] for r in series)
    received = (lambda r: bool(r["uplink_id"])) if has_uplinks else (lambda r: True)

    # 1. physical bounds
    for r in series:
        v = r["value"]
        if v is not None and (not math.isfinite(v) or v < rule.lo or v > rule.hi
                              or (rule.valid_hi is not None and v > rule.valid_hi)):
            _add(r, "OUT_OF_RANGE")

    # 2. missing data: gaps between received rows (forward-filled rows without an uplink count as missing)
    rec = [r for r in series if received(r) and r["value"] is not None]
    if cad:
        for a, b in zip(rec, rec[1:]):
            gap = b["ts_utc"] - a["ts_utc"]
            if gap.total_seconds() <= 1.5 * cad:
                continue
            flag = "OUTAGE" if gap > OUTAGE_MIN else "GAP_SHORT"
            filled = [r for r in series if a["ts_utc"] < r["ts_utc"] < b["ts_utc"]]
            for r in filled:
                _add(r, flag)
            events.append(Event(*key, flag, a["ts_utc"], b["ts_utc"], 0.0))

    # 3. flat runs: STUCK only when the radio was alive (>= 50 % received uplinks), else OUTAGE
    if rule.stuck_h and cad:
        i = 0
        while i < len(series):
            j = i
            v = series[i]["value"]
            in_range = v is not None and "OUT_OF_RANGE" not in series[i]["qc_flags"]
            while j + 1 < len(series) and in_range and series[j + 1]["value"] == v:
                j += 1
            run = series[i : j + 1]
            dur = run[-1]["ts_utc"] - run[0]["ts_utc"]
            if in_range and v != rule.exempt_value and dur >= rule.stuck_h * H:
                expected = dur.total_seconds() / cad + 1
                rate = len({r["uplink_id"] for r in run if received(r)}) / expected if has_uplinks else None
                flag = "STUCK" if (rate is None or rate >= STUCK_MIN_RATE) else "OUTAGE"
                for r in run:
                    _add(r, flag)
                if flag == "STUCK" or not any(e.flag == "OUTAGE" and e.sensor_id == key[1]
                                              and e.start <= run[0]["ts_utc"] <= e.end for e in events):
                    events.append(Event(*key, flag, run[0]["ts_utc"], run[-1]["ts_utc"], round(rate, 2) if rate is not None else None))
            i = j + 1

    # 4. time-indexed Hampel on still-clean received points
    clean = [r for r in rec if not r["qc_flags"]]
    if len(clean) >= MIN_SUPPORT:
        newest = series[-1]["ts_utc"]
        ts = [r["ts_utc"] for r in clean]
        vals = [r["value"] for r in clean]
        lo = hi = 0
        for i, r in enumerate(clean):
            while ts[lo] < ts[i] - HAMPEL_HALF:
                lo += 1
            while hi < len(clean) and ts[hi] <= ts[i] + HAMPEL_HALF:
                hi += 1
            win = vals[lo:hi]
            if len(win) < MIN_SUPPORT:
                continue
            med = statistics.median(win)
            mad = statistics.median(abs(x - med) for x in win)
            dev = vals[i] - med
            if abs(dev) <= HAMPEL_K * max(1.4826 * mad, rule.mad_floor):
                continue
            if ts[i] > newest - TAIL:
                _add(r, "PENDING_CONFIRMATION")
                continue
            # a spike disagrees with BOTH its past and its future; agreeing with either = level shift
            # (wetting / drying step), which is not a sensor fault
            before = [vals[k] for k in range(lo, i) if ts[k] >= ts[i] - TAIL]
            after = [vals[k] for k in range(i + 1, len(clean)) if ts[k] <= ts[i] + TAIL]
            if any(side and abs(statistics.median(side) - vals[i]) < 0.5 * abs(dev) for side in (before, after)):
                continue
            _add(r, "SPIKE")
            events.append(Event(*key, "SPIKE", ts[i], ts[i]))
    return has_uplinks


def run_qc(rows: list[dict]) -> QCResult:
    """rows: deduplicated obs_long dicts. Mutates qc_flags in place and returns events."""
    groups: dict[tuple, list[dict]] = {}
    for r in rows:
        r["qc_flags"] = list(r.get("qc_flags") or [])
        groups.setdefault((r["parcel_id"], r["sensor_id"], r["variable"]), []).append(r)
    events: list[Event] = []
    uplink_ok = True
    for (_, _, var), series in groups.items():
        series.sort(key=lambda r: r["ts_utc"])
        if var != "irrigation":  # event log, not a sensor series
            uplink_ok &= _qc_series(series, events)
    _air_gap(groups, events)
    return QCResult(rows=rows, events=events, uplink_test_available=uplink_ok)


def _air_gap(groups: dict[tuple, list[dict]], events: list[Event]) -> None:
    """AIR_GAP: an irrigation event was logged on the parcel, yet the tension probe stays >= 199 kPa for
    >= 24 h afterwards (it never 'saw' the water). Needs an observed wetting event, else not assessed."""
    irrig = {}
    for (pid, _, var), s in groups.items():
        if var == "irrigation":
            irrig.setdefault(pid, []).extend(r for r in s if (r["value"] or 0) > 0)
    for (pid, sid, var), s in groups.items():
        if var != "soil_tension" or pid not in irrig:
            continue
        has_uplinks = any(r["uplink_id"] for r in s)
        outages = [e for e in events if e.flag == "OUTAGE" and (e.parcel_id, e.sensor_id, e.variable) == (pid, sid, var)]
        for ev in sorted(irrig[pid], key=lambda r: r["ts_utc"]):
            start = ev["ts_utc"]
            hold_end = start + AIR_GAP_HOLD
            pinned = []
            for r in s:
                if r["ts_utc"] < start or r["value"] is None or r["is_imputed"]:
                    continue
                if has_uplinks and not r["uplink_id"]:
                    continue
                if "OUT_OF_RANGE" in r["qc_flags"] or r["value"] < AIR_GAP_KPA:
                    break
                pinned.append(r)
            if len(pinned) < 6 or pinned[5]["ts_utc"] > hold_end or pinned[-1]["ts_utc"] < hold_end:
                continue
            covered_until = next(r["ts_utc"] for r in pinned if r["ts_utc"] >= hold_end)
            if any(e.start < covered_until and e.end > start for e in outages):
                continue
            for r in pinned:
                _add(r, "AIR_GAP")
            e = Event(pid, sid, var, "AIR_GAP", ev["ts_utc"], pinned[-1]["ts_utc"])
            e.irrigation_mm = ev["value"]  # type: ignore[attr-defined]
            events.append(e)
            break


def qc_observations(rows: list[dict]) -> list[dict]:
    """Public helper (used by verify_live): same rows back with qc_flags filled."""
    from services.preprocess.store import dedupe

    return run_qc(dedupe([dict(r) for r in rows])).rows
