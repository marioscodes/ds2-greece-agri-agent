"""Print a <2 KB schema profile of a raw CSV/JSON/NDJSON/Parquet file (never dump raw data).

Usage: uv run python scripts/profile_raw.py <file> [--max-bytes 2000]
"""

import sys

import duckdb

MAX = int(sys.argv[sys.argv.index("--max-bytes") + 1]) if "--max-bytes" in sys.argv else 2000


def main(path: str) -> None:
    con = duckdb.connect()
    con.execute("SET TimeZone='UTC'")
    reader = "read_parquet" if path.endswith(".parquet") else "read_json_auto" if path.endswith((".json", ".ndjson", ".jsonl")) else "read_csv_auto"
    lit = "'" + path.replace("'", "''") + "'"
    con.execute(f"CREATE VIEW t AS SELECT * FROM {reader}({lit})")
    n = con.execute("SELECT count(*) FROM t").fetchone()[0]
    cols = con.execute("DESCRIBE t").fetchall()
    out = [f"file={path} rows={n} cols={len(cols)}"]
    for name, typ, *_ in cols:
        q = f'"{name}"'
        nulls, distinct = con.execute(f"SELECT count(*) - count({q}), approx_count_distinct({q}) FROM t").fetchone()
        line = f"- {name} [{typ[:30]}] nulls={nulls} distinct~{distinct}"
        if typ.startswith(("TINYINT", "SMALLINT", "INTEGER", "BIGINT", "HUGEINT", "UBIGINT", "UINTEGER", "DOUBLE", "FLOAT", "DECIMAL", "TIMESTAMP", "DATE")):
            lo, hi = con.execute(f"SELECT min({q}), max({q}) FROM t").fetchone()
            line += f" min={lo} max={hi}"
        else:
            ex = con.execute(f"SELECT DISTINCT CAST({q} AS VARCHAR)[:24] FROM t WHERE {q} IS NOT NULL LIMIT 3").fetchall()
            line += " e.g. " + " | ".join(r[0] for r in ex)
        out.append(line)
    text = "\n".join(out)
    print(text[:MAX] + ("\n...[truncated]" if len(text) > MAX else ""))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1])
