"""Contract freeze guard: run via `make contract-check`."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from contracts import models
from services.preprocess import tools

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "contracts" / "fixtures"

API_SHAPES = {
    "health": models.HealthResponse,
    "status": models.StatusResponse,
    "parcels": models.ParcelsResponse,
    "parcel_detail_P1": models.Parcel,
    "error_404": models.ErrorResponse,
    "ask_answered_simulation_el": models.AskResponse,
    "ask_answered_diagnostics_en_llm": models.AskResponse,
    "ask_clarification": models.AskResponse,
    "ask_out_of_range": models.AskResponse,
    "ask_refusal": models.AskResponse,
    "verify_live_comparable": models.VerifyLiveResponse,
    "verify_live_unavailable": models.VerifyLiveResponse,
}


@pytest.fixture(autouse=True)
def _fixture_mode(monkeypatch):
    monkeypatch.setenv("DATA_SOURCE", "fixtures")
    tools.load_bundle.cache_clear()
    yield
    tools.load_bundle.cache_clear()


def test_bundle_fixture_validates():
    b = models.BundleState.model_validate_json((FIX / "bundle_state.json").read_text())
    assert b.manifest.contract_version == models.CONTRACT_VERSION
    ranks = [p.card.urgency_rank for p in b.parcels]
    assert ranks == sorted(ranks)
    for p in b.parcels:
        assert [k.key for k in p.card.kpis] == ["water_tank", "sensor_trust", "water_savings"]
        assert len(p.card.headline_en.split()) <= 8
        fact_ids = {f.fact_id for f in p.facts}
        assert set(p.card.fact_ids) <= fact_ids, p.parcel_id
        for k in p.card.kpis:
            assert set(k.fact_ids) <= fact_ids, (p.parcel_id, k.key)
    assert b.manifest.hero_parcel_id in {p.parcel_id for p in b.parcels}


@pytest.mark.parametrize("name,model", API_SHAPES.items())
def test_api_fixture_validates(name, model):
    model.model_validate_json((FIX / "api" / f"{name}.json").read_text())


def test_typescript_is_current():
    r = subprocess.run([sys.executable, "scripts/gen_contracts_ts.py", "--check"], cwd=ROOT,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_fixtures_are_current(tmp_path):
    before = {p: p.read_text() for p in FIX.rglob("*.json")}
    subprocess.run([sys.executable, "scripts/make_fixture.py"], cwd=ROOT, check=True, capture_output=True)
    after = {p: p.read_text() for p in FIX.rglob("*.json")}
    assert before == after, "fixtures stale: run `make contracts` and commit"


# ---------------------------------------------------------------- tool behaviour


@pytest.mark.parametrize("q,pid", [
    ("P1", "P1"), ("peach", "P1"), ("Ροδακινιά", "P1"), ("ροδακινια", "P1"),
    ("ΒΑΜΒΑΚΙ", "P2"), ("east cotton field", "P2"), ("καλαμπόκι", "P3"), ("corn", "P3"),
])
def test_resolve_parcel(q, pid):
    r = tools.get_parcel_diagnostics(q)
    assert isinstance(r, models.Parcel) and r.parcel_id == pid


def test_unknown_and_ambiguous_parcel():
    assert tools.get_parcel_diagnostics("banana").code == "unknown_parcel"
    r = tools.get_parcel_diagnostics("field")
    assert r.code == "ambiguous_parcel" and set(r.candidates) == {"P2", "P3"}


@pytest.mark.parametrize("dose,expected", [("25,5", 25.5), ("25.5 mm", 25.5), (25, 25.0), (0, 0.0), ("100", 100.0)])
def test_simulation_accepts_any_dose(dose, expected):
    r = tools.simulate_irrigation_plan("cotton", dose)
    assert isinstance(r, models.SimulationResult)
    assert r.planned_mm == expected
    assert r.delta_m3 == round((r.baseline_mm - expected) * 10 * r.area_ha, 1)
    assert len(r.fact_ids) == len(set(r.fact_ids)) == len(r.facts)


@pytest.mark.parametrize("dose", ["250", "-1", "abc", float("nan"), float("inf")])
def test_simulation_rejects_bad_dose(dose):
    assert tools.simulate_irrigation_plan("cotton", dose).code == "out_of_range"


def test_simulation_is_deterministic():
    a = tools.simulate_irrigation_plan("P2", "25,5").model_dump()
    b = tools.simulate_irrigation_plan("P2", 25.5).model_dump()
    assert a == b


def test_farm_status_sorted_by_urgency():
    s = tools.get_farm_status()
    assert [p.urgency_rank for p in s.parcels] == [1, 2, 3]
    assert s.parcels[0].verdict == "CHECK_SENSOR" and s.parcels[0].reserve_pct is None
