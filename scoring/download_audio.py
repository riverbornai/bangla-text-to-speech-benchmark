#!/usr/bin/env python3
"""Download every audio file listed in a merged manifest from GCS into ./audio.

Reads a JSON Lines manifest (one row per synthesized item), downloads each
<bucket>/<audio_path> to audio/<run_id>/<item_id>.<ext>, and writes a copy of
the manifest with a new "local_audio_path" field to audio.json (JSON Lines).

Rows whose file is not in the bucket get local_audio_path = null.
Files already on disk with the expected size are skipped, so re-running resumes.
Downloads use one `gcloud storage cp` call per source folder, so you need
`gcloud auth login` (or application-default credentials) with read access.

Usage:
    python3 download_audio.py --bucket gs://your-bucket/tts-bench
    python3 download_audio.py --bucket gs://your-bucket/tts-bench --input merged_7_models.json --out-dir audio --output audio.json
"""
import argparse, json, os, subprocess, sys
from collections import defaultdict

here = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("--input", default=os.path.join(here, "merged_7_models.json"))
ap.add_argument("--bucket", required=True, help="e.g. gs://your-bucket/tts-bench")
ap.add_argument("--out-dir", default=os.path.join(here, "audio"))
ap.add_argument("--output", default=os.path.join(here, "audio.json"))
args = ap.parse_args()
bucket = args.bucket.rstrip("/")

with open(args.input, encoding="utf-8") as f:
    rows = [json.loads(l) for l in f if l.strip()]


def local_path(r):
    ext = os.path.splitext(r["audio_path"])[1]
    return os.path.join(args.out_dir, r["run_id"], r["item_id"] + ext)


# Group pending downloads by (source folder, destination folder): one gcloud call each.
pending = defaultdict(list)
for r in rows:
    dst = local_path(r)
    if os.path.exists(dst) and (not r.get("bytes") or os.path.getsize(dst) == r["bytes"]):
        continue
    src_dir = r["audio_path"].rsplit("/", 1)[0]
    pending[(src_dir, os.path.dirname(dst))].append(f"{bucket}/{r['audio_path']}")

total = sum(len(v) for v in pending.values())
print(f"{len(rows)} rows, {len(rows) - total} already downloaded, {total} to fetch")

for (src_dir, dst_dir), urls in pending.items():
    os.makedirs(dst_dir, exist_ok=True)
    print(f"-> {dst_dir}  ({len(urls)} files from {src_dir})")
    # -I reads source URLs from stdin; files land in dst_dir under their basename (<item_id>.<ext>).
    res = subprocess.run(["gcloud", "storage", "cp", "-I", dst_dir + "/"],
                         input="\n".join(urls), text=True)
    if res.returncode != 0:
        print(f"!! gcloud reported errors for {src_dir}; missing files are listed below")

# Verify and write the updated manifest.
missing, out = [], []
for r in rows:
    dst = local_path(r)
    if os.path.exists(dst):
        rel = os.path.relpath(dst, os.path.dirname(os.path.abspath(args.output)))
    else:  # object not in the bucket (e.g. a "skipped_existing" row whose file was never uploaded)
        missing.append(f"{r['run_id']}/{r['item_id']} ({r['status']})")
        rel = None
    out.append({**r, "local_audio_path": rel})

with open(args.output, "w", encoding="utf-8") as f:
    for r in out:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

print(f"wrote {args.output} ({len(out)} rows)")
if missing:
    sys.exit(f"{len(missing)} files not found in the bucket (local_audio_path = null):\n  " + "\n  ".join(missing))
print("all audio files present")
