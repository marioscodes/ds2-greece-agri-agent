"""Regression cases for the preprocessing review."""

import json
from datetime import datetime, timedelta, timezone

import pytest

from services.preprocess import build_bundle, bundle, qc, store, synth, tools

START = datetime(2026, 7, 1, tzinfo=timezone.utc)


def reading(hour, value=72.0, **changes):
    return dict({
        "ts_utc": START + timedelta(hours=hour), "parcel_id": "P2", "sensor_id": "WM-1",
        "variable": "soil_tension", "value": value, "unit": "kPa", "source_dataset_id": "test",
        "uplink_id": str(hour), "expected_cadence_s": 3600, "is_imputed": False,
        "origin": "synthetic", "qc_flags": [],
    }, **changes)


@pytest.mark.parametrize("changes", [
    {"uplink_id": None}, {"uplink_id": ""}, {"is_imputed": True}, {"qc_flags": ["SPIKE"]},
    {"ts_utc": START + timedelta(hours=49)},
])
def test_last_valid_excludes_untrusted_readings(changes):
    good = reading(47)
    candidate = reading(48, 10.0, **changes)
    assert bundle.score_sensor([good, candidate], [], START + timedelta(hours=48)).last_valid is good


def test_last_valid_when_uplink_tracking_is_unavailable():
    row = reading(0, uplink_id=None)
    assert bundle.score_sensor([row], [], START).last_valid is row


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_readings_are_out_of_range(value):
    rows = [reading(i, value, variable="unknown") for i in range(25)]
    assert not qc.run_qc(rows).events
    assert all(r["qc_flags"] == ["OUT_OF_RANGE"] for r in rows)


def irrigation(hour, mm):
    return reading(hour, mm, sensor_id="irrigation-log", variable="irrigation", unit="mm")


@pytest.mark.parametrize(("hours", "detected"), [
    (list(range(0, 7)), False),
    (list(range(0, 25)), True),
    ([*range(0, 9), *range(17, 26)], False),
    (list(range(48, 73)), False),
])
def test_air_gap_requires_24_hours_of_pinned_readings_without_outage(hours, detected):
    rows = [reading(h, 200) for h in hours]
    result = qc.run_qc([*rows, irrigation(0, 30)])
    assert any(e.flag == "AIR_GAP" for e in result.events) == detected


def test_imputed_end_of_hold_does_not_confirm_air_gap():
    rows = [reading(h, 200, is_imputed=h == 24) for h in range(25)]
    assert not any(e.flag == "AIR_GAP" for e in qc.run_qc([*rows, irrigation(0, 30)]).events)


@pytest.mark.parametrize(("distinct", "flag"), [(1, "OUTAGE"), (50, "OUTAGE"), (51, "STUCK")])
def test_flat_run_uses_distinct_uplinks_and_unrounded_threshold(distinct, flag):
    rows = [reading(i, uplink_id=str(i % distinct) if i < 100 else "") for i in range(101)]
    result = qc.run_qc(rows)
    event, = result.events
    assert event.flag == flag
    assert event.uplink_rate == round(distinct / 101, 2)


@pytest.mark.parametrize(("hours", "flag"), [(3, "GAP_SHORT"), (8, "OUTAGE")])
@pytest.mark.parametrize("filled", [False, True])
def test_gap_records_event_and_only_flags_intervening_rows(hours, flag, filled):
    first, last = reading(0), reading(hours, 73)
    intervening = [reading(i, uplink_id=None) for i in range(1, hours)] if filled else []
    result = qc.run_qc([first, *intervening, last])
    event, = result.events
    assert (event.flag, event.start, event.end) == (flag, first["ts_utc"], last["ts_utc"])
    assert last["qc_flags"] == []
    assert all(r["qc_flags"] == [flag] for r in intervening)


@pytest.mark.parametrize("overlap", [True, False])
def test_outage_reason_requires_overlap_with_current_stuck_run(overlap):
    rows = [reading(0), reading(8, 72 if overlap else 71)]
    rows.extend(reading(h) for h in range(9, 35))
    result = qc.run_qc(rows)
    assert rows[-1]["qc_flags"] == ["STUCK"]
    card = bundle.build_bundle(result).parcels[0].card
    assert ("sent no data" if overlap else "has been frozen") in card.spoken_brief_en


def test_demo_clock_fails_without_accepted_observations():
    rows = [reading(0, 300), reading(1, is_imputed=True)]
    with pytest.raises(ValueError, match="^no accepted observations$"):
        bundle.build_bundle(qc.run_qc(rows))


@pytest.mark.parametrize(("metadata", "live"), [
    ({}, False),
    ({"status": "ok"}, False),
    ({"fetched_at_utc": START.isoformat()}, False),
    ({"status": 500, "fetched_at_utc": START.isoformat()}, False),
    ({"status": "ok", "fetched_at_utc": START.isoformat()}, True),
    ({"status": 200, "fetched_at_utc": START.isoformat()}, True),
])
def test_live_badge_requires_success_and_fetch_timestamp(tmp_path, metadata, live):
    path = tmp_path / "provenance.json"
    path.write_text(json.dumps({"endpoint_path": "/example", **metadata}))
    source, = build_bundle.load_provenance(path, [reading(0)])
    assert source.badge == ("DS2-LIVE" if live else "DS2-PATTERN")


