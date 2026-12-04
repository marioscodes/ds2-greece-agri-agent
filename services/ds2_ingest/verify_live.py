"""Compare a single DS2 telemetry fetch against the saved observations."""

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

from contracts.models import VerifyLiveResponse
from services.ds2_ingest.client import DS2Client
from services.ds2_ingest.fetch import render_params
from services.ds2_ingest.mapper import _load_schema, map_raw

ROOT = Path(__file__).resolve().parents[2]
# Test override; otherwise resolved per call from the same env the API serves (DATA_SOURCE/SNAPSHOT_DIR).
SNAPSHOT: Path | None = None


def _snapshot() -> Path:
    if SNAPSHOT is not None:
        return Path(SNAPSHOT)
    snap = Path(os.environ.get("SNAPSHOT_DIR", "data/snapshots/latest"))
    return (snap if snap.is_absolute() else ROOT / snap) / "obs_long.parquet"
# compare sensor-fault flags only: GAP_SHORT / PENDING_CONFIRMATION depend on the window length
FAULT_FLAGS = {"OUT_OF_RANGE", "OUTAGE", "STUCK", "SPIKE", "DUPLICATE_CONFLICT"}


def _key(row):
    return row["parcel_id"], row["sensor_id"], row["variable"], row["ts_utc"]


def _flag_sets(rows):
    flags = {}
    for row in rows:
        flags.setdefault(_key(row), set()).update(set(row["qc_flags"] or []) & FAULT_FLAGS)
    return flags


def _snapshot_flags():
    with duckdb.connect() as conn:
        conn.execute("SET TimeZone = 'UTC'")
        rows = conn.execute(
            "SELECT parcel_id, sensor_id, variable, ts_utc, qc_flags FROM read_parquet(?)", [str(_snapshot())]
        ).fetchall()
    return _flag_sets(
        {"parcel_id": parcel, "sensor_id": sensor, "variable": variable, "ts_utc": ts, "qc_flags": flags}
        for parcel, sensor, variable, ts, flags in rows
    )


def _snapshot_end():
    try:
        with duckdb.connect() as conn:
            conn.execute("SET TimeZone = 'UTC'")
            return conn.execute("SELECT max(ts_utc) FROM read_parquet(?)", [str(_snapshot())]).fetchone()[0]
    except Exception:
        return None


def _flags_agree(rows, snapshot, overlap):
    try:
        from services.preprocess.qc import qc_observations
    except ImportError:
        return None

    live = _flag_sets(qc_observations(rows))
    return all(key in live and live[key] == snapshot[key] for key in overlap)


def _values_equal(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) < 1e-6


