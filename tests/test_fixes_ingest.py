"""Offline regression tests for ingest, verify_live, secret scan, eval_ask, and packaging fixes."""

from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import duckdb
import pytest
import yaml

from contracts.models import AskResponse, BundleState, VerifyLiveResponse
from scripts import eval_ask
from services.ds2_ingest import agronit, client, fetch, verify_live
from services.ds2_ingest.mapper import map_raw, write_raw_obs

ROOT = Path(__file__).resolve().parents[1]
CHECK_SECRETS = ROOT / "scripts" / "check_secrets.sh"


# --------------------------------------------------------------------------- 1. check_secrets.sh


def _run_secret_scan(target: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(CHECK_SECRETS), str(target)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_check_secrets_passes_on_clean_tree_and_placeholders(tmp_path):
    password = "DS2_PASSWORD"
    api_key = "DS2_API_KEY"
    llm_key = "LLM_API_KEY"
    (tmp_path / ".env.example").write_text(
        f"{password}=demo\n{api_key}=\n{llm_key}=\n",
        encoding="utf-8",
    )
    (tmp_path / "config.txt").write_text(
        f"{api_key}=\n{llm_key}=\"\"\n{password}=''\n",
        encoding="utf-8",
    )
    res = _run_secret_scan(tmp_path)
    assert res.returncode == 0, res.stdout + res.stderr


def test_check_secrets_catches_fake_jwt(tmp_path):
    fake_jwt = "eyJ" + "a" * 12 + "." + "b" * 12 + ".sig123"
    (tmp_path / "leak.txt").write_text(f"token={fake_jwt}\n", encoding="utf-8")
    res = _run_secret_scan(tmp_path)
    assert res.returncode != 0


@pytest.mark.parametrize(
    "var_name",
    ["DS2_TOKEN_" + "SOIL_WEATHER", "DS2_API_" + "KEY", "DS2_" + "PASSWORD", "LLM_API_" + "KEY"],
)
def test_check_secrets_catches_secret_assignments(tmp_path, var_name):
    (tmp_path / "leak.txt").write_text(f"{var_name}=live_secret_value_12345\n", encoding="utf-8")
    res = _run_secret_scan(tmp_path)
    assert res.returncode != 0


def test_check_secrets_rejects_dotenv_file(tmp_path):
    (tmp_path / ".env").write_text("DATA_SOURCE=snapshot\n", encoding="utf-8")
    res = _run_secret_scan(tmp_path)
    assert res.returncode != 0
    assert ".env" in res.stdout


# --------------------------------------------------------------------------- 2. verify_live


def _setup_agronit_env(tmp_path, monkeypatch, *, parcel="O11.1", snapshot_rows=None):
    monkeypatch.setattr(client, "load_env", lambda: None)
    monkeypatch.setattr(agronit, "load_env", lambda: None)
    monkeypatch.delenv("DS2_BASE_URL", raising=False)
    monkeypatch.setenv("DS2_TOKEN_SOIL_WEATHER", "dummy-token")
    fields = tmp_path / "fields.yaml"
    fields.write_text(f"parcels:\n  {parcel}:\n    field_id: first\n", encoding="utf-8")
    monkeypatch.setattr(agronit, "FIELDS_YAML", fields)
    (tmp_path / "bundle_state.json").write_text(
        json.dumps({"manifest": {"hero_parcel_id": parcel}}),
        encoding="utf-8",
    )
    snap_parquet = tmp_path / "obs_long.parquet"
    if snapshot_rows is not None:
        write_raw_obs(snapshot_rows, snap_parquet)
    monkeypatch.setattr(verify_live, "SNAPSHOT", snap_parquet)
    return snap_parquet


def test_verify_live_dispatches_to_agronit_with_default_base_url(tmp_path, monkeypatch):
    ts = datetime(2025, 7, 4, 3, tzinfo=UTC)
    snap_rows = [
        {
            "ts_utc": ts, "parcel_id": "O11.1", "sensor_id": "gw/n1", "variable": "soil_tension",
            "value": 40.0, "unit": "kPa", "source_dataset_id": "test", "uplink_id": None,
            "expected_cadence_s": 3600, "is_imputed": False, "origin": "synthetic", "qc_flags": [],
        }
    ]
    _setup_agronit_env(tmp_path, monkeypatch, snapshot_rows=snap_rows)
    called = []

    def fake_fetch(start, end, *, field_id, timeout):
        called.append((start, end, field_id, timeout))
        return {
            "meta": {
                "interval": "1h",
                "sources": [{"field_id": "first", "field_uuid": "O11.1", "agro": {"device": "gw", "node": "n1"}}],
            },
            "data": [{"field_id": "first", "timestamp": "2025-07-04T03:00:00Z", "measurements": {"WATERMARK": 40.0}}],
        }

    monkeypatch.setattr(agronit, "fetch_timeseries", fake_fetch)
    resp = VerifyLiveResponse.model_validate(verify_live.verify_live().model_dump())
    assert len(called) == 1
    assert resp.call_status == "ok"
    assert resp.overlap_count == 1
    assert resp.flags_agree is True


def test_verify_live_agronit_catches_any_exception_without_leaking_text(tmp_path, monkeypatch):
    _setup_agronit_env(tmp_path, monkeypatch, snapshot_rows=None)
    # Missing bundle_state.json -> FileNotFoundError before fetch_timeseries
    (tmp_path / "bundle_state.json").unlink()
    resp = VerifyLiveResponse.model_validate(verify_live.verify_live().model_dump())
    assert resp.call_status == "unavailable"
    assert "FileNotFoundError" in resp.message_en
    assert str(tmp_path) not in resp.message_en

    # Malformed payload -> KeyError after fetch_timeseries, must not leak exception text
    (tmp_path / "bundle_state.json").write_text(
        json.dumps({"manifest": {"hero_parcel_id": "O11.1"}}),
        encoding="utf-8",
    )

    def bad_fetch(start, end, *, field_id, timeout):
        return {"error": "SENSITIVE_UPSTREAM_BODY"}

    monkeypatch.setattr(agronit, "fetch_timeseries", bad_fetch)
    resp2 = VerifyLiveResponse.model_validate(verify_live.verify_live().model_dump())
    assert resp2.call_status == "unavailable"
    assert "KeyError" in resp2.message_en
    assert "SENSITIVE_UPSTREAM_BODY" not in resp2.message_en


def test_verify_live_values_equal_none_semantics(tmp_path, monkeypatch):
    assert verify_live._values_equal(None, None) is True
    assert verify_live._values_equal(None, 0.0) is False
    assert verify_live._values_equal(0.0, None) is False
    assert verify_live._values_equal(0.0, 0.0) is True
    assert verify_live._values_equal(12.3, 12.3) is True
    assert verify_live._values_equal(12.3, 12.4) is False

    # End-to-end: snapshot has rain=None, live has rain=0.0 -> must report 0/1 identical, not 1/1
    ts = datetime(2025, 7, 4, 3, tzinfo=UTC)
    snap_rows = [
        {
            "ts_utc": ts, "parcel_id": "O11.1", "sensor_id": "gw/m1", "variable": "rain",
            "value": None, "unit": "mm", "source_dataset_id": "test", "uplink_id": None,
            "expected_cadence_s": 3600, "is_imputed": False, "origin": "synthetic", "qc_flags": [],
        }
    ]
    _setup_agronit_env(tmp_path, monkeypatch, snapshot_rows=snap_rows)
    monkeypatch.setattr(
        agronit,
        "fetch_timeseries",
        lambda start, end, *, field_id, timeout: {
            "meta": {
                "interval": "1h",
                "sources": [{"field_id": "first", "field_uuid": "O11.1", "meteo": {"device": "gw", "node": "m1"}}],
            },
            "data": [{"field_id": "first", "timestamp": "2025-07-04T03:00:00Z", "measurements": {"RAINMM": 0.0}}],
        },
    )
    resp = verify_live.verify_live()
    assert resp.call_status == "ok"
    assert resp.overlap_count == 1
    assert "0/1 overlapping values identical" in resp.message_en


@pytest.mark.parametrize(
    ("variable", "snap_flags", "live_flags", "expected_agree"),
    [
        ("soil_tension", ["STUCK"], ["SPIKE"], False),
        ("soil_tension", ["STUCK"], ["STUCK"], True),
        ("soil_moisture", ["OUT_OF_RANGE"], ["OUT_OF_RANGE"], True),
        ("soil_moisture", ["OUT_OF_RANGE"], ["SPIKE"], False),
        ("soil_moisture", [], [], True),
    ],
)
def test_verify_live_flags_agree_exact_set_and_soil_moisture(
    tmp_path, monkeypatch, variable, snap_flags, live_flags, expected_agree
):
    import services.preprocess.qc as qc_mod

    ts = datetime(2025, 7, 4, 3, tzinfo=UTC)
    unit = "kPa" if variable == "soil_tension" else "pct"
    snap_rows = [
        {
            "ts_utc": ts, "parcel_id": "O11.1", "sensor_id": "gw/n1", "variable": variable,
            "value": 35.0, "unit": unit, "source_dataset_id": "test", "uplink_id": None,
            "expected_cadence_s": 3600, "is_imputed": False, "origin": "synthetic", "qc_flags": snap_flags,
        }
    ]
    _setup_agronit_env(tmp_path, monkeypatch, snapshot_rows=snap_rows)
    monkeypatch.setattr(agronit, "fetch_timeseries", lambda *a, **kw: {"meta": {}, "data": []})
    monkeypatch.setattr(
        agronit,
        "map_timeseries",
        lambda payload: [dict(snap_rows[0], qc_flags=[])],
    )
    monkeypatch.setattr(
        qc_mod,
        "qc_observations",
        lambda rows: [dict(r, qc_flags=list(live_flags)) for r in rows],
    )
    resp = verify_live.verify_live()
    assert resp.call_status == "ok"
    assert resp.overlap_count == 1
    assert resp.flags_agree is expected_agree


# --------------------------------------------------------------------------- 3. Helm values


def test_helm_values_leaves_image_tag_empty_for_app_version_default():
    values = yaml.safe_load((ROOT / "charts" / "agrisense-ds2" / "values.yaml").read_text(encoding="utf-8"))
    assert values["image"]["tag"] == ""
    deployment = (ROOT / "charts" / "agrisense-ds2" / "templates" / "deployment.yaml").read_text(encoding="utf-8")
    assert ".Values.image.tag | default .Chart.AppVersion" in deployment


# --------------------------------------------------------------------------- 4. fetch.py + agronit._iso


def test_fetch_render_params_normalizes_offset_and_naive_to_utc():
    eest = timezone(timedelta(hours=3))
    start_offset = datetime(2025, 7, 1, 9, 0, 0, tzinfo=eest)
    end_offset = datetime(2025, 7, 15, 9, 0, 0, tzinfo=eest)
    params = {
        "start_iso": "{start_iso}",
        "end_iso": "{end_iso}",
        "start_ms": "{start_ms}",
        "end_ms": "{end_ms}",
    }
    rendered = fetch.render_params(params, start_offset, end_offset)
    assert rendered["start_iso"] == "2025-07-01T06:00:00Z"
    assert rendered["end_iso"] == "2025-07-15T06:00:00Z"
    assert rendered["start_ms"] == str(int(datetime(2025, 7, 1, 6, 0, 0, tzinfo=UTC).timestamp() * 1000))
    assert rendered["end_ms"] == str(int(datetime(2025, 7, 15, 6, 0, 0, tzinfo=UTC).timestamp() * 1000))

    # Naive datetimes treated as UTC
    start_naive = datetime(2025, 7, 1, 6, 0, 0)
    end_naive = datetime(2025, 7, 15, 6, 0, 0)
    rendered_naive = fetch.render_params(params, start_naive, end_naive)
    assert rendered_naive == rendered


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("2025-07-01", "2025-07-01T00:00:00Z"),
        ("2025-07-01T06:00:00", "2025-07-01T06:00:00Z"),
        ("2025-07-01T06:00:00Z", "2025-07-01T06:00:00Z"),
        ("2025-07-01T06:00:00+00:00", "2025-07-01T06:00:00Z"),
        ("2025-07-01T09:00:00+03:00", "2025-07-01T06:00:00Z"),
        ("2025-07-01T01:30:00.500000-02:00", "2025-07-01T03:30:00Z"),
    ],
)
def test_agronit_iso_normalizes_to_utc_z(raw, expected):
    assert agronit._iso(raw) == expected