def test_water_card_cites_planned_dose_and_time():
    parcel, = bundle.build_bundle(qc.run_qc([reading(h, 72 + h % 2) for h in range(49)])).parcels
    assert parcel.card.verdict == "WATER"
    facts = {f.fact_id: f for f in parcel.facts if f.fact_id in parcel.card.fact_ids}
    dose, when = facts["P2.plan.mm"], facts["P2.plan.when"]
    assert (dose.kind, dose.origin, dose.unit, dose.value) == ("assumption", "assumed", "mm", parcel.card.params.mm)
    assert "config default" in dose.label_en
    assert (when.value, when.ts_utc) == ("05:00 Europe/Athens", parcel.card.params.when_utc)


def test_air_gap_facts_use_only_the_primary_probe_event():
    secondary = [reading(h, 200 if h < 28 else 30, sensor_id="WM-2") for h in range(49)]
    primary = [reading(h, 30 if h < 30 else 200) for h in range(60)]
    result = qc.run_qc([*secondary, *primary, irrigation(0, 40), irrigation(30, 66)])
    assert {e.sensor_id for e in result.events if e.flag == "AIR_GAP"} == {"WM-1", "WM-2"}
    parcel, = bundle.build_bundle(result).parcels
    air_facts = [f for f in parcel.facts if f.fact_id.endswith(("irrigation_mm", "air_gap_hours"))]
    assert {f.fact_id: f.value for f in air_facts} == {"P2.WM-1.air_gap_hours": 29, "P2.irrigation_mm": 66}
    assert len(air_facts) == 2
    assert "66 mm" in parcel.card.spoken_brief_en


@pytest.mark.parametrize(("value", "expected"), [
    ("-.5", None), ("5-10", None), ("abc", None), ("5 mm extra", None),
    ("25", 25), ("25.5", 25.5), ("25,5", 25.5), ("25,5 mm", 25.5),
    ("30 mm", 30), (" +30 χιλ. ", 30), ("-25,5 χιλιοστά", -25.5), (25, 25), (25.5, 25.5),
])
def test_parse_mm_requires_a_complete_dose(value, expected):
    assert tools.parse_mm(value) == expected


def test_synth_duplicate_uses_nearest_received_row_when_target_is_lost():
    rows = synth.generate(69)
    dup = rows[-1]
    received = [r for r in rows[:-1] if r["parcel_id"] == "P2" and r["variable"] == "soil_tension" and r["uplink_id"]]
    target = synth.DEMO_END - timedelta(hours=50)
    assert dup["ts_utc"] != target
    assert abs(dup["ts_utc"] - target) == min(abs(r["ts_utc"] - target) for r in received)
    assert sum("DUPLICATE_CONFLICT" in r["qc_flags"] for r in store.dedupe(rows)) == 1


def test_simulation_cites_baseline_area_horizon(monkeypatch):
    """Issue #6: every quantity printed in a savings answer has a fact."""
    from services.preprocess import tools
    monkeypatch.setenv("DATA_SOURCE", "fixtures")
    pid = tools.get_farm_status().parcels[0].parcel_id
    r = tools.simulate_irrigation_plan(pid, "25,5 mm")
    facts = {f.fact_id.rsplit(".", 1)[-1]: f for f in r.facts}
    assert (facts["baseline_mm"].value, facts["baseline_mm"].unit) == (r.baseline_mm, "mm")
    assert (facts["area_ha"].value, facts["area_ha"].unit) == (r.area_ha, "ha")
    assert (facts["horizon_days"].value, facts["horizon_days"].unit) == (r.horizon_days, "days")
    assert all(facts[k].kind == "assumption" and facts[k].origin == "assumed" for k in ("baseline_mm", "area_ha", "horizon_days"))
    assert set(r.fact_ids) == {f.fact_id for f in r.facts}


def test_soil_temp_sentinel_mean_rejected():
    """-1000 sentinel averaged into an hourly mean (e.g. -270.7 degC) must not be a valid soil temperature."""
    from datetime import UTC, datetime, timedelta
    from services.preprocess import qc
    t0 = datetime(2025, 7, 1, tzinfo=UTC)
    rows = [dict(parcel_id="P", sensor_id="g/n", variable="soil_temp", unit="degC", value=v, ts_utc=t0 + timedelta(hours=i),
                 uplink_id=None, origin="real", expected_cadence_s=3600, source_dataset_id="x", is_imputed=False)
            for i, v in enumerate([24.0, -270.7, 2707.0, 25.0])]
    flagged = [r["value"] for r in qc.run_qc(rows).rows if "OUT_OF_RANGE" in r["qc_flags"]]
    assert flagged == [-270.7, 2707.0]
