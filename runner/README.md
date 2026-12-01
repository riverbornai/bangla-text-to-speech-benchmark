# Runner

The synthesis CLI: reads the dataset, sends one request per sentence to a
TTS provider, and writes the audio plus a `manifest.jsonl` to the bucket.
Runs locally for smoke tests, or as the Cloud Run job used for full runs.

For the benchmark's results, see the [main README](../README.md#results).
For the dataset itself, see [`../data-annotation/README.md`](../data-annotation/README.md).
For what happens to the manifests and audio this writes, see
[`../scoring/README.md`](../scoring/README.md).

```
 Dataset (.xlsx, 211 sentences, emotive tags)
        │
        ▼
 Cloud Run job: tts-runner-dev --provider X ──► provider API
        │
        ▼
 gs://your-bucket/tts-bench/runs/<run_id>/<provider>/<model>/<voice>/batch/
        <item_id>.wav|mp3   +   manifest.jsonl   +   run_config.json
        │
        ▼
 Label Studio: naturalness test and A/B tests  ──►  rankings and dashboards
```

Synthesis and evaluation are separate steps. Synthesis never scores, and
evaluation never calls a TTS API. Provider audio is stored untouched in its
native format.

## Infrastructure

For the published results we ran this CLI as a Google Cloud Run job, with a
Cloud Storage bucket mounted as the dataset and output folder. Nothing in the
code needs Cloud Run: it only needs a dataset path (`--dataset`) and an
output folder (`--out`), so any machine with Python 3.12 works.

The later steps ([Label Studio](../label-studio/README.md) and
[scoring](../scoring/README.md)) read the audio from a Cloud Storage bucket,
`gs://your-bucket/tts-bench/runs/...`. If you synthesize locally, copy the
`runs/` folder into your bucket, for example with
`gcloud storage cp -r local/audio/runs gs://your-bucket/tts-bench/`.

**API keys** go in `.env` at the repo root. Copy [`.env.sample`](../.env.sample)
and fill in the providers you want to run; `.env` is gitignored, so never
commit it. Gemini uses Google Application Default Credentials instead of a
key: run `gcloud auth application-default login` and set
`GOOGLE_CLOUD_PROJECT`.

### Providers and exact model versions

Model IDs, voices and formats are set only in [`../config/providers.yaml`](../config/providers.yaml).

| Provider | Model | Voice | Language code | Output | Bangla support |
|---|---|---|---|---|---|
| ElevenLabs | `eleven_v4` | george | `bn` | mp3, 44.1 kHz | Listed |
| Google | `gemini-3.8-flash-tts` | Kore | `bn-BD` | wav, 24 kHz | Listed on the model page |
| Soniox | `tts-rt-v2` | Adrian | `bn` | wav, 24 kHz | Listed |
| Sarvam | `bulbul:v3` | shubh | `bn-IN` | wav, 24 kHz | Indian Bengali only |
| Cartesia | `sonic-3.6` | to be confirmed | `bn` | wav, 24 kHz | Listed |
| Azure | Neural | bn-BD-NabanitaNeural | `bn-BD` | wav, 24 kHz | Listed |
| OpenAI | `gpt-4o-mini-tts` | alloy | none (inferred) | wav, 24 kHz | Not officially listed |

## Computation

The runner reads the dataset, sends one request per sentence, and writes the
audio and a `manifest.jsonl` to the bucket. The manifests are the input for
every later step:

```
gs://your-bucket/tts-bench/runs/azure-prod/azure/neural/bn-BD-NabanitaNeural/batch/manifest.jsonl
gs://your-bucket/tts-bench/runs/cartesia-3-6/cartesia/sonic-3.6/VERIFY_voice_name/batch/manifest.jsonl
gs://your-bucket/tts-bench/runs/elevenlabs-v4/elevenlabs/eleven_v4/george/batch/manifest.jsonl
gs://your-bucket/tts-bench/runs/gemini-3-8/gemini/gemini-3.8-flash-tts/Kore/batch/manifest.jsonl
gs://your-bucket/tts-bench/runs/openai-prod/openai/gpt-4o-mini-tts/alloy/batch/manifest.jsonl
gs://your-bucket/tts-bench/runs/sarvem/sarvam/bulbul:v3/shubh/batch/manifest.jsonl
gs://your-bucket/tts-bench/runs/soniox-prod/soniox/tts-rt-v2/Adrian/batch/manifest.jsonl
```

Each line of a manifest describes one sentence:

| Field | Meaning |
|---|---|
| `run_id`, `provider`, `model`, `voice`, `item_id` | Which model read which sentence |
| `text`, `spoken_form`, `accepted_variants` | The input and its expected reading |
| `audio_path`, `format`, `sample_rate`, `bytes` | Where the audio is, and its format and size |
| `total_ms` | Request sent to last audio byte |
| `ttfb_ms` | Stream mode only: request sent to first audio byte |
| `audio_seconds`, `rtf` | Audio length, and real-time factor (`total_ms / 1000 / audio_seconds`) |
| `input_chars`, `billed_chars`, `est_cost_usd` | Characters sent and billed; cost stays empty while the price is unverified |
| `status` | `ok`, `error`, `unsupported` (text too long) or `skipped_existing` (audio already on disk) |

### CLI

```
python -m runner.main --provider <name> [--batch] [--stream]
                      [--run-id ID] [--limit N] [--dataset PATH] [--out DIR]
```

| Flag | Default | Notes |
|---|---|---|
| `--provider` | required | A key in `config/providers.yaml` |
| `--batch` / `--stream` | batch | Pass both to run batch, then stream, into separate folders |
| `--run-id` | `YYYYMMDD-HHMM-<git sha>` | Reuse an ID to resume: existing audio is skipped and not billed again |
| `--limit` | all rows | The first N rows sorted by `id`. Use `--limit 5` for smoke tests |
| `--dataset` | `$DATASET_PATH` | Path to the `.xlsx` file (sheet `Dataset`) |
| `--out` | `$AUDIO_ROOT` | Root folder for the `runs/` output |
| `--max-error-rate` | `0.2` | Exit code is 1 if more than this share of items fail |

### Run locally

Requires Python 3.12 and `ffmpeg` (`brew install ffmpeg` on macOS). Without
`ffmpeg`, mp3 items fail with `audio_duration_unmeasurable`.

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.sample .env   # then add your keys

mkdir -p local/audio
cp data-annotation/bangla_tts_benchmark_dataset.xlsx local/dataset.xlsx

# 5-row smoke test
python -m runner.main --provider elevenlabs --batch --limit 5 \
  --dataset local/dataset.xlsx --out local/audio
```

Tests mock every provider call, so they never use a paid API:

```bash
pytest -q
ruff check runner tests
```

Once a run is in the bucket, collecting its manifests and audio locally, and
turning them into rankings and charts, is covered in
[`../scoring/README.md`](../scoring/README.md).
