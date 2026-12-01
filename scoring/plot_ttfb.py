#!/usr/bin/env python3
"""Draw the streaming time-to-first-byte chart from results/data/streaming_latency.csv.

Grouped bars (p50 / p90 / p95) per model, in the same style and colours as the
"Streaming latency" chart in the Bangla speech-to-text benchmark README.

Writes ../results/plots/ttfb_streaming.png

Usage:
    python3 scoring/plot_ttfb.py [--csv results/data/streaming_latency.csv] [--out results/plots/ttfb_streaming.png]
"""
import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

# Same surface, ink and series colours as the STT benchmark's latency chart.
SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK_2 = "#52514e"
GRID = "#e4e3df"
BLUE = "#2a78d6"
ORANGE = "#eb6834"
AQUA = "#1baf7a"  # next slot in the same categorical palette, for the third series

SERIES = [  # csv column, legend label, colour
    ("ttfb_p50_ms", "p50 (median)", BLUE),
    ("ttfb_p90_ms", "p90", ORANGE),
    ("ttfb_p95_ms", "p95", AQUA),
]

NAMES = {  # (provider, model): x tick label
    ("azure", "neural"): "Azure\nNeural",
    ("cartesia", "sonic-3.6"): "Cartesia\nsonic-3.6",
    ("elevenlabs", "eleven_v4"): "ElevenLabs\neleven_v4",
    ("gemini", "gemini-3.8-flash-tts"): "Gemini\n3.8 Flash TTS",
    ("openai", "gpt-4o-mini-tts"): "OpenAI\ngpt-4o-mini-tts",
    ("sarvam", "bulbul:v3"): "Sarvam\nbulbul:v3",
    ("soniox", "tts-rt-v2"): "Soniox\ntts-rt-v2",
}


def name(provider, model):
    return NAMES.get((provider, model), f"{provider.capitalize()}\n{model}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", type=Path, default=ROOT / "results" / "data" / "streaming_latency.csv")
    ap.add_argument("--out", type=Path, default=ROOT / "results" / "plots" / "ttfb_streaming.png")
    args = ap.parse_args()

    with args.csv.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    def num(v):
        return float(v) if v not in (None, "") else None

    rows.sort(key=lambda r: num(r["ttfb_p50_ms"]) if num(r["ttfb_p50_ms"]) is not None else float("inf"))

    x = np.arange(len(rows))
    w = 0.26
    gap = 0.01
    offsets = [-(w + gap), 0, w + gap]
    top = max(num(r[c]) or 0 for r in rows for c, _, _ in SERIES)
    pad = top * 0.012

    fig, ax = plt.subplots(figsize=(12, 5), dpi=150)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)

    for (col, label, colour), off in zip(SERIES, offsets):
        vals = [num(r[col]) for r in rows]
        ax.bar(x + off, [v or 0 for v in vals], width=w, color=colour, label=label, zorder=2)
        for xi, v in zip(x, vals):
            ax.text(xi + off, (v or 0) + pad, "n/a" if v is None else f"{v:.0f}",
                    ha="center", va="bottom", fontsize=7.5, color=INK)

    ax.set_xticks(x, [name(r["provider"], r["model"]) for r in rows], fontsize=8)
    ax.set_ylabel("Time to first audio byte, ms (lower is better)", color=INK_2, fontsize=10)
    ax.set_title("Streaming time to first byte (ordered by median)", color=INK, fontsize=12, loc="left", pad=12)
    ax.set_ylim(0, top * 1.1)
    ax.legend(frameon=False, fontsize=9, loc="upper left")

    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(INK_2)
        ax.spines[side].set_linewidth(0.8)
    ax.tick_params(colors=INK_2, labelsize=9)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(args.out, facecolor=SURFACE)
    plt.close(fig)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
