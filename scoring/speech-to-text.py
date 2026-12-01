#!/usr/bin/env python3
"""Transcribe every local benchmark clip with Sarvam Saaras v4 speech-to-text.

Reads audio.json (JSON Lines, one row per clip, from download_audio.py), sends each
row's local_audio_path to POST https://api.sarvam.ai/speech-to-text with
model=saaras:v4 and language_code=bn-IN, and writes every row plus a new
"speech_to_text" field to audio_stt_saaras_v4.json (JSON Lines).

- Rows with no local audio, or whose request fails, get speech_to_text = null and a
  "speech_to_text_error" field explaining why. Re-running retries only those rows.
- The REST endpoint is meant for clips under 30 s. Longer clips are split with ffmpeg
  into --max-seconds pieces, each piece is transcribed, and the texts are joined.
- Needs SARVAM_API_KEY in .env or the environment, plus ffmpeg/ffprobe on PATH.
- Requests are spaced --delay seconds apart across all workers; a 429 pauses
  every worker with a growing back-off (or the server's Retry-After).
- Logs status code, latency and request id only (never headers or the key).

Usage:
    python3 speech-to-text.py --dry-run          # plan only, no API calls
    python3 speech-to-text.py --limit 5          # try a few rows first
    python3 speech-to-text.py                    # everything (resumes if output exists)
"""
import argparse, json, os, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
from dotenv import load_dotenv

here = os.path.dirname(os.path.abspath(__file__))
API_URL = "https://api.sarvam.ai/speech-to-text"

ap = argparse.ArgumentParser()
ap.add_argument("--input", default=os.path.join(here, "audio.json"))
ap.add_argument("--output", default=os.path.join(here, "audio_stt_saaras_v4.json"))
ap.add_argument("--model", default="saaras:v4")
ap.add_argument("--language", default="bn-IN", help="BCP-47 code; 'unknown' = auto-detect")
ap.add_argument("--workers", type=int, default=2, help="parallel requests")
ap.add_argument("--delay", type=float, default=1.0,
                help="minimum seconds between any two API requests (all workers share it)")
ap.add_argument("--retries", type=int, default=6, help="attempts per request on 429/5xx/network errors")
ap.add_argument("--max-seconds", type=float, default=29.0, help="split clips longer than this")
ap.add_argument("--limit", type=int, default=None, help="only process the first N pending rows")
ap.add_argument("--dry-run", action="store_true", help="show what would be sent, call nothing")
args = ap.parse_args()
sys.stdout.reconfigure(line_buffering=True)  # show progress live even when piped to a file


def key(r):
    return (r["run_id"], r["item_id"])


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


def split(path, tmpdir):
    """Cut a long clip into --max-seconds pieces (16 kHz mono WAV, what the API prefers)."""
    pattern = os.path.join(tmpdir, "part_%03d.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-ac", "1", "-ar", "16000",
                    "-f", "segment", "-segment_time", str(args.max_seconds), pattern], check=True)
    return sorted(os.path.join(tmpdir, f) for f in os.listdir(tmpdir) if f.startswith("part_"))


# The API rejects uploads without a content type ("Invalid file type: None").
CONTENT_TYPES = {".wav": "audio/wav", ".mp3": "audio/mpeg", ".flac": "audio/flac", ".ogg": "audio/ogg",
                 ".opus": "audio/opus", ".m4a": "audio/x-m4a", ".aac": "audio/aac", ".webm": "audio/webm"}


def content_type(path):
    return CONTENT_TYPES.get(os.path.splitext(path)[1].lower(), "application/octet-stream")


# Shared throttle: requests from all workers are spaced at least --delay seconds apart,
# and a 429 pauses every worker (not just the one that got it) until the cooldown ends.
throttle_lock = threading.Lock()
next_request_at = 0.0


def wait_turn():
    global next_request_at
    with throttle_lock:
        now = time.monotonic()
        start = max(now, next_request_at)
        next_request_at = start + args.delay
    time.sleep(max(0.0, start - now))


def cool_down(seconds):
    global next_request_at
    with throttle_lock:
        next_request_at = max(next_request_at, time.monotonic() + seconds)


