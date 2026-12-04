import json
from datetime import UTC, datetime

import duckdb
import httpx

from contracts.models import Observation, VerifyLiveResponse
from services.ds2_ingest import client
from services.ds2_ingest.mapper import map_raw, write_raw_obs
from services.ds2_ingest.verify_live import verify_live


def test_map_thingsboard_and_write_parquet(tmp_path):
    raw = tmp_path / "telemetry.json"
    raw.write_text(json.dumps({"tension": [{"ts": 1767225600000, "value": "-27.5"}]}))
    rows = map_raw(raw, "thingsboard_example")
    assert rows == [{
        "ts_utc": datetime(2026, 1, 1, tzinfo=UTC),
        "parcel_id": "example-parcel",
        "sensor_id": "example-device",
        "variable": "soil_tension",
        "value": 27.5,
        "unit": "kPa",
        "source_dataset_id": "thingsboard-example",
        "uplink_id": None,
        "expected_cadence_s": 900,
        "is_imputed": False,
        "origin": "real",
        "qc_flags": [],
    }]

    parquet = tmp_path / "obs_real.parquet"
    write_raw_obs(rows, parquet)
    with duckdb.connect() as conn:
        conn.execute("SET TimeZone = 'UTC'")
        relation = conn.read_parquet(str(parquet))
        assert relation.columns == list(Observation.model_fields)
        assert relation.fetchall() == [tuple(rows[0].values())]


def test_map_flat_localizes_and_quarantines_dst(tmp_path, caplog):
    raw = tmp_path / "records.json"
    base = {
        "device_id": "probe-1",
        "parcel_id": "P1",
        "variable": "tension",
        "value": "-33",
        "unit": "cbar",
        "uplink_id": 12,
    }
    raw.write_text(json.dumps({"records": [
        dict(base, timestamp="2026-01-01T10:00:00"),
        dict(base, timestamp="2026-03-29T03:30:00"),
        dict(base, timestamp="2026-10-25T03:30:00"),
    ]}))
    row, = map_raw(raw, "flat_example")
    assert row["ts_utc"] == datetime(2026, 1, 1, 8, tzinfo=UTC)
    assert row["parcel_id"] == "P1"
    assert row["sensor_id"] == "probe-1"
    assert row["uplink_id"] == "12"
    assert (row["value"], row["unit"]) == (33.0, "kPa")
    assert "Quarantined 2 rows" in caplog.text


def test_verify_live_unreachable(monkeypatch, tmp_path):
    from services.ds2_ingest import verify_live as _vl
    monkeypatch.setattr(_vl, "SNAPSHOT", tmp_path / "obs_long.parquet")  # pretend a snapshot is served

    def unreachable(request):
        raise httpx.ConnectError("simulated connection failure", request=request)

    monkeypatch.setattr(client, "load_env", lambda: None)
    monkeypatch.setenv("DS2_BASE_URL", "https://ds2.invalid")
    monkeypatch.setenv("DS2_AUTH_MODE", "none")
    monkeypatch.setenv("DS2_VERIFY_SOURCE", "thingsboard_example")
    monkeypatch.setenv("DS2_VERIFY_PATH", "/telemetry")
    with httpx.Client(transport=httpx.MockTransport(unreachable)) as mock_client:
        monkeypatch.setattr(client.httpx, "stream", mock_client.stream)
        response = VerifyLiveResponse.model_validate(verify_live().model_dump())
    assert response.call_status == "unavailable"
    assert response.coverage is None
    assert response.overlap_count == 0
    assert response.flags_agree is None
    assert response.checked_at_utc.utcoffset().total_seconds() == 0
    assert response.message_en == "The DS2 live request could not be completed."
