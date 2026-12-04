"""DuckDB `obs_long` table: load, deduplicate (flag conflicts), export Parquet."""

from __future__ import annotations

import os
from pathlib import Path

import duckdb

COLUMNS = ["ts_utc", "parcel_id", "sensor_id", "variable", "value", "unit", "source_dataset_id",
           "uplink_id", "expected_cadence_s", "is_imputed", "origin", "qc_flags"]
KEY = ("source_dataset_id", "parcel_id", "sensor_id", "variable", "ts_utc")

DDL = """
CREATE OR REPLACE TABLE obs_long (
    ts_utc TIMESTAMPTZ NOT NULL, parcel_id VARCHAR NOT NULL, sensor_id VARCHAR NOT NULL,
    variable VARCHAR NOT NULL, value DOUBLE, unit VARCHAR NOT NULL, source_dataset_id VARCHAR NOT NULL,
    uplink_id VARCHAR, expected_cadence_s INTEGER, is_imputed BOOLEAN NOT NULL DEFAULT false,
    origin VARCHAR NOT NULL, qc_flags VARCHAR[] NOT NULL DEFAULT []
)"""


def connect(path: str | None = None) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(path or os.environ.get("DUCKDB_PATH", ":memory:"))
    con.execute("SET TimeZone='UTC'")
    return con


def dedupe(rows: list[dict]) -> list[dict]:
    """Keep the first row per key; flag DUPLICATE_CONFLICT when a later row disagrees on value."""
    seen: dict[tuple, dict] = {}
    for r in rows:
        k = tuple(r[c] for c in KEY)
        if k not in seen:
            seen[k] = {**r, "qc_flags": list(r.get("qc_flags") or [])}
        elif seen[k]["value"] != r["value"] and "DUPLICATE_CONFLICT" not in seen[k]["qc_flags"]:
            seen[k]["qc_flags"].append("DUPLICATE_CONFLICT")
    return sorted(seen.values(), key=lambda r: (r["parcel_id"], r["sensor_id"], r["variable"], r["ts_utc"]))


def write_table(con: duckdb.DuckDBPyConnection, rows: list[dict]) -> None:
    con.execute(DDL)
    con.executemany(f"INSERT INTO obs_long VALUES ({', '.join('?' * len(COLUMNS))})",
                    [[r[c] for c in COLUMNS] for r in rows])


def read_rows(con: duckdb.DuckDBPyConnection, sql: str = "SELECT * FROM obs_long") -> list[dict]:
    cur = con.execute(sql)
    names = [d[0] for d in cur.description]
    return [dict(zip(names, row)) for row in cur.fetchall()]


def export_parquet(con: duckdb.DuckDBPyConnection, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    lit = str(out).replace("'", "''")
    con.execute(f"COPY (SELECT * FROM obs_long ORDER BY parcel_id, sensor_id, variable, ts_utc) "
                f"TO '{lit}' (FORMAT parquet, COMPRESSION zstd)")


def load_parquet(path: Path) -> list[dict]:
    con = connect(":memory:")
    lit = str(path).replace("'", "''")
    return read_rows(con, f"SELECT {', '.join(COLUMNS)} FROM read_parquet('{lit}')")
