"""Seeded synthetic Watermark + BME280 telemetry with known faults (origin="synthetic").

Used until a real DS2 feed is mapped, and as the regression input for tests. Faults seeded:
  P1 WM-3  STUCK     last 31 h flat while uplinks keep arriving (hero fault)
  P2 WM-1  SPIKE     one 150 kPa reading; a 1.5 h LoRa gap; one conflicting duplicate
  P3 WM-1  OUTAGE    20 h forward-filled rows with no uplink (ThingsBoard trap, NOT stuck)
  P3 WM-1  OUT_OF_RANGE  one 255 kPa reading (circuit fault)
"""

from __future__ import annotations

import math
import random
from datetime import datetime, timedelta, timezone

UTC = timezone.utc
DEMO_END = datetime(2026, 7, 15, 9, 0, tzinfo=UTC)
CADENCE_S = 900
DAYS = 14
DATASET = "agronit-thessaly-synthetic-v1"

# parcel -> (probe, drying kPa/h, irrigation offsets in hours before end)
SOIL = {
    "P1": ("WM-3", 0.42, [300, 200, 130]),
    "P2": ("WM-1", 0.53, [290, 190, 105]),
    "P3": ("WM-1", 0.40, [280, 160, 52]),
}


def _row(ts, pid, sid, var, value, unit, uplink, imputed=False):
    return dict(ts_utc=ts, parcel_id=pid, sensor_id=sid, variable=var, value=value, unit=unit,
                source_dataset_id=DATASET, uplink_id=uplink, expected_cadence_s=CADENCE_S,
                is_imputed=imputed, origin="synthetic", qc_flags=[])


def generate(seed: int = 42, end: datetime = DEMO_END) -> list[dict]:
    rng = random.Random(seed)
    start = end - timedelta(days=DAYS)
    n = DAYS * 24 * 3600 // CADENCE_S + 1
    rows: list[dict] = []
    for pid, (probe, rate, irrigations) in SOIL.items():
        irr_ts = sorted(end - timedelta(hours=h) for h in irrigations)
        kpa, up, stuck_val = 35.0, 0, None
        for i in range(n):
            ts = start + timedelta(seconds=i * CADENCE_S)
            hours_left = (end - ts).total_seconds() / 3600
            local_h = (ts.hour + 3) % 24  # EEST, only for the diurnal shape
            if irr_ts and ts >= irr_ts[0]:
                kpa = 11.0 + rng.uniform(0, 2)
                irr_ts.pop(0)
            day = max(0.0, math.sin((local_h - 6) / 14 * math.pi)) if 6 <= local_h <= 20 else 0.0
            kpa = min(200.0, kpa + rate * CADENCE_S / 3600 * (0.4 + 1.4 * day))
            value = round(kpa + rng.gauss(0, 0.25), 1)
            # air: BME280
            t = 24 + 9 * math.sin((local_h - 9) / 24 * 2 * math.pi) + rng.gauss(0, 0.3)
            rh = max(15.0, min(99.0, 75 - 1.6 * (t - 18) + rng.gauss(0, 1.5)))

            lost = rng.random() < 0.03  # LoRa packet loss -> no row at all
            fill = False
            if pid == "P1" and hours_left <= 31:  # STUCK: radio fine, reading frozen
                stuck_val = stuck_val if stuck_val is not None else value
                value, lost = stuck_val, rng.random() < 0.04
            if pid == "P2" and 70 <= hours_left < 71.5:  # short LoRa gap
                lost = True
            if pid == "P3" and 96 <= hours_left < 116:  # OUTAGE: ThingsBoard forward-fill, no uplink
                fill, lost = True, False
            if lost:
                continue
            if fill:
                prev = next(r for r in reversed(rows) if r["sensor_id"] == probe and r["parcel_id"] == pid)
                rows.append(_row(ts, pid, probe, "soil_tension", prev["value"], "kPa", None))
            else:
                up += 1
                if pid == "P2" and abs(hours_left - 72) < 1e-6:
                    value = 150.0  # SPIKE
                if pid == "P3" and abs(hours_left - 30) < 1e-6:
                    value = 255.0  # circuit fault
                rows.append(_row(ts, pid, probe, "soil_tension", value, "kPa", f"{pid}-{probe}-{up}"))
            bme = f"BME-{pid[1:]}"
            rows.append(_row(ts, pid, bme, "air_temp", round(t, 1), "degC", f"{pid}-{bme}-{i}"))
            rows.append(_row(ts, pid, bme, "rh", round(rh, 1), "pct", f"{pid}-{bme}-{i}"))
    # one conflicting duplicate (same key, different value)
    target = end - timedelta(hours=50)
    dup = min((r for r in rows if r["parcel_id"] == "P2" and r["variable"] == "soil_tension" and r["uplink_id"]),
              key=lambda r: abs(r["ts_utc"] - target))
    rows.append({**dup, "value": dup["value"] + 9.0, "uplink_id": dup["uplink_id"] + "-dup"})
    return rows
