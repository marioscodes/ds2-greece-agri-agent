"""Rank sensors by fault evidence to pick the hero for the 13:30 story lock (output < 2 KB).

  uv run python scripts/hunt_faults.py                         # current snapshot obs_long.parquet
  uv run python scripts/hunt_faults.py data/raw/*.parquet      # freshly mapped real feed(s)
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from services.preprocess import qc, store  # noqa: E402
from services.preprocess.bundle import FAULTS, demo_clock, score_sensor  # noqa: E402

ATH = ZoneInfo("Europe/Athens")


def main(paths: list[str]) -> None:
    files = [Path(p) for p in paths] or [ROOT / "data" / "snapshots" / "latest" / "obs_long.parquet"]
    rows = store.dedupe([{**r, "qc_flags": []} for f in files for r in store.load_parquet(f)])
    res = qc.run_qc(rows)
    clock = demo_clock(rows)
    groups: dict[tuple, list[dict]] = {}
    for r in rows:
        groups.setdefault((r["parcel_id"], r["sensor_id"], r["variable"]), []).append(r)

    origin = Counter(r["origin"] for r in rows).most_common(1)[0][0]
    print(f"{len(rows)} obs, {len(groups)} series, origin={origin}, demo clock {clock.astimezone(ATH):%a %d %b %Y %H:%M} "
          f"Athens, uplink test {'ON' if res.uplink_test_available else 'OFF (no uplink IDs: flat runs cannot be told from outages)'}")
    ranked = []
    for key, series in groups.items():
        s = score_sensor(sorted(series, key=lambda r: r["ts_utc"]), res.events, clock)
        ranked.append((s.card.score, key, s))
    ranked.sort(key=lambda x: x[0])
    print("score grade parcel/sensor/variable        top_issue   events")
    for score, (pid, sid, var), s in ranked[:12]:
        ev = "; ".join(f"{e.flag} {e.hours:g}h @{e.start.astimezone(ATH):%d/%m %H:%M}" for e in s.events[:3]) or "-"
        print(f"{score:>5} {s.card.grade:^5} {f'{pid}/{sid}/{var}'[:33]:<33} {str(s.card.top_issue or '-'):<11} {ev}"[:200])

    soil = [x for x in ranked if x[1][2] in ("soil_tension", "soil_moisture")]
    live_fault = [x for x in soil if x[2].latest and {"STUCK", "OUTAGE", "OUT_OF_RANGE"} & set(x[2].latest["qc_flags"])]
    any_fault = [x for x in soil if any(e.flag in FAULTS for e in x[2].events)]
    if live_fault:
        pid = live_fault[0][1][0]
        print(f"\nSUGGEST hero={pid} narrative=fault (fault active at demo clock -> CHECK_SENSOR, raw verdict differs)")
    elif any_fault:
        pid = any_fault[0][1][0]
        print(f"\nSUGGEST hero={pid} narrative=fault (historic fault caught; current verdict trusts probe again)")
    elif soil:
        pid = soil[-1][1][0]
        print(f"\nSUGGEST hero={pid} narrative=trust_certificate (no soil-probe faults found)")
    print("lock with: uv run python -m services.preprocess.build_bundle --input <files> --hero <id>")


if __name__ == "__main__":
    main(sys.argv[1:])
