"""AgroNIT / DigiAgro DS2 public dataplane (Thessaly pilot): fetch + map to obs_long.

One endpoint for all datasets; the dataset is selected by the token, sent RAW in `Authorization`
(no "Bearer" prefix). Tokens live in .env as DS2_TOKEN_<NAME>.

  uv run python -m services.ds2_ingest.agronit fetch --start 2025-07-01 --end 2025-07-15   # soil+weather
  uv run python -m services.ds2_ingest.agronit fields                                    # crops/areas (irrigation)

Upstream facts (from the API's own metadata): hourly/15-min MEAN buckets (not raw uplinks, so the
stuck-vs-outage uplink test is unavailable); missing values are omitted, never zero-filled; fields
sharing a gateway/node share measurements and are not independent sensors; native units.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

import httpx
import yaml

from services.ds2_ingest.client import load_env

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
DATASET_ID = "greek-soil-weather-timeseries"
COMPONENT = "DS2 Dataplane (AgroNIT DigiAgro, public API)"
ENDPOINT = "/api/public"
FIELDS_YAML = ROOT / "services" / "preprocess" / "parcels_agronit.yaml"

# source measurement -> (variable, canonical unit, which device: agro|meteo)
VARIABLES = {
    "WATERMARK": ("soil_tension", "kPa", "agro"),  # Watermark: kPa == cbar, higher = drier
    "SOILTEMP": ("soil_temp", "degC", "agro"),
    "AIRTEMP": ("air_temp", "degC", "meteo"),
    "AIRHUMID": ("rh", "pct", "meteo"),
    "RAINMM": ("rain", "mm", "meteo"),  # missing stays missing, never 0
    "LEAFWET": ("leaf_wet", "pct", "meteo"),
}
CROPS = {  # normalizedCrop -> (en, el)
    "apple": ("apple", "μηλιά"), "peach": ("peach", "ροδακινιά"), "nectarine": ("nectarine", "νεκταρινιά"),
    "cherry": ("cherry", "κερασιά"), "pear": ("pear", "αχλαδιά"), "apricot": ("apricot", "βερικοκιά"),
    "kiwi": ("kiwi", "ακτινίδιο"), "olive": ("olive", "ελιά"), "cotton": ("cotton", "βαμβάκι"),
    "maize": ("maize", "καλαμπόκι"), "corn": ("maize", "καλαμπόκι"), "wheat": ("wheat", "σιτάρι"),
    "grape": ("grape", "αμπέλι"), "vineyard": ("grape", "αμπέλι"), "almond": ("almond", "αμυγδαλιά"),
    "walnut": ("walnut", "καρυδιά"), "tomato": ("tomato", "ντομάτα"), "alfalfa": ("alfalfa", "μηδική"),
    "clingstone_peach": ("clingstone peach", "συμπύρηνη ροδακινιά"), "potato": ("potato", "πατάτα"),
    "wine_grape": ("wine grape", "οινοποιήσιμο σταφύλι"), "table_grape": ("table grape", "επιτραπέζιο σταφύλι"),
    "plum": ("plum", "δαμασκηνιά"), "pistachio": ("pistachio", "φιστικιά"), "quince": ("quince", "κυδωνιά"),
}


def _base() -> str:
    load_env()
    return os.environ.get("DS2_BASE_URL", "https://ds2dataplane.idt.digiagro.ds2.agronit.gr/api/public").rstrip("/")


def get(token_name: str, params: dict | None = None, timeout: float = 60.0) -> dict | list:
    load_env()
    r = httpx.get(_base(), headers={"Authorization": os.environ[f"DS2_TOKEN_{token_name}"]},
                  params=params, timeout=timeout)
    r.raise_for_status()
    return r.json()


def _iso(s: str | datetime) -> str:
    """API accepts only Z-suffixed UTC (e.g. 2024-01-01T00:00:00Z); '+00:00' -> HTTP 500."""
    dt = s if isinstance(s, datetime) else datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_timeseries(start: str, end: str, interval: str = "1h", field_id: str | None = None,
                     timeout: float = 60.0) -> dict:
    """All pages of the soil+weather series for [start, end). Returns {"meta": ..., "data": [...]}."""
    params = {"start": _iso(start), "end": _iso(end), "interval": interval, "limit": 10000, "offset": 0}
    if field_id:
        params["field_id"] = field_id
    data, meta = [], {}
    while True:
        page = get("SOIL_WEATHER", params, timeout)
        meta = meta or page["meta"]
        data.extend(page["data"])
        nxt = page["meta"].get("nextOffset")
        if not nxt or not page["data"] or nxt >= page["meta"]["total"]:
            break
        params["offset"] = nxt
    meta = {**meta, "returned": len(data), "fetched_at_utc": datetime.now(UTC).isoformat(),
            "request": {k: v for k, v in params.items() if k != "offset"}}
    return {"meta": meta, "data": data}


def map_timeseries(payload: dict) -> list[dict]:
    """-> obs_long rows (Observation fields). parcel_id = field_uuid (e.g. 'O1.2'); sensor_id = gateway/node."""
    meta = payload["meta"]
    cadence = {"15m": 900, "30m": 1800, "1h": 3600}.get(meta.get("interval", "1h"), 3600)
    srcs = {s["field_id"]: s for s in meta.get("sources", [])}
    rows = []
    for rec in payload["data"]:
        src = srcs.get(rec["field_id"], {})
        pid = src.get("field_uuid") or rec["field_id"]
        ts = datetime.fromisoformat(rec["timestamp"].replace("Z", "+00:00")).astimezone(UTC)
        for key, value in rec["measurements"].items():
            if key not in VARIABLES or value is None:
                continue
            var, unit, dev = VARIABLES[key]
            d = src.get(dev) or {}
            sensor = f"{d.get('device', dev)}/{d.get('node', '?')}"
            rows.append(dict(ts_utc=ts, parcel_id=pid, sensor_id=sensor, variable=var, value=float(value), unit=unit,
                             source_dataset_id=DATASET_ID, uplink_id=None, expected_cadence_s=cadence,
                             is_imputed=False, origin="real", qc_flags=[]))
    return rows


def probe_history(field_id: str, start: str, end: str, interval: str = "1h") -> list[dict]:
    """Fetch one field in calendar-month chunks and keep its soil tension readings."""
    cursor, stop = (datetime.fromisoformat(_iso(value)).astimezone(UTC) for value in (start, end))
    if cursor >= stop:
        raise ValueError("history start must precede end")
    rows = []
    while cursor < stop:
        next_month = datetime(cursor.year + (cursor.month == 12), cursor.month % 12 + 1, 1, tzinfo=UTC)
        boundary = min(stop, next_month)
        payload = fetch_timeseries(cursor.isoformat(), boundary.isoformat(), interval, field_id=field_id)
        rows.extend(row for row in map_timeseries(payload)
                    if row["variable"] == "soil_tension" and cursor <= row["ts_utc"] < boundary)
        cursor = boundary
    return rows


def summarize_probe_history(rows: list[dict], parcel_id: str, end: str) -> dict:
    """Onset = first >=199 kPa reading of the earliest month from which EVERY later month with data is
    >= 90 % pinned (brief dips, e.g. a short irrigation response, don't reset it); share is measured since onset."""
    stop = datetime.fromisoformat(_iso(end)).astimezone(UTC)
    probes = defaultdict(dict)
    for row in rows:
        if row["parcel_id"] == parcel_id and row["variable"] == "soil_tension" and row["ts_utc"] < stop:
            probes[row["sensor_id"]][row["ts_utc"]] = row["value"]
    if not probes:
        raise ValueError(f"No soil tension history for {parcel_id}")
    sensor_id = max(probes, key=lambda sensor: (max(probes[sensor]), sensor))
    readings = sorted(probes[sensor_id].items())
    months: dict[str, list[float]] = defaultdict(list)
    for ts, value in readings:
        months[ts.strftime("%Y-%m")].append(value)
    pinned_ok = {m: sum(v >= 199 for v in vals) / len(vals) >= 0.9 for m, vals in months.items()}
    onset_month = None
    for m in sorted(months, reverse=True):
        if not pinned_ok[m]:
            break
        onset_month = m
    pinned_since = next((ts for ts, v in readings if ts.strftime("%Y-%m") == onset_month and v >= 199), None)
    since = [v for ts, v in readings if pinned_since and ts >= pinned_since]
    irrigations = irrigation_obs(pinned_since.isoformat(), end, {parcel_id}) if pinned_since else []
    return {
        "parcel_id": parcel_id,
        "sensor_id": sensor_id,
        "first_ts": readings[0][0].isoformat(),
        "pinned_since_utc": pinned_since.isoformat() if pinned_since else None,
        "pinned_hours": round((stop - pinned_since).total_seconds() / 3600, 2) if pinned_since else 0,
        "pinned_share": round(sum(v >= 199 for v in since) / len(since), 4) if since else 0.0,
        "readings_since": len(since),
        "irrigations_while_pinned": {
            "count": len(irrigations),
            "total_mm": round(sum(row["value"] for row in irrigations), 1),
        },
    }


def irrigation_obs(start: str, end: str, uids: set[str] | None = None) -> list[dict]:
    """Irrigation events (DS2 irrigation dataset) in [start, end) -> obs rows, variable 'irrigation' (mm).
    Events are dated, not timed: stamped at 06:00 Europe/Athens of the event day."""
    import sys
    from zoneinfo import ZoneInfo

    path = RAW / "irrigation_all.json"
    if not path.exists():
        print(f"WARNING: {path} missing; skipping irrigation observations.", file=sys.stderr)
        return []
    seasons = json.loads(path.read_text())
    t0, t1 = (datetime.fromisoformat(_iso(x).replace("Z", "+00:00")) for x in (start, end))
    rows = []
    for s in seasons:
        uid = s.get("fieldUuid") or s["fieldId"]
        area = (s.get("areaStremma") or 0) / 10
        if (uids and uid not in uids) or not area:
            continue
        for e in s.get("events") or []:
            ts = datetime.fromisoformat(e["date"]).replace(hour=6, tzinfo=ZoneInfo("Europe/Athens")).astimezone(UTC)
            if t0 <= ts < t1 and e.get("volumeM3"):
                rows.append(dict(ts_utc=ts, parcel_id=uid, sensor_id="irrigation-log", variable="irrigation",
                                 value=round(e["volumeM3"] / (area * 10), 1), unit="mm",
                                 source_dataset_id="field-irrigation-v2", uplink_id=None, expected_cadence_s=None,
                                 is_imputed=False, origin="real", qc_flags=[]))
    return rows


def provenance(payload: dict) -> dict:
    m = payload["meta"]
    return {"dataset_id": m.get("datasetId", DATASET_ID), "title": "AgroNIT Thessaly soil & weather time series",
            "ds2_component": COMPONENT, "endpoint_path": ENDPOINT, "fetched_at_utc": m.get("fetched_at_utc"),
            "status": "ok", "interval": m.get("interval"), "aggregation": m.get("aggregation")}


def fetch_fields() -> dict:
    """Per-field crop/area/irrigation summary from the irrigation dataset (latest season per field)."""
    seasons, offset = [], 0
    while True:
        page = get("IRRIGATION", {"limit": 1000, "offset": offset})
        seasons.extend(page["data"])
        offset += len(page["data"])
        if not page["data"] or offset >= page["meta"]["total"]:
            break
    (RAW / "irrigation_all.json").write_text(json.dumps(seasons, ensure_ascii=False))
    latest: dict[str, dict] = {}
    for s in seasons:
        uid = s.get("fieldUuid") or s["fieldId"]
        if uid not in latest or (s["year"], s.get("status") == "complete") > (latest[uid]["year"], latest[uid].get("status") == "complete"):
            latest[uid] = s
    parcels = {}
    for uid, s in latest.items():
        en, el = CROPS.get((s.get("normalizedCrop") or "").lower(), ((s.get("normalizedCrop") or "crop").lower(),
                                                                       (s.get("crop") or "καλλιέργεια").lower()))
        area_ha = round((s.get("areaStremma") or 10.0) / 10, 2)
        ev = [e["volumeM3"] for e in s.get("events") or [] if e.get("volumeM3")]
        dose_mm = round(statistics.median(ev) / (area_ha * 10), 1) if ev and area_ha else None
        p = {"name_en": f"{en.capitalize()} field {uid}", "name_el": f"Αγροτεμάχιο {uid} ({el})",
             "crop_en": en, "crop_el": el, "aliases": sorted({uid.lower(), s["fieldId"], (s.get("crop") or "").lower()} - {""}),
             "area_ha": area_ha, "field_id": s["fieldId"], "season_year": s["year"]}
        if dose_mm and 5 <= dose_mm <= 100:
            p["default_mm"] = dose_mm  # median real irrigation event of the latest season
        try:
            days = (datetime.fromisoformat(s["seasonEnd"]) - datetime.fromisoformat(s["seasonStart"])).days
            total_mm = sum(ev) / (area_ha * 10)
            if ev and days > 0 and 5 <= total_mm / days * 7 <= 100:
                p["baseline_mm"] = round(total_mm / days * 7, 1)  # real seasonal schedule, per 7 days
        except (KeyError, TypeError, ValueError):
            pass
        parcels[uid] = p
    FIELDS_YAML.write_text(
        "# GENERATED by services.ds2_ingest.agronit fields — crops/areas from the DS2 irrigation dataset\n"
        + yaml.safe_dump({"parcels": parcels}, allow_unicode=True, sort_keys=True), encoding="utf-8")
    return parcels


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch")
    f.add_argument("--start", required=True)
    f.add_argument("--end", required=True)
    f.add_argument("--interval", default="1h")
    f.add_argument("--name", default=None)
    h = sub.add_parser("history")
    h.add_argument("--parcel", required=True)
    h.add_argument("--start", required=True)
    h.add_argument("--end", required=True)
    h.add_argument("--interval", default="1h")
    sub.add_parser("fields")
    a = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    if a.cmd == "fields":
        ps = fetch_fields()
        print(f"{len(ps)} fields -> {FIELDS_YAML.relative_to(ROOT)}; crops: {dict(Counter(p['crop_en'] for p in ps.values()).most_common(8))}")
        return 0
    if a.cmd == "history":
        parcels = yaml.safe_load(FIELDS_YAML.read_text())["parcels"]
        if a.parcel not in parcels:
            h.error(f"unknown parcel {a.parcel}")
        rows = probe_history(parcels[a.parcel]["field_id"], a.start, a.end, a.interval)
        summary = summarize_probe_history(rows, a.parcel, a.end)
        output = json.dumps(summary, indent=2)
        (RAW / f"history_{a.parcel}.json").write_text(output + "\n")
        print(output)
        return 0
    from services.ds2_ingest.mapper import write_raw_obs

    payload = fetch_timeseries(a.start, a.end, a.interval)
    name = a.name or f"agronit_{a.start[:10]}_{a.end[:10]}_{a.interval}"
    (RAW / f"{name}.json").write_text(json.dumps(payload))
    rows = map_timeseries(payload)
    rows += irrigation_obs(a.start, a.end, {r["parcel_id"] for r in rows})
    write_raw_obs(rows, RAW / f"{name}.parquet")
    (RAW / f"{name}.provenance.json").write_text(json.dumps(provenance(payload), indent=1))
    print(f"{len(payload['data'])} records, {len(rows)} obs, {len({r['parcel_id'] for r in rows})} fields "
          f"-> data/raw/{name}.parquet")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
