"""Build data/snapshots/latest/{bundle_state.json, obs_long.parquet}.

  uv run python -m services.preprocess.build_bundle                       # seeded synthetic feed
  uv run python -m services.preprocess.build_bundle --input data/raw/obs_real.parquet \
      --provenance data/raw/provenance.json                                # real DS2 feed (mapped by ds2_ingest)
"""

from __future__ import annotations

import argparse
import json
from datetime import timedelta
from pathlib import Path

from contracts.models import ProofStats, Provenance
from services.preprocess import qc as qcmod
from services.preprocess import store, synth
from services.preprocess.bundle import build_bundle, load_config

ROOT = Path(__file__).resolve().parents[2]

# seeded truth for the synthetic feed: (parcel, sensor, flag)
SEEDED = {("P1", "WM-3", "STUCK"), ("P2", "WM-1", "SPIKE"), ("P3", "WM-1", "OUTAGE")}


def synthetic_proof(res: qcmod.QCResult, seed: int) -> ProofStats:
    found = {(e.parcel_id, e.sensor_id, e.flag) for e in res.events if e.flag != "GAP_SHORT"}
    tp, fp = len(found & SEEDED), len(found - SEEDED)
    return ProofStats(regression=f"{tp}/{len(SEEDED)} seeded faults caught, {fp} false events "
                                 f"(synthetic seed {seed}, not held-out)",
                      clean_false_events="not assessed")


def load_provenance(path: Path | None, rows: list[dict]) -> list[Provenance] | None:
    if not rows or not path or not path.exists():
        return None
    items = json.loads(path.read_text())
    items = items if isinstance(items, list) else [items]
    t0, t1 = min(r["ts_utc"] for r in rows), max(r["ts_utc"] for r in rows)
    out = []
    for it in items:
        called = (bool(it.get("endpoint_path") and it.get("fetched_at_utc"))
                  and it.get("status") in (200, "ok"))
        out.append(Provenance(
            source_dataset_id=it.get("dataset_id") or it.get("source_dataset_id") or rows[0]["source_dataset_id"],
            title=it.get("title") or "DS2 Greece pilot feed",
            ds2_component=it.get("ds2_component"), endpoint_path=it.get("endpoint_path"),
            fetched_at_utc=it.get("fetched_at_utc"), window_start_utc=t0, window_end_utc=t1,
            origin="real", badge="DS2-LIVE" if called else "DS2-PATTERN"))
    return out


def main(argv: list[str] | None = None) -> Path:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, nargs="+", help="mapped obs parquet (Observation columns); default: synthetic")
    ap.add_argument("--provenance", type=Path)
    ap.add_argument("--history", type=Path, action="extend", nargs="+", help="probe history summary files")
    ap.add_argument("--out", type=Path, default=ROOT / "data" / "snapshots" / "latest")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--hero", help="force hero parcel id (story lock)")
    ap.add_argument("--config", type=Path, help="extra parcels yaml (e.g. services/preprocess/parcels_agronit.yaml)")
    ap.add_argument("--parcels", help="comma-separated parcel ids to keep (one per physical probe for the demo)")
    ap.add_argument("--days", type=float, help="keep only the last N days before the demo clock")
    a = ap.parse_args(argv)

    raw = [r for f in a.input for r in store.load_parquet(f)] if a.input else synth.generate(a.seed)
    if a.parcels:
        keep = set(a.parcels.split(","))
        raw = [r for r in raw if r["parcel_id"] in keep]
    rows = store.dedupe(raw)
    if a.days:
        end = max(r["ts_utc"] for r in rows)
        rows = [r for r in rows if r["ts_utc"] > end - timedelta(days=a.days)]
    res = qcmod.run_qc(rows)
    bundle = build_bundle(
        res, data_source="snapshot",
        provenance=load_provenance(a.provenance, rows) if a.input else None,
        proof=None if a.input else synthetic_proof(res, a.seed),
        audio_dir=a.out / "audio", hero=a.hero, cfg=load_config(extra=a.config),
        history=[json.loads(path.read_text()) for path in a.history] if a.history else None,
    )
    a.out.mkdir(parents=True, exist_ok=True)
    con = store.connect(":memory:")
    store.write_table(con, res.rows)
    store.export_parquet(con, a.out / "obs_long.parquet")
    out = a.out / "bundle_state.json"
    out.write_text(bundle.model_dump_json(indent=1), encoding="utf-8")

    m = bundle.manifest
    print(f"wrote {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out} ({out.stat().st_size // 1024} KB), "
          f"{len(res.rows)} obs, demo clock {m.demo_clock_utc:%Y-%m-%d %H:%M}Z, hero {m.hero_parcel_id} ({m.hero_narrative})")
    for p in bundle.parcels:
        sc = p.scorecards[0] if p.scorecards else None
        print(f"  #{p.card.urgency_rank} {p.parcel_id} {p.card.verdict:<12} raw={p.verdict_pair.raw:<12} "
              f"grade={sc.grade if sc else '-'}({sc.score if sc else '-'}) {p.card.headline_en}")
    print(f"  proof: {bundle.proof_stats.regression}")
    return out


if __name__ == "__main__":
    main()
