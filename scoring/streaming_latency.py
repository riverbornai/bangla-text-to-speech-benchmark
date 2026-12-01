#!/usr/bin/env python3
"""Streaming latency table + chart for every streaming run under results/.

TTS counterpart of the "Streaming latency" section of the Bangla STT benchmark.
Reads every <run_id>/<provider>/<model>/<voice>/stream/manifest.jsonl.

What we measure
---------------
In streaming mode we send one Bangla sentence to the provider and it sends the
spoken audio back in small pieces while it is still generating the rest. Every
sentence is timed from the moment we send the request. The test set has 100
sentences per model; a typical sentence is 3 to 5 seconds of speech.

How to read "p50 / p95"
-----------------------
  p50 (median)  Half of the sentences were faster than this and half slower.
                This is the "typical" experience.
  p90 / p95     90% or 95% of the sentences were faster than this. This shows
                the slow cases a user will still run into now and then.
  mean          The plain average. A few very slow sentences pull it up, so it
                is usually a bit higher than the median.
Lower is better for every time and for the real-time factor.

The metrics
-----------
  Time to first audio  (ttfb_*_ms, milliseconds)
      How long after sending the sentence the first piece of audio arrives.
      This is the silence a user hears before the voice starts speaking, so
      it is the number that matters most for voice agents and live chat.
      Under about 300 ms feels instant; above about 1 second feels slow.
      Same idea as "first partial result" in the STT benchmark.

  Time to complete audio  (total_*_s, seconds)
      How long until the last piece of audio has arrived, i.e. the whole
      sentence has been generated and delivered. Matters when you need the
      full audio file, for example to save it or send it as a voice message.
      Same idea as "final result" in the STT benchmark.

  Mean session time  (total_mean_s, seconds)
      The average of "time to complete audio" over all sentences.

  Real-time factor  (rtf_p50, rtf_p95)
      Time to complete audio divided by how long the audio plays.
      Example: 2 seconds to deliver a 4-second sentence -> RTF 0.5.
      Below 1 means the audio arrives faster than it is played, so once the
      voice starts it never has to pause and wait for more audio.
      Above 1 means playback would stutter or stop while waiting.

  Mean clip length  (audio_seconds_mean, seconds)
      How long the generated speech plays, on average. Shown for context:
      longer clips naturally take longer to complete.

  Region  (region)
      Where the provider's servers answered from (config/provider_regions.json).
      All times include the network trip to those servers, so a provider far
      from the client looks slower than it would from a nearby location.

  n_clips / n_ok
      Sentences attempted / sentences that came back successfully. Only the
      successful ones are used for the numbers above.

Not included: the STT columns "first final segment" and "partial-result CER"
have no TTS equivalent in our manifests (no per-chunk timings or transcripts).

Writes:
  results/data/streaming_latency.csv      one row per run, all numbers, including the
                                     time-to-first-audio p50 / p90 / p95 that
                                     plot_ttfb.py draws (this replaces the old
                                     ttfb_percentiles.py / ttfb_percentiles.csv)
  results/plots/latency_streaming.png  TTFB p50 vs total time p50, grouped bars

Usage:
    python3 scoring/streaming_latency.py                     # scan results/ -> results/
    python3 scoring/streaming_latency.py ~/Desktop/stream-voices   # scan another folder
    python3 scoring/streaming_latency.py <dir> --out-dir results/data   # custom output directory
"""
import argparse
import csv
import glob
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Same look as the STT benchmark's latency chart.
SURFACE, INK, INK_2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
BLUE, ORANGE = "#2a78d6", "#eb6834"

TICKS = {  # (provider, model): two-line chart tick
    ("azure", "neural"): "Azure\nNeural",
    ("cartesia", "sonic-3.6"): "Cartesia\nsonic-3.6",
    ("elevenlabs", "eleven_v4"): "ElevenLabs\neleven_v4",
    ("gemini", "gemini-3.8-flash-tts"): "Gemini\n3.8 Flash TTS",
    ("openai", "gpt-4o-mini-tts"): "OpenAI\ngpt-4o-mini-tts",
    ("sarvam", "bulbul:v3"): "Sarvam\nbulbul:v3",
    ("soniox", "tts-rt-v2"): "Soniox\ntts-rt-v2",
}


def percentile(values, p):
    """Linear-interpolated percentile (numpy's default)."""
    v = sorted(values)
    k = (len(v) - 1) * p / 100
    f = int(k)
    c = min(f + 1, len(v) - 1)
    return v[f] + (v[c] - v[f]) * (k - f)


def mean(values):
    return sum(values) / len(values)


