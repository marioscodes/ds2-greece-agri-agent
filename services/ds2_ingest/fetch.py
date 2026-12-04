"""Fetch one configured DS2 source for a time window -> data/raw/<source>.json + .parquet + provenance.

  uv run python -m services.ds2_ingest.fetch <source_key> [--days 14] [--end 2026-07-15T09:00Z]

`params` in schema_map.yaml may use placeholders filled from the window:
  {start_ms} {end_ms} (epoch ms, ThingsBoard)  {start_iso} {end_iso} (ISO-8601 UTC)
Ask for RAW readings (ThingsBoard: agg=NONE): aggregated/forward-filled data hides outages.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from services.ds2_ingest.client import DS2Client
from services.ds2_ingest.mapper import _load_schema, map_raw, write_raw_obs

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"


def _to_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def render_params(params: dict | None, start: datetime, end: datetime) -> dict | None:
    if not params:
        return params
    start_utc, end_utc = _to_utc(start), _to_utc(end)
    ctx = {"start_ms": int(start_utc.timestamp() * 1000), "end_ms": int(end_utc.timestamp() * 1000),
           "start_iso": start_utc.strftime("%Y-%m-%dT%H:%M:%SZ"), "end_iso": end_utc.strftime("%Y-%m-%dT%H:%M:%SZ")}
    return {k: (v.format(**ctx) if isinstance(v, str) else v) for k, v in params.items()}


def fetch(source_key: str, start: datetime, end: datetime, client: DS2Client | None = None) -> tuple[Path, dict]:
    source = _load_schema()["sources"][source_key]
    client = client or DS2Client(timeout=30.0)
    raw = RAW / f"{source_key}.json"
    prov = client.save_raw(source["endpoint_path"], render_params(source.get("params"), start, end), raw)
    prov.update(dataset_id=source["dataset_id"], title=source.get("title"), ds2_component=source.get("ds2_component"))
    rows = map_raw(raw, source_key)
    out = RAW / f"{source_key}.parquet"
    write_raw_obs(rows, out)
    log = RAW / "provenance.json"
    items = [p for p in (json.loads(log.read_text()) if log.exists() else []) if p.get("source_key") != source_key]
    items.append({**prov, "source_key": source_key, "rows": len(rows)})
    log.write_text(json.dumps(items, indent=1))
    return out, prov


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("source_key")
    ap.add_argument("--days", type=float, default=14)
    ap.add_argument("--end", help="window end (ISO, UTC); default: now")
    a = ap.parse_args()
    end = _to_utc(datetime.fromisoformat(a.end.replace("Z", "+00:00"))) if a.end else datetime.now(UTC)
    out, prov = fetch(a.source_key, end - timedelta(days=a.days), end)
    print(f"{prov['status']} {prov['endpoint_path']} -> {out.relative_to(ROOT)}")
    print(f"next: uv run python scripts/profile_raw.py {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