def _verify_agronit(checked_at) -> VerifyLiveResponse:
    """AgroNIT dataplane: re-fetch the hero field's last 48 h of the snapshot window, live, and diff."""
    import json

    import yaml

    from services.ds2_ingest import agronit

    start = None
    end = None
    try:
        from services.preprocess.qc import qc_observations

        bundle = json.loads((_snapshot().parent / "bundle_state.json").read_text())
        hero = bundle["manifest"]["hero_parcel_id"]
        meta = yaml.safe_load(agronit.FIELDS_YAML.read_text())["parcels"].get(hero, {})
        end = _snapshot_end() or checked_at
        end = end.replace(tzinfo=UTC) if end.tzinfo is None else end.astimezone(UTC)
        start = end - timedelta(hours=48)
        payload = agronit.fetch_timeseries(start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                                           (end + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                                           field_id=meta.get("field_id"), timeout=8.0)
        rows = [r for r in agronit.map_timeseries(payload) if r["parcel_id"] == hero]
        with duckdb.connect() as conn:
            conn.execute("SET TimeZone = 'UTC'")
            snap = conn.execute(
                "SELECT parcel_id, sensor_id, variable, ts_utc, value, qc_flags FROM read_parquet(?) WHERE parcel_id = ?",
                [str(_snapshot()), hero]).fetchall()
        snap_map = {(pa, se, va, ts): (v, set(f or []) & FAULT_FLAGS) for pa, se, va, ts, v, f in snap}
        live = {_key(r): r for r in qc_observations(rows)}
        overlap = [k for k in live if k in snap_map]
        same_value = sum(1 for k in overlap if _values_equal(live[k]["value"], snap_map[k][0]))
        soil = [k for k in overlap if k[2] in {"soil_tension", "soil_moisture"}]
        agree = all((set(live[k]["qc_flags"] or []) & FAULT_FLAGS) == snap_map[k][1] for k in soil) if soil else None
        return VerifyLiveResponse(
            call_status="ok", coverage="comparable" if overlap else "not_comparable",
            ds2_component=agronit.COMPONENT, endpoint_path=agronit.ENDPOINT,
            window_start_utc=start, window_end_utc=end, overlap_count=len(overlap), flags_agree=agree,
            message_en=(f"Live DS2 returned {len(rows)} readings for {hero}; {same_value}/{len(overlap)} overlapping "
                        f"values identical to the snapshot. Sensor-fault flags compared; the irrigation-based air-gap check "
                        f"needs the irrigation log and is not re-run on this 48 h window." if overlap else
                        f"Live DS2 answered for {hero} but no readings overlap the snapshot window."),
            checked_at_utc=checked_at)
    except Exception as exc:  # plain timeout / HTTP / snapshot / parse error -> honest "unavailable"
        return VerifyLiveResponse(
            call_status="unavailable", coverage=None, ds2_component=agronit.COMPONENT,
            endpoint_path=agronit.ENDPOINT, window_start_utc=start, window_end_utc=end, overlap_count=0,
            flags_agree=None, message_en=f"DS2 live call failed ({type(exc).__name__}); showing snapshot only.",
            checked_at_utc=checked_at)


def verify_live() -> VerifyLiveResponse:
    checked_at = datetime.now(UTC)
    from services.ds2_ingest import agronit
    from services.ds2_ingest.client import load_env

    load_env()
    if SNAPSHOT is None and (os.getenv("DATA_SOURCE", "fixtures") == "fixtures" or not _snapshot().exists()):
        # the UI is showing fixtures (or no snapshot): never report a comparison against other data
        return VerifyLiveResponse(
            call_status="unavailable", coverage=None, ds2_component=None, endpoint_path=None,
            window_start_utc=None, window_end_utc=None, overlap_count=0, flags_agree=None,
            message_en="No comparable snapshot is being served (fixture data); live check skipped.",
            checked_at_utc=checked_at)
    if os.getenv("DS2_TOKEN_SOIL_WEATHER") and "agronit" in agronit._base():
        return _verify_agronit(checked_at)
    endpoint = os.getenv("DS2_VERIFY_PATH")
    component = None
    stage = "configuration"
    try:
        schema = _load_schema()
        source_key = os.getenv("DS2_VERIFY_SOURCE") or schema.get("default_source")
        source = schema["sources"][source_key]
        endpoint = endpoint or source["endpoint_path"]
        component = source.get("ds2_component")
        client = DS2Client()
        with TemporaryDirectory() as directory:
            raw_path = Path(directory) / "live.json"
            stage = "request"
            # ask DS2 for the snapshot's last 48 h so the comparison can overlap
            end = _snapshot_end() or checked_at
            params = render_params(source.get("params"), end - timedelta(hours=48), end)
            provenance = client.save_raw(endpoint, params, raw_path)
            endpoint = provenance["endpoint_path"]
            stage = "mapping"
            rows = map_raw(raw_path, source_key)
        stage = "comparison"
        snapshot = _snapshot_flags() if rows else {}
        overlap = snapshot.keys() & {_key(row) for row in rows}
        flags_agree = _flags_agree(rows, snapshot, overlap) if overlap else None
        return VerifyLiveResponse(
            call_status="ok",
            coverage="comparable" if overlap else "not_comparable",
            ds2_component=component,
            endpoint_path=endpoint,
            window_start_utc=min((row["ts_utc"] for row in rows), default=None),
            window_end_utc=max((row["ts_utc"] for row in rows), default=None),
            overlap_count=len(overlap),
            flags_agree=flags_agree,
            message_en="DS2 observations overlap the snapshot." if overlap else
            "DS2 responded, but no observations overlap the snapshot.",
            checked_at_utc=checked_at,
        )
    except Exception:
        messages = {
            "configuration": "DS2 live verification configuration is missing or invalid.",
            "request": "The DS2 live request could not be completed.",
            "mapping": "DS2 responded, but its observations could not be mapped.",
            "comparison": "DS2 responded, but the snapshot comparison could not be completed.",
        }
        return VerifyLiveResponse(
            call_status="unavailable", coverage=None, ds2_component=component,
            endpoint_path=endpoint, window_start_utc=None, window_end_utc=None,
            overlap_count=0, flags_agree=None, message_en=messages[stage], checked_at_utc=checked_at,
        )