def transcribe_file(path, api_key, label):
    """One API call with retries on rate limits, server errors and network errors."""
    for attempt in range(1, args.retries + 1):
        wait_turn()
        t0 = time.time()
        try:
            with open(path, "rb") as f:
                resp = requests.post(API_URL, headers={"api-subscription-key": api_key},
                                     files={"file": (os.path.basename(path), f, content_type(path))},
                                     data={"model": args.model, "language_code": args.language},
                                     timeout=180)
        except requests.RequestException as e:
            err = f"network error: {type(e).__name__}"
            status, req_id, retry_after = None, None, None
        else:
            retry_after = resp.headers.get("Retry-After")
            status = resp.status_code
            try:
                body = resp.json()
            except ValueError:
                body = {}
            req_id = body.get("request_id") or (body.get("error") or {}).get("request_id")
            if status == 200:
                print(f"  {label}: 200 {time.time() - t0:.1f}s req={req_id}")
                return body.get("transcript") or ""
            err = f"HTTP {status}: {(body.get('error') or {}).get('message', 'no message')}"
        print(f"  {label}: {err} {time.time() - t0:.1f}s req={req_id} (attempt {attempt})")
        if status is not None and status not in (429, 500, 502, 503, 504):
            break  # client error, retrying will not help
        if attempt == args.retries:
            break
        # Back off 5, 10, 20, 40, 60 s ... unless the server says how long to wait.
        try:
            wait = float(retry_after)
        except (TypeError, ValueError):
            wait = min(60.0, 5.0 * 2 ** (attempt - 1))
        if status == 429:
            cool_down(wait)  # slow everyone down, then this request waits its turn again
        else:
            time.sleep(wait)
    raise RuntimeError(err)


def transcribe_row(r, api_key):
    path = os.path.join(here, r["local_audio_path"])
    label = f"{r['run_id']}/{r['item_id']}"
    if duration(path) <= args.max_seconds:
        return transcribe_file(path, api_key, label)
    with tempfile.TemporaryDirectory() as tmp:
        parts = split(path, tmp)
        texts = [transcribe_file(p, api_key, f"{label} part {i + 1}/{len(parts)}") for i, p in enumerate(parts)]
    return " ".join(t.strip() for t in texts if t.strip())


# --- load input and any previous output (resume) ---------------------------------
with open(args.input, encoding="utf-8") as f:
    rows = [json.loads(l) for l in f if l.strip()]

done = {}
if os.path.exists(args.output):
    with open(args.output, encoding="utf-8") as f:
        for l in f:
            if l.strip():
                r = json.loads(l)
                if r.get("speech_to_text") is not None:
                    done[key(r)] = r["speech_to_text"]

results = {}  # key -> (speech_to_text, error)
pending = []
for r in rows:
    if key(r) in done:
        results[key(r)] = (done[key(r)], None)
    elif not r.get("local_audio_path"):
        results[key(r)] = (None, "no local audio file")
    else:
        pending.append(r)
if args.limit is not None:
    pending = pending[:args.limit]

long_clips = [r for r in pending if duration(os.path.join(here, r["local_audio_path"])) > args.max_seconds]
print(f"{len(rows)} rows: {len(done)} already transcribed, {len(pending)} to send "
      f"({len(long_clips)} longer than {args.max_seconds:g}s will be split), model={args.model}, language={args.language}")
if args.dry_run:
    for r in long_clips:
        print(f"  split: {r['local_audio_path']} ({duration(os.path.join(here, r['local_audio_path'])):.1f}s)")
    sys.exit(0)

load_dotenv(os.path.join(here, ".env"))  # real env vars take precedence
api_key = os.environ.get("SARVAM_API_KEY")
if not api_key:
    sys.exit("SARVAM_API_KEY is not set (put it in .env or export it)")


# --- run, checkpointing the output file as we go ----------------------------------
lock = threading.Lock()


def write_output():
    tmp = args.output + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for r in rows:
            text, err = results.get(key(r), (None, "not processed yet"))
            row = {**r, "speech_to_text": text}
            if err:
                row["speech_to_text_error"] = err
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    os.replace(tmp, args.output)


with ThreadPoolExecutor(max_workers=args.workers) as pool:
    futures = {pool.submit(transcribe_row, r, api_key): r for r in pending}
    for n, fut in enumerate(as_completed(futures), 1):
        r = futures[fut]
        try:
            res = (fut.result(), None)
        except Exception as e:  # keep going; the row is retried on the next run
            res = (None, str(e))
        with lock:
            results[key(r)] = res
            if n % 20 == 0 or n == len(futures):
                write_output()
                print(f"[{n}/{len(futures)}] checkpoint written")

write_output()
status = {key(r): results.get(key(r), (None, "not processed yet")) for r in rows}
failed = [k for k, (t, e) in status.items() if t is None]
print(f"wrote {args.output}: {len(rows) - len(failed)} transcribed, {len(failed)} without transcript")
errors = [(k, e) for k, (t, e) in status.items() if t is None and e != "not processed yet"]
for (run_id, item_id), err in errors[:20]:
    print(f"  {run_id}/{item_id}: {err}")
if len(failed) > len(errors):
    print(f"  {len(failed) - len(errors)} rows not processed yet (re-run without --limit)")
