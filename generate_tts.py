#!/usr/bin/env python3
"""Generate GLaDOS TTS MP3s from database.csv Column C into sound/.

Examples:
  ./generate_tts.py                  # rebuild every spoken line using cached WAVs
  ./generate_tts.py --force          # re-download every spoken line
  ./generate_tts.py 4.mp3 155.mp3    # specific files
  ./generate_tts.py --dry-run        # show plan, download nothing
  ./generate_tts.py --list           # list spoken targets and skip SFX
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import random
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent
CSV_PATH = ROOT / "database.csv"
SOUND = ROOT / "sound"
WORK = ROOT / "_gen"
BASE = "https://glados.c-net.org"
MAX_RETRIES = 8
USER_AGENT = "Mozilla/5.0 e20plus-soundpack/1.0"


def normalize_text(text: str) -> str:
    return (
        text.replace("…", "...")
        .replace("’", "'")
        .replace("‘", "'")
        .replace("“", '"')
        .replace("”", '"')
        .replace("‑", "-")
        .replace("–", "-")
        .replace("—", "-")
        .strip()
    )


def is_placeholder(text: str) -> bool:
    t = text.strip()
    return not t or (t.startswith("[") and t.endswith("]"))


def load_scripts() -> dict[str, str]:
    """filename -> normalized Column C text for spoken (non-SFX) rows."""
    with CSV_PATH.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    out: dict[str, str] = {}
    for row in rows:
        fn = (row.get("filename") or "").strip()
        text = normalize_text(row.get("updated message") or "")
        if not fn or is_placeholder(text):
            continue
        out[fn] = text
    return out


def text_md5(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def curl_get(url: str, out: Path) -> tuple[int, int]:
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "curl", "-sS", "--max-time", "120",
        "-A", USER_AGENT,
        "-o", str(out), "-w", "%{http_code}",
        url,
    ]
    p = subprocess.run(cmd, capture_output=True, text=True)
    code = int(p.stdout.strip() or "0")
    size = out.stat().st_size if out.exists() else 0
    if p.returncode != 0 and code == 0:
        raise RuntimeError(p.stderr.strip() or f"curl exit {p.returncode}")
    return code, size


def download_wav(text: str, wav_path: Path) -> None:
    gen_url = f"{BASE}/generate?text={quote(text)}"
    last_err: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            body = WORK / f"_body_{wav_path.stem}.txt"
            hdr = WORK / f"_hdr_{wav_path.stem}.txt"
            cmd = [
                "curl", "-sS", "--max-time", "120",
                "-A", USER_AGENT,
                "-D", str(hdr), "-o", str(body),
                "-w", "%{http_code}",
                gen_url,
            ]
            p = subprocess.run(cmd, capture_output=True, text=True)
            code = int(p.stdout.strip() or "0")
            headers = hdr.read_text(errors="replace") if hdr.exists() else ""
            raw = body.read_bytes() if body.exists() else b""

            if raw[:4] == b"RIFF" and len(raw) > 1000:
                wav_path.write_bytes(raw)
                return

            loc = None
            for line in headers.splitlines():
                if line.lower().startswith("location:"):
                    loc = line.split(":", 1)[1].strip()
                    break
            m = re.search(r"grab\?id=(\d+)", loc or "") or re.search(
                rb"grab\?id=(\d+)", raw
            )
            if not m:
                raise RuntimeError(f"http={code} no grab id body={raw[:80]!r}")
            grab_id = m.group(1).decode() if isinstance(m.group(1), bytes) else m.group(1)
            grab_url = f"{BASE}/grab?id={grab_id}"
            code2, size = curl_get(grab_url, wav_path)
            if wav_path.read_bytes()[:4] != b"RIFF" or size < 1000:
                raise RuntimeError(f"grab http={code2} size={size} not a wav")
            return
        except Exception as e:
            last_err = e
            print(f"  retry {attempt}/{MAX_RETRIES}: {e}", flush=True)
            if attempt >= MAX_RETRIES:
                raise
            time.sleep(min(15.0, 1.2**attempt) + random.random() * 0.3)
    raise last_err  # type: ignore[misc]


def encode_mp3(wav_path: Path, mp3_path: Path) -> None:
    mp3_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-i", str(wav_path),
        "-filter:a", "volume=8dB,alimiter=limit=0.95",
        "-ar", "48000", "-ac", "1", "-b:a", "64k",
        "-codec:a", "libmp3lame",
        str(mp3_path),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Generate GLaDOS TTS MP3s from database.csv into sound/.",
    )
    p.add_argument(
        "files",
        nargs="*",
        help="Optional filenames (e.g. 4.mp3). Default: all spoken rows.",
    )
    p.add_argument(
        "--force",
        action="store_true",
        help="Re-download WAVs instead of using the cache.",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the plan without calling the TTS API or ffmpeg.",
    )
    p.add_argument(
        "--list",
        action="store_true",
        help="List spoken targets (and note SFX skips), then exit.",
    )
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    if not CSV_PATH.exists():
        print(f"missing {CSV_PATH}", file=sys.stderr)
        return 1

    scripts = load_scripts()

    if args.list:
        with CSV_PATH.open(newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                fn = (row.get("filename") or "").strip()
                raw = (row.get("updated message") or "").strip()
                if is_placeholder(raw):
                    print(f"SFX  {fn}  {raw or '(empty)'}")
                else:
                    print(f"TTS  {fn}  {normalize_text(raw)}")
        return 0

    if args.files:
        wanted: dict[str, str] = {}
        for raw_fn in args.files:
            fn = raw_fn if raw_fn.endswith(".mp3") else f"{raw_fn}.mp3"
            if fn not in scripts:
                print(f"skip {fn}: not a spoken Column C row (SFX or unknown)", flush=True)
                continue
            wanted[fn] = scripts[fn]
        scripts = wanted

    # Group identical lines so we only hit the API once per text.
    by_text: dict[str, list[str]] = {}
    for fn, text in scripts.items():
        by_text.setdefault(text, []).append(fn)

    print(
        f"targets={sum(len(fns) for fns in by_text.values())} "
        f"unique={len(by_text)}",
        flush=True,
    )
    if args.dry_run:
        for text, fns in by_text.items():
            print(f"WOULD {','.join(fns)}", flush=True)
            print(f"  text={text!r}", flush=True)
        return 0

    WORK.mkdir(parents=True, exist_ok=True)
    SOUND.mkdir(parents=True, exist_ok=True)

    ok = err = 0
    for text, fns in by_text.items():
        md5 = text_md5(text)
        wav = WORK / f"{md5}.wav"
        try:
            print(f"BUILD {','.join(fns)} ...", flush=True)
            print(f"  text={text!r}", flush=True)
            if args.force and wav.exists():
                wav.unlink()
            if not wav.exists() or wav.stat().st_size < 1000:
                download_wav(text, wav)
                (WORK / f"{md5}.txt").write_text(text + "\n", encoding="utf-8")
            for fn in fns:
                encode_mp3(wav, SOUND / fn)
                print(f"  wrote {SOUND / fn} ({(SOUND / fn).stat().st_size} bytes)", flush=True)
            ok += len(fns)
            print(f"OK {','.join(fns)}", flush=True)
        except Exception as e:
            err += len(fns)
            print(f"FAIL {','.join(fns)}: {e}", flush=True)

    print(f"DONE ok={ok} err={err}", flush=True)
    return 0 if err == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
