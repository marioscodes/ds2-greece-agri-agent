"""Synthesize spoken farmer brief MP3s + sidecars from data/snapshots/latest/bundle_state.json.

Usage:
    uv run --with edge-tts python scripts/make_audio.py
    uv run --with edge-tts python scripts/make_audio.py --parcels P1 P2 --force
    uv run python scripts/make_audio.py --engine espeak-ng
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BUNDLE = ROOT / "data" / "snapshots" / "latest" / "bundle_state.json"
DEFAULT_OUT_DIR = ROOT / "data" / "snapshots" / "latest" / "audio"

EDGE_VOICES = {
    "el": ["el-GR-NestorasNeural", "el-GR-AthinaNeural", "en-US-AvaMultilingualNeural"],
    "en": ["en-US-JennyNeural", "en-US-AvaMultilingualNeural", "en-US-AriaNeural"],
}
ESPEAK_VOICES = {
    "el": "el",
    "en": "en-us",
}

LOUDNORM_TARGET = "I=-16:TP=-1.5:LRA=11"
BITRATE = "80k"
SAMPLE_RATE = "44100"


def _parse_parcels_arg(raw: list[str] | None) -> list[str] | None:
    if not raw:
        return None
    out: list[str] = []
    for item in raw:
        for part in item.split(","):
            p = part.strip()
            if p and p not in out:
                out.append(p)
    return out or None


def select_parcels(bundle: dict, requested: list[str] | None) -> list[dict]:
    parcels = sorted(bundle["parcels"], key=lambda p: p["card"]["urgency_rank"])
    by_id = {p["parcel_id"]: p for p in parcels}
    if requested:
        missing = [pid for pid in requested if pid not in by_id]
        if missing:
            raise SystemExit(f"Unknown parcel_id(s): {', '.join(missing)}. Available: {', '.join(by_id)}")
        return [by_id[pid] for pid in requested]

    hero_id = bundle["manifest"]["hero_parcel_id"]
    chosen: list[dict] = []
    if hero_id in by_id:
        chosen.append(by_id[hero_id])
    for p in parcels:
        if p["parcel_id"] != hero_id:
            chosen.append(p)
            break
    return chosen


def ffprobe_info(path: Path) -> dict[str, float | int]:
    proc = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration,bit_rate,size",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    fmt = json.loads(proc.stdout)["format"]
    return {
        "duration_s": round(float(fmt["duration"]), 2),
        "bit_rate": int(fmt.get("bit_rate", 0)),
        "size": int(fmt.get("size", path.stat().st_size)),
    }


def _extract_loudnorm_stats(stderr: str) -> dict[str, str] | None:
    matches = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", stderr, flags=re.DOTALL)
    if not matches:
        return None
    try:
        stats = json.loads(matches[-1])
    except json.JSONDecodeError:
        return None
    keys = ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")
    for k in keys:
        val = str(stats.get(k, "")).lower()
        if not val or "inf" in val or "nan" in val:
            return None
    return {k: str(stats[k]) for k in keys}


def normalize_to_mp3(src_audio: Path, dst_mp3: Path) -> None:
    # Pass 1: measure loudness for linear two-pass normalization on short speech clips
    p1 = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-i",
            str(src_audio),
            "-af",
            f"loudnorm={LOUDNORM_TARGET}:print_format=json",
            "-f",
            "null",
            "-",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    stats = _extract_loudnorm_stats(p1.stderr)
    if stats:
        af = (
            f"loudnorm={LOUDNORM_TARGET}"
            f":measured_I={stats['input_i']}"
            f":measured_TP={stats['input_tp']}"
            f":measured_LRA={stats['input_lra']}"
            f":measured_thresh={stats['input_thresh']}"
            f":offset={stats['target_offset']}"
            ":linear=true"
        )
    else:
        af = f"loudnorm={LOUDNORM_TARGET}"

    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(src_audio),
            "-af",
            af,
            "-ac",
            "1",
            "-ar",
            SAMPLE_RATE,
            "-c:a",
            "libmp3lame",
            "-b:a",
            BITRATE,
            str(dst_mp3),
        ],
        check=True,
    )


async def _synth_edge_tts_async(text: str, voice: str, rate: str, dst: Path) -> None:
    import edge_tts  # type: ignore[import-not-found]

    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await comm.save(str(dst))


def synth_edge_tts(text: str, voice: str, rate: str, dst: Path) -> None:
    asyncio.run(_synth_edge_tts_async(text, voice, rate, dst))


def synth_espeak_ng(text: str, voice: str, dst_wav: Path, speed_wpm: int = 145) -> None:
    exe = shutil.which("espeak-ng") or "/usr/sbin/espeak-ng"
    if not Path(exe).exists():
        raise RuntimeError("espeak-ng binary not found")
    subprocess.run(
        [exe, "-v", voice, "-b", "1", "-s", str(speed_wpm), "--stdin", "-w", str(dst_wav)],
        input=text.encode("utf-8"),
        check=True,
        capture_output=True,
    )


def synthesize_clip(
    text: str,
    locale: str,
    mp3_path: Path,
    sidecar_path: Path,
    *,
    engine_pref: str,
    edge_voices: list[str],
    espeak_voice: str,
    rate: str,
) -> tuple[str, str, dict[str, float | int]]:
    with tempfile.TemporaryDirectory(prefix="make_audio_") as tmp:
        tmp_dir = Path(tmp)
        raw_audio: Path | None = None
        used_engine = ""
        used_voice = ""

        if engine_pref in ("auto", "edge-tts"):
            last_exc: Exception | None = None
            for voice in edge_voices:
                cand = tmp_dir / f"raw_edge_{voice}.mp3"
                try:
                    synth_edge_tts(text, voice, rate, cand)
                    if cand.exists() and cand.stat().st_size > 0:
                        raw_audio = cand
                        used_engine = "edge-tts"
                        used_voice = voice
                        break
                except Exception as exc:
                    last_exc = exc
                    print(f"  [warn] edge-tts voice {voice} failed ({type(exc).__name__}); trying next", file=sys.stderr)
            if raw_audio is None:
                if engine_pref == "edge-tts":
                    assert last_exc is not None
                    raise last_exc
                print(f"  [warn] all edge-tts voices failed for {locale}; falling back to espeak-ng", file=sys.stderr)

        if raw_audio is None:
            cand = tmp_dir / "raw_espeak.wav"
            synth_espeak_ng(text, espeak_voice, cand)
            raw_audio = cand
            used_engine = "espeak-ng"
            used_voice = espeak_voice

        tmp_mp3 = tmp_dir / mp3_path.name
        normalize_to_mp3(raw_audio, tmp_mp3)
        info = ffprobe_info(tmp_mp3)

        mp3_path.parent.mkdir(parents=True, exist_ok=True)
        staged_mp3 = mp3_path.with_suffix(".mp3.tmp")
        shutil.copyfile(tmp_mp3, staged_mp3)
        os.replace(staged_mp3, mp3_path)

        sidecar = {
            "duration_s": info["duration_s"],
            "text": text,
            "engine": used_engine,
            "voice": used_voice,
        }
        staged_json = sidecar_path.with_suffix(".json.tmp")
        staged_json.write_text(json.dumps(sidecar, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(staged_json, sidecar_path)

        return used_engine, used_voice, info


def is_up_to_date(mp3_path: Path, sidecar_path: Path, text: str) -> dict | None:
    if not (mp3_path.exists() and sidecar_path.exists()):
        return None
    try:
        side = json.loads(sidecar_path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return None
    if side.get("text") == text:
        return side
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Synthesize spoken farmer brief MP3s + sidecars.")
    ap.add_argument("--bundle", type=Path, default=DEFAULT_BUNDLE, help="Path to bundle_state.json")
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="Output directory for MP3s and JSON sidecars")
    ap.add_argument("--parcels", nargs="+", help="Parcel IDs to synthesize (default: hero + next by urgency_rank)")
    ap.add_argument("--locales", nargs="+", default=["el", "en"], choices=["el", "en"], help="Locales to synthesize")
    ap.add_argument("--engine", choices=["auto", "edge-tts", "espeak-ng"], default="auto")
    ap.add_argument("--voice-el", default=EDGE_VOICES["el"][0], help="Primary edge-tts Greek voice")
    ap.add_argument("--voice-en", default=EDGE_VOICES["en"][0], help="Primary edge-tts English voice")
    ap.add_argument("--rate", default="+0%", help="edge-tts speaking rate (e.g. +0%%, -5%%)")
    ap.add_argument("--force", action="store_true", help="Regenerate even if sidecar text matches and MP3 exists")
    args = ap.parse_args(argv)

    bundle = json.loads(args.bundle.read_text(encoding="utf-8"))
    parcels = select_parcels(bundle, _parse_parcels_arg(args.parcels))
    edge_voice_lists = {
        "el": list(dict.fromkeys([args.voice_el, *EDGE_VOICES["el"]])),
        "en": list(dict.fromkeys([args.voice_en, *EDGE_VOICES["en"]])),
    }

    rows: list[tuple[str, str, str, str, float, float, int]] = []
    for parcel in parcels:
        pid = parcel["parcel_id"]
        card = parcel["card"]
        for loc in args.locales:
            text: str = card[f"spoken_brief_{loc}"]
            mp3_path = args.out_dir / f"{pid}_{loc}.mp3"
            sidecar_path = args.out_dir / f"{pid}_{loc}.json"

            existing = None if args.force else is_up_to_date(mp3_path, sidecar_path, text)
            if existing is not None:
                info = ffprobe_info(mp3_path)
                rows.append((
                    f"{pid}_{loc}.mp3",
                    "skip",
                    str(existing.get("engine", "?")),
                    str(existing.get("voice", "?")),
                    float(info["duration_s"]),
                    info["bit_rate"] / 1000.0,
                    int(info["size"]),
                ))
                continue

            engine, voice, info = synthesize_clip(
                text,
                loc,
                mp3_path,
                sidecar_path,
                engine_pref=args.engine,
                edge_voices=edge_voice_lists[loc],
                espeak_voice=ESPEAK_VOICES[loc],
                rate=args.rate,
            )
            rows.append((
                f"{pid}_{loc}.mp3",
                "gen",
                engine,
                voice,
                float(info["duration_s"]),
                info["bit_rate"] / 1000.0,
                int(info["size"]),
            ))

    print(f"Audio clips ({args.out_dir}):")
    for name, status, engine, voice, dur, kbps, size in rows:
        print(f"  [{status:4}] {name:<12} engine={engine:<9} voice={voice:<22} dur={dur:4.2f}s  bitrate={kbps:4.1f} kbps  size={size:,} B")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
