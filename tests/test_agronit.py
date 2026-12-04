"""Offline regression tests for AgroNIT mapping, QC, and live comparison."""

import json
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from services.ds2_ingest import agronit, client, verify_live
from services.ds2_ingest.mapper import write_raw_obs
from services.preprocess import build_bundle, bundle, qc

START = datetime(2025, 7, 4, 3, tzinfo=UTC)
PARCEL = "O11.1"


@pytest.fixture
def payload():
    return {
        "meta": {
            "interval": "1h",
            "sources": [
                {"field_id": "first", "field_uuid": PARCEL,
                 "agro": {"device": "gateway_X", "node": "node_Y"},
                 "meteo": {"device": "gateway_X", "node": "node_Z"}},
                {"field_id": "second", "field_uuid": "A49.1",
                 "agro": {"device": "gateway_X", "node": "node_W"},
                 "meteo": {"device": "gateway_X", "node": "node_Z"}},
            ],
        },
        "data": [
            {"field_id": "first", "timestamp": "2025-07-04T03:00:00Z",
             "measurements": {"WATERMARK": 40, "AIRTEMP": 24, "RAINMM": None}},
            {"field_id": "second", "timestamp": "2025-07-04T03:00:00Z",
             "measurements": {"WATERMARK": 35, "RAINMM": 0.5}},
            {"field_id": "first", "timestamp": "2025-07-04T04:00:00Z",
             "measurements": {"RAINMM": 0}},
        ],
    }


def test_map_timeseries(payload):
    rows = agronit.map_timeseries(payload)
    assert [
        (r["parcel_id"], r["sensor_id"], r["variable"], r["unit"], r["value"], r["ts_utc"])
        for r in rows
    ] == [
        (PARCEL, "gateway_X/node_Y", "soil_tension", "kPa", 40.0, START),
        (PARCEL, "gateway_X/node_Z", "air_temp", "degC", 24.0, START),
        ("A49.1", "gateway_X/node_W", "soil_tension", "kPa", 35.0, START),
        ("A49.1", "gateway_X/node_Z", "rain", "mm", 0.5, START),
        (PARCEL, "gateway_X/node_Z", "rain", "mm", 0.0, START + timedelta(hours=1)),
    ]
    assert all(r["origin"] == "real" and r["uplink_id"] is None for r in rows)
    assert all(r["expected_cadence_s"] == 3600 for r in rows)


@pytest.mark.parametrize(("volume_m3", "depth_mm"), [(93, 10.0), (930, 100.0)])
def test_irrigation_obs(tmp_path, monkeypatch, volume_m3, depth_mm):
    monkeypatch.setattr(agronit, "RAW", tmp_path)
    (tmp_path / "irrigation_all.json").write_text(json.dumps([{
        "fieldUuid": PARCEL,
        "areaStremma": 9.3,
        "events": [
            {"date": day, "volumeM3": volume_m3}
            for day in ("2025-07-03", "2025-07-04", "2025-07-05")
        ],
    }]))
    rows = agronit.irrigation_obs("2025-07-04T03:00:00Z", "2025-07-05T03:00:00Z", {PARCEL})
    assert len(rows) == 1
    row = rows[0]
    assert (row["parcel_id"], row["ts_utc"], row["variable"], row["value"], row["unit"]) == (
        PARCEL, START, "irrigation", depth_mm, "mm",
    )


def soil_rows(payload, *, wet_after=None):
    template = agronit.map_timeseries(payload)[0]
    return [
        dict(template, ts_utc=START + timedelta(hours=hour),
             value=30.0 if wet_after is not None and hour >= wet_after else 200.0)
        for hour in range(49)
    ]


def irrigation_row(template):
    return dict(template, sensor_id="irrigation-log", variable="irrigation", value=94.0,
                unit="mm", expected_cadence_s=None, source_dataset_id="field-irrigation-v2")


@pytest.mark.parametrize(("irrigated", "wet_after"), [(True, None), (True, 12), (False, None)])
def test_air_gap(payload, irrigated, wet_after):
    soil = soil_rows(payload, wet_after=wet_after)
    rows = [*soil, irrigation_row(soil[0])] if irrigated else soil
    result = qc.run_qc(rows)
    events = [event for event in result.events if event.flag == "AIR_GAP"]
    flagged = [row for row in result.rows if "AIR_GAP" in row["qc_flags"]]

    if irrigated and wet_after is None:
        assert flagged == soil
        assert len(events) == 1
        event = events[0]
        assert (event.parcel_id, event.start, event.hours, event.irrigation_mm) == (PARCEL, START, 48, 94.0)
    else:
        assert flagged == events == []


def test_bundle_outage_reason_wins_over_stuck(payload):
    soil = soil_rows(payload)
    # The latest reading follows an outage and still belongs to the flat run.
    result = qc.run_qc([*soil[:40], soil[-1]])
    assert {"OUTAGE", "STUCK"} <= set(soil[-1]["qc_flags"])
    card = bundle.build_bundle(result, cfg=bundle.load_config()).parcels[0].card
    assert card.verdict == "CHECK_SENSOR"
    assert "sent no data" in card.spoken_brief_en


def test_bundle_air_gap_reason_references_irrigation(payload):
    soil = soil_rows(payload)
    result = qc.run_qc([*soil, irrigation_row(soil[0])])
    card = bundle.build_bundle(result, cfg=bundle.load_config()).parcels[0].card
    assert card.verdict == "CHECK_SENSOR"
    assert "irrigation" in card.spoken_brief_en
    assert f"{PARCEL}.irrigation_mm" in card.fact_ids


@pytest.fixture
def live_snapshot(tmp_path, monkeypatch, payload):
    monkeypatch.setattr(client, "load_env", lambda: None)
    monkeypatch.setattr(agronit, "load_env", lambda: None)
    monkeypatch.setenv("DS2_BASE_URL", "https://agronit.invalid")
    monkeypatch.setenv("DS2_TOKEN_SOIL_WEATHER", "x")
    fields = tmp_path / "fields.yaml"
    fields.write_text(f"parcels:\n  {PARCEL}:\n    field_id: first\n")
    monkeypatch.setattr(agronit, "FIELDS_YAML", fields)

    raw = tmp_path / "raw.parquet"
    write_raw_obs([dict(row, origin="synthetic") for row in agronit.map_timeseries(payload)], raw)
    build_bundle.main(["--input", str(raw), "--out", str(tmp_path), "--hero", PARCEL])
    monkeypatch.setattr(verify_live, "SNAPSHOT", tmp_path / "obs_long.parquet")


@pytest.mark.parametrize("timed_out", [True, False], ids=["timeout", "overlap"])
def test_verify_live_agronit(live_snapshot, monkeypatch, payload, timed_out):
    calls = []

    def fetch(start, end, *, field_id, timeout):
        calls.append((field_id, timeout))
        if timed_out:
            raise httpx.TimeoutException("simulated timeout")
        return payload

    monkeypatch.setattr(agronit, "fetch_timeseries", fetch)
    response = verify_live.verify_live()

    assert calls == [("first", 8.0)]
    assert response.call_status == ("unavailable" if timed_out else "ok")
    assert response.coverage == (None if timed_out else "comparable")
    assert response.overlap_count == (0 if timed_out else 3)
