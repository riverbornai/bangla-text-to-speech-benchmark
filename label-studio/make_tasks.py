#!/usr/bin/env python3
"""Build Label Studio tasks.json for a blind 7-way TTS comparison.

Reads every *_batch_manifest.jsonl in this folder (one per TTS model),
shuffles the model order independently for each sentence, and writes
tasks.json (or --name) plus labeling_config.xml (stars; skipped with --models).

Usage:
    python3 make_tasks.py --bucket https://your-host/audio
    # 2-way comparison from manifests kept elsewhere (never overwrites tasks.json):
    python3 make_tasks.py --bucket gs://your-bucket/tts-bench --manifests ~/Downloads/tts-json \\
        --models gemini-3-8,elevenlabs-v4 --name tasks_gemini_elevenlabs.json
Audio URL = <bucket>/<audio_path from manifest>, e.g.
    https://your-host/audio/runs/azure-prod/azure/neural/bn-BD-NabanitaNeural/batch/BN-ABR-001.wav
"""
import argparse, glob, json, os, random
from urllib.parse import quote

ap = argparse.ArgumentParser()
ap.add_argument("--bucket", default="https://your-host/audio", help="base URL the runs/ folder is served under")
ap.add_argument("--manifests", default=os.path.dirname(os.path.abspath(__file__)))
ap.add_argument("--out", default=os.path.dirname(os.path.abspath(__file__)))
ap.add_argument("--seed", type=int, default=42)
ap.add_argument("--models", default=None,
                help="comma-separated run_ids to compare, e.g. gemini-3-8,elevenlabs-v4 (default: all)")
ap.add_argument("--name", default="tasks.json", help="output file name inside --out")
ap.add_argument("--text-model", default=None,
                help="run_id whose text is shown to annotators (default: azure-prod if available, otherwise first manifest)")
args = ap.parse_args()
bucket = args.bucket.rstrip("/")

# model name = run_id; one manifest per model
runs = {}
for path in sorted(glob.glob(os.path.join(args.manifests, "*_batch_manifest.jsonl"))):
    with open(path, encoding="utf-8") as f:
        rows = [json.loads(l) for l in f if l.strip()]
    runs[rows[0]["run_id"]] = {r["item_id"]: r for r in rows}

assert runs, "no manifests found"
all_runs = runs  # keep every manifest so --text-model can supply the plain text
if args.models:
    wanted = [m.strip() for m in args.models.split(",") if m.strip()]
    unknown = [m for m in wanted if m not in all_runs]
    assert not unknown, f"unknown run_id(s) {unknown}; available: {sorted(all_runs)}"
    runs = {m: all_runs[m] for m in wanted}
models = sorted(runs)
assert len(models) >= 2, "at least two manifests are required"
text_model = args.text_model or ("azure-prod" if "azure-prod" in all_runs else sorted(all_runs)[0])
if text_model not in all_runs:
    ap.error(f"unknown --text-model {text_model!r}; available: {sorted(all_runs)}")
item_ids = list(all_runs[text_model])
for m in models:  # every model must cover every sentence
    missing = set(item_ids) - set(runs[m])
    assert not missing, f"{m} missing {sorted(missing)[:3]}"

random.seed(args.seed)  # reproducible shuffle
tasks = []
for iid in item_ids:
    ref = all_runs[text_model][iid]
    order = models[:]
    random.shuffle(order)  # new random order for each sentence
    data = {
        "item_id": iid,
        "category": iid.split("-")[1],
        "text": ref["text"],
        "spoken_form": ref["spoken_form"],
        "accepted_variants": ref["accepted_variants"],
    }
    for slot, m in enumerate(order, start=1):
        path = quote(runs[m][iid]["audio_path"], safe="/:")  # keep ':' literal (e.g. bulbul:v3)
        data[f"audio{slot}"] = f"{bucket}/{path}"
        data[f"model{slot}"] = m  # answer key; not shown unless the config references it
    tasks.append({"data": data})

with open(os.path.join(args.out, args.name), "w", encoding="utf-8") as f:
    json.dump(tasks, f, indent=2, ensure_ascii=False)

n = len(models)
audio = "\n".join(
    f'  <Header value="Audio {i}"/>\n  <Audio name="audio{i}" value="$audio{i}"/>' for i in range(1, n + 1))
ratings = "\n".join(
    f'  <Rating name="rating{i}" toName="audio{i}" maxRating="5" required="true"/>' for i in range(1, n + 1))
cfg = f'''<View>
  <Header value="Sentence"/>
  <Text name="text" value="$text"/>
{audio}
  <Header value="Rate each audio (naturalness / pronunciation)"/>
{ratings}
</View>
'''
if not args.models:  # a subset comparison must not overwrite the 7-way star config
    with open(os.path.join(args.out, "labeling_config.xml"), "w", encoding="utf-8") as f:
        f.write(cfg)

print(f"Wrote {len(tasks)} tasks, {n} models: {', '.join(models)} (text from {text_model})")
