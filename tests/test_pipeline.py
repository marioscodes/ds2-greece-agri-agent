"""Person A pipeline: synthetic feed -> QC -> BundleState, and the 3 tools on the snapshot."""

from datetime import datetime, timedelta, timezone

import pytest

from contracts.models import BundleState, FarmStatus, Parcel, SimulationResult
from services.preprocess import bundle as B
from services.preprocess import build_bundle, qc, store, synth, tools

UTC = timezone.utc


@pytest.fixture(scope="module")
def qcres():
    return qc.run_qc(store.dedupe(synth.generate(42)))


@pytest.fixture(scope="module")
def state(qcres):
    return B.build_bundle(qcres)


def test_seeded_faults_exact(qcres):
    found = {(e.parcel_id, e.sensor_id, e.flag) for e in qcres.events if e.flag != "GAP_SHORT"}
    assert found == build_bundle.SEEDED


def test_flat_run_without_uplinks_is_outage_not_stuck(qcres):
    p3 = [r for r in qcres.rows if r["parcel_id"] == "P3" and r["uplink_id"] is None]
    assert p3 and all("OUTAGE" in r["qc_flags"] and "STUCK" not in r["qc_flags"] for r in p3)


def test_watermark_ceiling_and_duplicates(qcres):
    bad = [r for r in qcres.rows if r["value"] is not None and r["value"] > 200]
    assert bad and all("OUT_OF_RANGE" in r["qc_flags"] for r in bad)
    assert sum("DUPLICATE_CONFLICT" in r["qc_flags"] for r in qcres.rows) == 1


def test_hampel_ignores_wetting_steps():
    t0 = datetime(2026, 7, 1, tzinfo=UTC)
    rows = []
    for i in range(200):
        v = 55.0 + 0.1 * i if i < 100 else 12.0 + 0.1 * (i - 100)  # irrigation drop at i=100
        rows.append(dict(ts_utc=t0 + timedelta(minutes=15 * i), parcel_id="X", sensor_id="WM-1",
                         variable="soil_tension", value=round(v, 1), unit="kPa", source_dataset_id="t",
                         uplink_id=str(i), expected_cadence_s=900, is_imputed=False, origin="synthetic", qc_flags=[]))
    out = qc.qc_observations(rows)
    assert not any("SPIKE" in r["qc_flags"] for r in out)


def test_bundle_contract_invariants(state):
    BundleState.model_validate_json(state.model_dump_json())
    assert [p.card.urgency_rank for p in state.parcels] == [1, 2, 3]
    assert {p.card.verdict for p in state.parcels} == {"CHECK_SENSOR", "WATER", "NO_WATER"}
    for p in state.parcels:
        fids = {f.fact_id for f in p.facts}
        assert len(fids) == len(p.facts), p.parcel_id
        assert set(p.card.fact_ids) <= fids and p.card.fact_ids, p.parcel_id
        assert [k.key for k in p.card.kpis] == ["water_tank", "sensor_trust", "water_savings"]
        for k in p.card.kpis:
            assert set(k.fact_ids) <= fids, (p.parcel_id, k.key)
        assert len(p.card.headline_en.split()) <= 8
    m = state.manifest
    assert m.demo_clock_utc == synth.DEMO_END and m.hero_parcel_id == "P1" and m.hero_narrative == "fault"


def test_hero_raw_vs_cleaned_differs(state):
    hero = state.parcels[0]
    assert hero.verdict_pair.raw != hero.verdict_pair.cleaned == "CHECK_SENSOR"
    assert hero.card.kpis[0].status == "unavailable"  # never fabricate reserve from a grade-D probe
    assert hero.series and hero.series.callout_en


def test_next_predawn_is_05_athens():
    assert B.next_predawn(datetime(2026, 7, 15, 9, tzinfo=UTC)) == datetime(2026, 7, 16, 2, tzinfo=UTC)
    assert B.next_predawn(datetime(2026, 1, 15, 1, tzinfo=UTC)) == datetime(2026, 1, 15, 3, tzinfo=UTC)


def test_tools_on_snapshot(tmp_path, monkeypatch):
    build_bundle.main(["--out", str(tmp_path)])
    monkeypatch.setenv("DATA_SOURCE", "snapshot")
    monkeypatch.setenv("SNAPSHOT_DIR", str(tmp_path))
    tools.load_bundle.cache_clear()
    try:
        fs = tools.get_farm_status()
        assert isinstance(fs, FarmStatus) and fs.parcels[0].parcel_id == "P1"
        assert fs.parcels[0].trust_grade == "D" and fs.parcels[0].latest_value_kpa is not None
        assert isinstance(tools.get_parcel_diagnostics("ροδακινια"), Parcel)
        sim = tools.simulate_irrigation_plan("cotton", "25,5")
        assert isinstance(sim, SimulationResult) and sim.planned_mm == 25.5
        assert (tmp_path / "obs_long.parquet").exists()
    finally:
        tools.load_bundle.cache_clear()