# --------------------------------------------------------------------------- 5. agronit.irrigation_obs


def test_irrigation_obs_missing_file_returns_empty_with_stderr_warning(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(agronit, "RAW", tmp_path)
    rows = agronit.irrigation_obs("2025-07-01", "2025-07-15", {"O11.1"})
    assert rows == []
    err = capsys.readouterr().err
    assert "irrigation_all.json" in err


def test_irrigation_obs_handles_naive_and_offset_bounds(tmp_path, monkeypatch):
    monkeypatch.setattr(agronit, "RAW", tmp_path)
    (tmp_path / "irrigation_all.json").write_text(
        json.dumps([{
            "fieldUuid": "O11.1",
            "areaStremma": 10.0,
            "events": [
                {"date": "2025-07-03", "volumeM3": 100},
                {"date": "2025-07-04", "volumeM3": 200},
                {"date": "2025-07-05", "volumeM3": 300},
            ],
        }]),
        encoding="utf-8",
    )
    # 2025-07-04 06:00 EEST == 2025-07-04T03:00:00Z
    rows_naive = agronit.irrigation_obs("2025-07-04T00:00:00", "2025-07-05T00:00:00", {"O11.1"})
    assert len(rows_naive) == 1
    assert rows_naive[0]["value"] == 20.0

    rows_offset = agronit.irrigation_obs("2025-07-04T06:00:00+03:00", "2025-07-05T06:00:00+03:00", {"O11.1"})
    assert len(rows_offset) == 1
    assert rows_offset[0]["value"] == 20.0


# --------------------------------------------------------------------------- 6. mapper missing value


def test_mapper_omitted_value_key_maps_to_none(tmp_path):
    raw = tmp_path / "rain.json"
    raw.write_text(
        json.dumps({
            "records": [{
                "timestamp": "2026-01-01T10:00:00",
                "device_id": "probe-1",
                "parcel_id": "P1",
                "variable": "rain",
            }]
        }),
        encoding="utf-8",
    )
    rows = map_raw(raw, "flat_example")
    assert len(rows) == 1
    assert rows[0]["variable"] == "rain"
    assert rows[0]["value"] is None


# --------------------------------------------------------------------------- 7. eval_ask parcel resolution


def test_eval_ask_uses_tools_resolve_parcel_exact_then_loose():
    bundle = BundleState.model_validate_json((eval_ask.SNAPSHOT / "bundle_state.json").read_bytes())
    case = next(c for c in eval_ask.read_questions() if c["id"] == "en-grape-crop")
    parcel = next(p for p in bundle.parcels if p.parcel_id == "Z1.1")
    fact = parcel.facts[0]

    def make_resp(parcel_arg):
        return AskResponse(
            status="answered",
            planner_mode="llm",
            locale="en",
            answer_text="WATER — irrigate the wine grape parcel.",
            tool_call={
                "name": "get_parcel_diagnostics",
                "args": {"parcel": parcel_arg} if parcel_arg is not None else {},
                "ok": True,
                "elapsed_ms": 1,
            },
            facts=[fact],
            fact_ids=[fact.fact_id],
            elapsed_ms=10,
        )

    # Loose string accepted by tools.resolve_parcel -> must pass
    assert eval_ask.check_response(case, make_resp("wine grape parcel"), bundle, 10) == []
    # Ambiguous parcel string -> must fail
    ambiguous_errs = eval_ask.check_response(case, make_resp("field"), bundle, 10)
    assert any("tool parcel must resolve to Z1.1" in e for e in ambiguous_errs)
    # Wrong parcel -> must fail
    wrong_errs = eval_ask.check_response(case, make_resp("O11.1"), bundle, 10)
    assert any("tool parcel must resolve to Z1.1" in e for e in wrong_errs)
    # Missing parcel arg -> must fail
    missing_errs = eval_ask.check_response(case, make_resp(None), bundle, 10)
    assert any("tool parcel must resolve to Z1.1" in e for e in missing_errs)


# --------------------------------------------------------------------------- 8. Makefile audio target


def test_makefile_audio_rebuilds_bundle_with_history():
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    audio_section = makefile.split("audio:", 1)[1]
    assert "scripts/make_audio.py" in audio_section
    assert "services.preprocess.build_bundle" in audio_section
    assert "--history data/raw/history_O11.1.json" in audio_section


def test_verify_live_skips_when_fixtures_served(monkeypatch, tmp_path):
    """Issue #7: never report a live comparison against data the UI is not showing."""
    from services.ds2_ingest import verify_live as vl
    monkeypatch.setattr(vl, "SNAPSHOT", None)
    monkeypatch.setattr("services.ds2_ingest.client.load_env", lambda: None)
    monkeypatch.setenv("DATA_SOURCE", "fixtures")
    r = vl.verify_live()
    assert r.call_status == "unavailable" and r.overlap_count == 0 and r.flags_agree is None
    monkeypatch.setenv("DATA_SOURCE", "snapshot")
    monkeypatch.setenv("SNAPSHOT_DIR", str(tmp_path))  # custom dir without a parquet
    assert vl._snapshot() == tmp_path / "obs_long.parquet"
    assert vl.verify_live().call_status == "unavailable"