def summarise(path, regions):
    with open(path, encoding="utf-8") as fh:
        rows = [json.loads(line) for line in fh if line.strip()]
    if not rows:
        return None
    ok = [r for r in rows if r.get("status") == "ok"
          and r.get("ttfb_ms") is not None and r.get("total_ms") is not None]
    if not ok:  # batch manifests have no ttfb_ms
        return None
    first = rows[0]
    ttfb = [r["ttfb_ms"] for r in ok]
    total = [r["total_ms"] / 1000 for r in ok]
    timed = [r for r in ok if r.get("audio_seconds")]
    rtf = [r["total_ms"] / 1000 / r["audio_seconds"] for r in timed]
    out = {
        "run_id": first.get("run_id", ""),
        "provider": first.get("provider", ""),
        "model": first.get("model", ""),
        "voice": first.get("voice", ""),
        "region": regions.get(first.get("provider", ""), ""),
        "n_clips": len(rows),
        "n_ok": len(ok),
    }
    for p in (50, 90, 95):
        out[f"ttfb_p{p}_ms"] = round(percentile(ttfb, p), 1)
    out["ttfb_mean_ms"] = round(mean(ttfb), 1)
    for p in (50, 90, 95):
        out[f"total_p{p}_s"] = round(percentile(total, p), 3)
    out["total_mean_s"] = round(mean(total), 3)
    for p in (50, 95):
        out[f"rtf_p{p}"] = round(percentile(rtf, p), 3) if rtf else ""
    out["audio_seconds_mean"] = round(mean([r["audio_seconds"] for r in timed]), 3) if timed else ""
    return out


def plot(results, path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    x = np.arange(len(results))
    w = 0.36
    ttfb = [r["ttfb_p50_ms"] / 1000 for r in results]
    total = [r["total_p50_s"] for r in results]
    fig, ax = plt.subplots(figsize=(12, 5), dpi=150)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    ax.bar(x - w / 2 - 0.01, ttfb, width=w, color=BLUE, label="Time to first audio (p50)", zorder=2)
    ax.bar(x + w / 2 + 0.01, total, width=w, color=ORANGE, label="Time to complete audio (p50)", zorder=2)
    pad = max(total) * 0.012
    for xi, a, b in zip(x, ttfb, total):
        ax.text(xi - w / 2, a + pad, f"{a:.2f}s", ha="center", va="bottom", fontsize=8, color=INK)
        ax.text(xi + w / 2, b + pad, f"{b:.2f}s", ha="center", va="bottom", fontsize=8, color=INK)
    ax.set_xticks(x, [TICKS.get((r["provider"], r["model"]), f"{r['provider']}\n{r['model']}")
                      for r in results], fontsize=8)
    ax.set_ylabel("Seconds (lower is better)", color=INK_2, fontsize=10)
    ax.set_title("Streaming latency (ordered by time to first audio)", color=INK, fontsize=12,
                 loc="left", pad=12)
    ax.set_ylim(0, max(total) * 1.1)
    ax.legend(frameon=False, fontsize=9, loc="upper left")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(INK_2)
        ax.spines[side].set_linewidth(0.8)
    ax.tick_params(colors=INK_2, labelsize=9)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, facecolor=SURFACE)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input_dir", nargs="?", default=ROOT / "results",
                    help="searched recursively for */stream/manifest.jsonl (default: results/)")
    ap.add_argument("--out-dir", default=None, help="where to write the CSV (default: input_dir)")
    ap.add_argument("--regions", default=ROOT / "config" / "provider_regions.json")
    ap.add_argument("--no-plot", action="store_true", help="skip the PNG (no matplotlib needed)")
    args = ap.parse_args()

    input_dir = Path(os.path.expanduser(str(args.input_dir))).resolve()
    out_dir = Path(os.path.expanduser(str(args.out_dir))).resolve() if args.out_dir else input_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    regions = json.loads(Path(args.regions).read_text()) if Path(args.regions).exists() else {}

    manifests = sorted(glob.glob(str(input_dir / "**" / "stream" / "manifest.jsonl"), recursive=True))
    results = [s for s in (summarise(p, regions) for p in manifests) if s]
    if not results:
        print(f"No streaming manifest with ttfb_ms found under {input_dir}")
        return
    results.sort(key=lambda r: r["ttfb_p50_ms"])

    csv_path = out_dir / "streaming_latency.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(results[0].keys()))
        w.writeheader()
        w.writerows(results)
    print(f"wrote {csv_path}\n")

    # Time-to-first-audio percentiles at a glance (what ttfb_percentiles.py used to print).
    cols = ["provider", "model", "ttfb_p50_ms", "ttfb_p90_ms", "ttfb_p95_ms"]
    widths = {c: max(len(c), *(len(str(r[c])) for r in results)) for c in cols}
    print("  ".join(c.ljust(widths[c]) for c in cols))
    print("  ".join("-" * widths[c] for c in cols))
    for r in results:
        print("  ".join(str(r[c]).ljust(widths[c]) for c in cols))
    print()

    if not args.no_plot:
        png = out_dir / "plots" / "latency_streaming.png"
        plot(results, png)
        print(f"wrote {png}")


if __name__ == "__main__":
    main()
