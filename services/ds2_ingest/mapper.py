"""Map configured telemetry formats to validated observations."""

import csv
import json
import logging
from datetime import UTC, datetime
from math import isfinite
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import yaml

from contracts.models import Observation

SCHEMA_MAP = Path(__file__).with_name("schema_map.yaml")
logger = logging.getLogger(__name__)


def _load_schema(path=None):
    return yaml.safe_load(Path(path or SCHEMA_MAP).read_text(encoding="utf-8"))


def _records(payload, source):
    if source["format"] == "thingsboard":
        for key in source["variables"]:
            for record in payload.get(key, []):
                yield key, record
    elif source["format"] == "flat":
        if isinstance(payload, dict) and (key := source.get("records_key")):
            payload = payload[key]
        if not isinstance(payload, list):
            raise ValueError("Flat payload must contain a list of records")
        for record in payload:
            yield record.get(source["fields"]["variable"]), record
    else:
        raise ValueError("Unsupported telemetry format")


def _timestamp(value, source, zone):
    if source.get("timestamp_format") == "epoch_ms":
        return datetime.fromtimestamp(float(value) / 1000, UTC)
    timestamp = datetime.fromisoformat(str(value))
    if timestamp.tzinfo is None:
        first = timestamp.replace(tzinfo=zone, fold=0)
        second = timestamp.replace(tzinfo=zone, fold=1)
        if first.utcoffset() != second.utcoffset():
            return None
        timestamp = first
    return timestamp.astimezone(UTC)


def _identifier(value):
    return None if value is None or value == "" else str(value)


def _measurement(raw, input_unit, variable):
    unit = variable["unit"]
    if unit not in {"kPa", "degC", "pct", "mm"}:
        raise ValueError("Unsupported canonical unit")
    if raw is None or raw == "":
        return None
    conversions = variable.get("conversions", {})
    if input_unit != unit and input_unit not in conversions:
        raise ValueError("Missing telemetry unit conversion")
    conversion = conversions.get(input_unit, {})
    value = float(raw) * conversion.get("scale", 1) + conversion.get("offset", 0)
    if conversion.get("invert"):
        value = -value
    if conversion.get("abs"):
        value = abs(value)
    if not isfinite(value):
        raise ValueError("Non-finite telemetry value")
    return value


def map_raw(raw_path: Path, source_key: str, schema_map_path: Path | None = None) -> list[dict]:
    source = _load_schema(schema_map_path)["sources"][source_key]
    with raw_path.open(encoding="utf-8-sig", newline="") as handle:
        payload = list(csv.DictReader(handle)) if raw_path.suffix.lower() == ".csv" else json.load(handle)

    fields = source["fields"]
    defaults = source.get("defaults", {})
    zone = ZoneInfo(source.get("timezone", "Europe/Athens"))
    rows = []
    quarantined = 0
    for key, record in _records(payload, source):
        variable = source["variables"].get(key)
        if variable is None:
            continue
        ts = _timestamp(record[fields["timestamp"]], source, zone)
        if ts is None:
            quarantined += 1
            continue
        sensor = _identifier(record.get(fields.get("sensor_id"))) or defaults.get("sensor_id")
        parcel = _identifier(record.get(fields.get("parcel_id"))) or source.get("device_parcels", {}).get(sensor)
        unit = record.get(fields.get("unit")) or variable.get("input_unit", variable["unit"])
        row = Observation.model_validate({
            "ts_utc": ts,
            "sensor_id": sensor,
            "parcel_id": parcel,
            "variable": variable.get("variable", key),
            "value": _measurement(record.get(fields["value"]), unit, variable),
            "unit": variable["unit"],
            "source_dataset_id": source["dataset_id"],
            "uplink_id": _identifier(record.get(fields.get("uplink_id"))),
            "expected_cadence_s": variable.get("expected_cadence_s"),
            "origin": source.get("origin", "real"),
        })
        rows.append(row.model_dump())
    if quarantined:
        logger.warning("Quarantined %d rows with ambiguous or nonexistent local times", quarantined)
    return rows


def write_raw_obs(rows: list[dict], out_parquet: Path = Path("data/raw/obs_real.parquet")) -> None:
    out_parquet.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect() as conn:
        conn.execute("""
            CREATE TABLE obs (
                ts_utc TIMESTAMPTZ, parcel_id VARCHAR, sensor_id VARCHAR, variable VARCHAR,
                value DOUBLE, unit VARCHAR, source_dataset_id VARCHAR, uplink_id VARCHAR,
                expected_cadence_s BIGINT, is_imputed BOOLEAN, origin VARCHAR, qc_flags VARCHAR[]
            )
        """)
        if rows:
            conn.executemany(
                "INSERT INTO obs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [tuple(row[field] for field in Observation.model_fields) for row in rows],
            )
        conn.execute("COPY obs TO ? (FORMAT PARQUET)", [str(out_parquet)])


if __name__ == "__main__":  # uv run python -m services.ds2_ingest.mapper <raw> <source_key> <out.parquet> [schema_map]
    import sys

    raw, key, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    mapped = map_raw(raw, key, Path(sys.argv[4]) if len(sys.argv) > 4 else None)
    write_raw_obs(mapped, out)
    print(f"mapped {len(mapped)} rows -> {out}")
