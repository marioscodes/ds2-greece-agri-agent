"""VWC fallback from received uplinks through the frozen bundle contract."""

from datetime import datetime, timedelta, timezone

import pytest

from contracts.models import BundleState
from services.preprocess import bundle, qc


@pytest.fixture
def vwc_rows():
    start = datetime(2026, 7, 1, tzinfo=timezone.utc)
    rows = []
    for i in range(3 * 24 * 4):
        values = {"dry": 32 - i * 0.05, "wet": 30 - i * 0.01, "stuck": 30 - min(i, 207) * 0.04}
        for parcel, value in values.items():
            rows.append(dict(ts_utc=start + timedelta(minutes=15 * i), parcel_id=parcel,
                             sensor_id="VWC-1", variable="soil_moisture", value=value, unit="pct",
                             source_dataset_id="vwc-test", uplink_id=str(i), expected_cadence_s=900,
                             is_imputed=False, origin="synthetic", qc_flags=[]))
    return rows


def test_vwc_bundle(vwc_rows):
    result = qc.run_qc(vwc_rows)
    event, = result.events
    assert (event.parcel_id, event.flag, event.hours, event.uplink_rate) == ("stuck", "STUCK", 20, 1)

    state = bundle.build_bundle(result)
    BundleState.model_validate_json(state.model_dump_json())
    capabilities = {item.capability: item.available for item in state.capability_report.items}
    assert capabilities["soil_moisture"] and not capabilities["soil_tension"]
    assert [(p.parcel_id, p.card.verdict) for p in state.parcels] == [
        ("stuck", "CHECK_SENSOR"), ("dry", "WATER"), ("wet", "NO_WATER"),
    ]
    expected_raw = {"stuck": "NO_WATER", "dry": "WATER", "wet": "NO_WATER"}
    expected_reserve = {"stuck": None, "dry": 0.0, "wet": 59.4}
    for parcel in state.parcels:
        pid = parcel.parcel_id
        assert parcel.verdict_pair.raw == expected_raw[pid]
        assert parcel.verdict_pair.cleaned == parcel.card.verdict
        assert [k.key for k in parcel.card.kpis] == ["water_tank", "sensor_trust", "water_savings"]
        assert parcel.card.kpis[0].value == expected_reserve[pid]
        facts = {f.fact_id: f for f in parcel.facts}
        assert len(facts) == len(parcel.facts)
        assert parcel.card.fact_ids and set(parcel.card.fact_ids) <= facts.keys()
        for kpi in parcel.card.kpis:
            assert set(kpi.fact_ids) <= facts.keys()
        for key, value in (("vwc_fc", 32.0), ("vwc_refill", 20.0)):
            threshold = facts[f"{pid}.assume.{key}"]
            assert (threshold.kind, threshold.origin, threshold.value, threshold.unit) == (
                "assumption", "assumed", value, "pct",
            )
        latest = facts[f"{pid}.VWC-1.latest"]
        assert latest.unit == "pct"
        assert latest.label_en == "Soil moisture (probe #1), last reading"
        assert latest.label_el == "Υγρασία εδάφους (αισθητήρας #1), τελευταία μέτρηση"
        assert (parcel.series.variable, parcel.series.unit) == ("soil_moisture", "pct")

    stuck = state.parcels[0]
    assert stuck.scorecards[0].top_issue == "STUCK"
    assert stuck.card.kpis[0].status == "unavailable"
    assert stuck.series.cleaned[-1].value is None


def test_tension_keeps_priority_over_configured_vwc_probe(vwc_rows):
    dry = [r for r in vwc_rows if r["parcel_id"] == "dry"]
    tension = [dict(r, sensor_id="WM-1", variable="soil_tension", unit="kPa", value=i * 0.1)
               for i, r in enumerate(dry)]
    cfg = bundle.load_config()
    cfg["parcels"]["dry"] = {"primary_probe": "VWC-1"}
    parcel, = bundle.build_bundle(qc.run_qc(dry + tension), cfg=cfg).parcels
    assert parcel.series.sensor_id == "WM-1"
    assert parcel.series.variable == "soil_tension"
    assert parcel.card.verdict == "NO_WATER"


def test_vwc_range(vwc_rows):
    rows = [r for r in vwc_rows if r["parcel_id"] == "dry"][:4]
    for row, value in zip(rows, [-0.1, 0.0, 60.0, 60.1]):
        row["value"] = value
    qc.run_qc(rows)
    assert [r["qc_flags"] for r in rows] == [["OUT_OF_RANGE"], [], [], ["OUT_OF_RANGE"]]
