# Scoring

Turns the raw data — Label Studio exports from
[`../data-annotation/`](../data-annotation/) and the synthesis manifests —
into rankings, dashboards and the README's charts. No step here calls a TTS
provider; synthesis happens only in [`../runner/`](../runner/).

For the benchmark's results, see the [main README](../README.md#results).
For how the ratings these scripts read were collected, see
[`../data-annotation/README.md`](../data-annotation/README.md).

All commands below are run from inside this folder (`cd scoring`).

| File | What it's for |
|---|---|
| [`rank_ab.py`](rank_ab.py) | Scores an A/B export: win rate per model, per category and head-to-head. Writes `rankings_ab.json`. |
| [`build_ab_leaderboard.py`](build_ab_leaderboard.py) | Same scoring as `rank_ab.py`, rendered as `ab-leaderboard.html`. |
| [`rank_by_category.py`](rank_by_category.py) | Scores a naturalness (star-rating) export, per category and overall. |
| [`build_rankings_ui.py`](build_rankings_ui.py) | Embeds a `rankings.json` snapshot into an offline HTML dashboard. |
| [`speech-to-text.py`](speech-to-text.py) | Transcribes every local clip with Sarvam Saaras v4. Writes `audio_stt_saaras_v4.json`. |
| [`build_stt_leaderboard.py`](build_stt_leaderboard.py) | Scores those transcripts against the expected text (CER/WER). Writes `stt-leaderboard.html` and `stt-results.json`. |
| [`make_plots.py`](make_plots.py) | Draws the naturalness, A/B, intelligibility, speed and cost charts in the main README, to `../results/plots/`, and the numbers behind them as CSVs in `../results/data/`. |
| [`streaming_latency.py`](streaming_latency.py) | Summarises every streaming `manifest.jsonl`: time to first audio (p50/p90/p95), time to complete audio and RTF per model. Writes `../results/data/streaming_latency.csv` and `../results/plots/latency_streaming.png`. |
| [`plot_ttfb.py`](plot_ttfb.py) | Draws the time-to-first-audio chart (p50/p90/p95) from `../results/data/streaming_latency.csv` to `../results/plots/ttfb_streaming.png`. |
| [`download_audio.py`](download_audio.py) | Downloads the clips listed in `merged_7_models.json` from GCS into `audio/`, writing `audio.json` with a `local_audio_path` per row. |
| `merged_7_models.json`, `azure.json`, `curtesia.json`, `elevenlab-v4.json`, `gemini-3.8-flash.json`, `open-ai.json`, `sarvam.json`, `soniox.json` | The seven per-model synthesis manifests, downloaded from the bucket and merged into `merged_7_models.json`. Inputs to `download_audio.py` and the cost/speed chart in `make_plots.py`. |
| `audio.json`, `audio_stt_saaras_v4.json`, `stt-results.json`, `rankings_ab.json` | Generated data; safe to delete and regenerate. |
| `ab-leaderboard.html`, `stt-leaderboard.html` | Generated dashboards; safe to delete and regenerate. |
| `audio/` | Downloaded clips (gitignored). |

## Collect the manifests and audio locally

Download the seven manifests, merge them into `merged_7_models.json` (one
JSON object per line), then download every clip:

```bash
python3 download_audio.py --bucket gs://your-bucket/tts-bench
```

This saves the audio as `audio/<run_id>/<item_id>.<ext>` and writes
`audio.json`, the merged manifest with a `local_audio_path` on each row.
Re-running it skips files that are already downloaded.

## Naturalness

```bash
python3 rank_by_category.py -i ../data-annotation/annotated-task.json -o rankings.json
python3 build_rankings_ui.py
```

## A/B test

```bash
python3 rank_ab.py -i ../data-annotation/gemini-elevenlabs.json ../data-annotation/sarvam-soniox.json -o rankings_ab.json
python3 build_ab_leaderboard.py -i ../data-annotation/gemini-elevenlabs.json ../data-annotation/sarvam-soniox.json
```

A task that was reopened and re-rated carries more than one annotation in
the export; both scripts keep only the most recent one per task, so a
re-annotated task is never counted twice.

## Speech-to-text transcription

To check how clearly each voice speaks, every clip is transcribed back into
text by a speech recognizer, and the transcript is compared with what the
model was asked to say. This adds a measure that needs no human raters.

1. **Transcribe.** [`speech-to-text.py`](speech-to-text.py) sends each clip
   in `audio.json` to Sarvam's speech-to-text API with model `saaras:v4` and
   language `bn-IN`. It writes every row plus a new `speech_to_text` field to
   `audio_stt_saaras_v4.json`. Clips longer than 29 seconds are split into
   pieces and the transcripts joined. Requests are spaced out to stay within
   the API's rate limit, and a re-run skips clips already transcribed. It
   needs `SARVAM_API_KEY` in `.env`.

   ```bash
   python3 speech-to-text.py --limit 5   # try a few first
   python3 speech-to-text.py
   ```

2. **Score.** [`build_stt_leaderboard.py`](build_stt_leaderboard.py) compares
   each transcript with the expected reading and writes
   `stt-leaderboard.html`.

   ```bash
   python3 build_stt_leaderboard.py
   ```

How the scoring works:

- **Character error rate (CER)** is the primary measure: the number of
  letters that must be changed, added or removed to turn the transcript into
  the expected text, divided by the length of the expected text. Spaces are
  ignored, because Bangla word spacing varies.
- **Word error rate (WER)** is the same count in whole words.
- **Closest acceptable reading.** Saaras writes numbers as digits ("৫০০
  টাকা"), while the expected spoken form spells them out ("পাঁচশো টাকা").
  So each transcript is scored against the closest of the spoken form, the
  accepted variants and the original text.
- **Normalization.** Before comparing, both texts have emotive tags and
  punctuation removed, and Bangla digits converted to 0 to 9.
- Totals are counted over all clips together, not averaged per clip.

All 1,475 clips with audio were transcribed. The two Soniox sentences without
audio are not scored.

## Streaming latency

Reads the `stream/manifest.jsonl` of every streaming run under `../results/`
(or another folder you pass in) and writes one row per model to
`../results/data/streaming_latency.csv`, plus the `latency_streaming.png` chart.
Region labels come from [`../config/provider_regions.json`](../config/provider_regions.json).

```bash
python3 streaming_latency.py                       # scan ../results
python3 streaming_latency.py ~/Desktop/stream-voices --out-dir ../results
```

## Charts

```bash
python3 make_plots.py
python3 plot_ttfb.py
```

`make_plots.py` draws the naturalness, A/B, intelligibility, speed and cost
charts from the naturalness and A/B exports in `../data-annotation/`,
`stt-results.json` and `audio.json`. `plot_ttfb.py` draws the streaming
time-to-first-audio chart from `../results/data/streaming_latency.csv`. Both write
to `../results/plots/` and use the same look and per-provider colours as the
Bangla speech-to-text benchmark's charts.
