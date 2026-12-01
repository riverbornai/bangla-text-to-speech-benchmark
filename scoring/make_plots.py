#!/usr/bin/env python3
"""Draw the README charts (PNG) from the benchmark results.

Writes to ../results/plots/:
  naturalness.png               average star rating per model, with 95% Wilson score intervals
  naturalness_by_category.png   average star rating, model x domain
  ab_test.png                   share of A/B comparisons won, per pairing
  intelligibility.png           Saaras v4 character error rate per model
  intelligibility_by_category.png  character error rate, model x domain
  speed.png                     mean request time per sentence
  speed_vs_naturalness.png      mean time per sentence against naturalness
  cost_vs_naturalness.png       cost of the 211-sentence run against naturalness

and the numbers behind them, as CSV, to ../results/data/:
  naturalness.csv               average star rating and 95% Wilson interval per model
  ab_test.csv                   wins per A/B pairing, with 95% Wilson interval
  intelligibility.csv           CER, WER, strict CER and share of perfect clips per model
  speed.csv                     mean batch request time per sentence
  cost.csv                      billed characters, audio minutes and run cost range per model
  by_domain.csv                 naturalness and CER per model and domain
  ratings_naturalness.csv       every star rating (anonymised rater ids), to recompute the results
  ratings_ab.csv                every A/B choice (anonymised rater ids)

Inputs (defaults below; naturalness/ab default to the Label Studio exports in ../data-annotation/):
  --naturalness  Label Studio export of the 7-way star-rating project (annotated-task.json)
  --ab           Label Studio exports of the A/B projects
  --stt          stt-results.json, written by build_stt_leaderboard.py
  --manifest     audio.json (merged manifest with local_audio_path), for speed and audio length

Same look as the Bangla speech-to-text benchmark's charts (src/plot_results.py
there): off-white surface, left-aligned plain title, vertical bars, and the
same colour for every provider the two benchmarks share.
Needs matplotlib, numpy and ffprobe.

Usage:
    python3 make_plots.py
"""
import argparse
import csv
import json
import math
import re
import subprocess
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

here = Path(__file__).parent
annotation_dir = here.parent / "data-annotation"
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--naturalness", default=annotation_dir / "annotated-task.json")
ap.add_argument("--ab", nargs="+", default=[annotation_dir / "gemini-elevenlabs.json", annotation_dir / "sarvam-soniox.json"])
ap.add_argument("--stt", default=here / "stt-results.json")
ap.add_argument("--manifest", default=here / "audio.json")
ap.add_argument("--out", default=here.parent / "results" / "plots")
ap.add_argument("--data-out", default=here.parent / "results" / "data")
args = ap.parse_args()
out = Path(args.out)
out.mkdir(parents=True, exist_ok=True)
data_out = Path(args.data_out)
data_out.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------- look
# Surface, ink, grid and the warm heatmap ramp are copied from the STT
# benchmark. Each model keeps one fixed colour in every chart. Providers that
# are in both benchmarks (Sarvam, Soniox, Gemini, ElevenLabs, OpenAI) use the
# STT benchmark's colour; Cartesia and Azure take two of its unused slots.
SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK_2 = "#52514e"
GRID = "#e4e3df"
SEQ = ["#fff4d6", "#fed98e", "#fdb04f", "#f5813a", "#e3572b", "#b8321e", "#7f1d12"]  # light = good, dark = bad

MODELS = {  # run_id: one-line label
    "elevenlabs-v4": "ElevenLabs v4",
    "gemini-3-8": "Gemini 3.8 Flash",
    "soniox-prod": "Soniox TTS RT v2",
    "sarvem": "Sarvam Bulbul v3",
    "cartesia-3-6": "Cartesia Sonic 3.6",
    "azure-prod": "Azure Neural",
    "openai-prod": "OpenAI gpt-4o-mini-tts",
}
NAMES = {  # run_id: two-line x tick label, as in the STT charts
    "elevenlabs-v4": "ElevenLabs\neleven_v4",
    "gemini-3-8": "Gemini\n3.8 Flash TTS",
    "soniox-prod": "Soniox\ntts-rt-v2",
    "sarvem": "Sarvam\nbulbul:v3",
    "cartesia-3-6": "Cartesia\nsonic-3.6",
    "azure-prod": "Azure\nNeural",
    "openai-prod": "OpenAI\ngpt-4o-mini-tts",
}
MODEL_COLOURS = {  # run_id: fixed hex
    "sarvem": "#eb6834",          # orange   (STT: sarvam)
    "soniox-prod": "#4a3aa7",     # violet   (STT: soniox)
    "gemini-3-8": "#2a78d6",      # blue     (STT: gemini)
    "elevenlabs-v4": "#e87ba4",   # magenta  (STT: elevenlabs)
    "openai-prod": "#008300",     # green    (STT: openai)
    "cartesia-3-6": "#1baf7a",    # aqua     (unused STT slot)
    "azure-prod": "#eda100",      # yellow   (unused STT slot)
}
CATS = {"PLN": "Plain", "NUM": "Numbers", "G2P": "Pronunciation", "DOM": "Domain messages",
        "CMX": "Code-mixed", "ABR": "Abbreviations", "PRS": "Prosody", "DTM": "Dates and times",
        "CUR": "Currency", "EDG": "Edge cases", "PRN": "Proper nouns", "LNG": "Long-form"}

plt.rcParams.update({"text.parse_math": False})


def label(m):
    return MODELS.get(m, m)


def name(m):
    return NAMES.get(m, m)


def colour(m):
    return MODEL_COLOURS.get(m, "#898781")


def figure(w, h):
    fig, ax = plt.subplots(figsize=(w, h), dpi=150)
    fig.patch.set_facecolor(SURFACE)
    return fig, ax


def style(ax, grid_axis="y"):
    ax.set_facecolor(SURFACE)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(INK_2)
        ax.spines[side].set_linewidth(0.8)
    ax.tick_params(colors=INK_2, labelsize=9)
    ax.grid(axis=grid_axis, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def title(ax, text):
    ax.set_title(text, color=INK, fontsize=12, loc="left", pad=12)


def save(fig, file):
    fig.tight_layout()
    fig.savefig(out / file, facecolor=SURFACE)
    plt.close(fig)
    print("wrote", out / file)


def bars(models, values, ylabel, heading, file, fmt, err=None, ylim=None, yfmt=None):
    """Vertical bars, best first, with 'Best' on the first bar (STT cer_bars style)."""
    x = np.arange(len(models))
    fig, ax = figure(12, 5)
    ax.bar(x, values, width=0.55, color=[colour(m) for m in models], zorder=2)
    tops = list(values)
    if err is not None:
        lo, hi = err
        ax.errorbar(x, values, yerr=[[v - l for v, l in zip(values, lo)], [h - v for v, h in zip(values, hi)]],
                    fmt="none", ecolor=INK_2, elinewidth=1.2, capsize=4, zorder=3)
        tops = list(hi)
    top = ylim or max(tops) * 1.15
    for i, (xi, v, t) in enumerate(zip(x, values, tops)):
        ax.text(xi, t + top * 0.02, f"Best\n{fmt(v)}" if i == 0 else fmt(v), ha="center", va="bottom",
                fontsize=9, color=INK, fontweight="bold" if i == 0 else "normal")
    ax.set_xticks(x, [name(m) for m in models], fontsize=8)
    ax.set_ylabel(ylabel, color=INK_2, fontsize=10)
    ax.set_ylim(0, top)
    if yfmt:
        ax.yaxis.set_major_formatter(yfmt)
    title(ax, heading)
    style(ax)
    save(fig, file)


def heatmap(models, cols, values, fmt, cmap, vmin, vmax, cbar_label, heading, file):
    """models x cols, values[r][c] (None = no data); STT domain_heatmap style."""
    data = np.array([[np.nan if v is None else v for v in r] for r in values], dtype=float)
    fig, ax = figure(12, 0.55 * len(models) + 2.6)
    im = ax.imshow(data, cmap=cmap, aspect="auto", vmin=vmin, vmax=vmax)
    for i in range(data.shape[0]):
        for j in range(data.shape[1]):
            v = data[i, j]
            if np.isnan(v):
                continue
            dark_cell = cmap((v - vmin) / (vmax - vmin))[:3]
            dark_cell = sum(dark_cell) / 3 < 0.55
            ax.text(j, i, fmt(v), ha="center", va="center", fontsize=8,
                    color="#ffffff" if dark_cell else INK)
    ax.set_xticks(range(len(cols)), cols, rotation=35, ha="right", fontsize=9, color=INK_2)
    ax.set_yticks(range(len(models)), [label(m) for m in models], fontsize=9, color=INK_2)
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    cb = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.02)
    cb.set_label(cbar_label, color=INK_2, fontsize=9)
    cb.outline.set_visible(False)
    cb.ax.tick_params(colors=INK_2, labelsize=8)
    title(ax, heading)
    save(fig, file)


def write_csv(file, header, rows):
    with (data_out / file).open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print("wrote", data_out / file)


RATERS = {}  # Label Studio user id -> anonymous "rater_N", shared by all exports


def rater(uid):
    return RATERS.setdefault(uid, f"rater_{len(RATERS) + 1}")


# Label offsets (points) for scatter points whose default label would collide or clip.
LABEL_OFFSET = {
    "speed": {"soniox-prod": (-10, 6), "gemini-3-8": (-10, 6), "azure-prod": (8, -12)},
    "cost": {"elevenlabs-v4": (-10, 6)},
}


def label_at(ax, chart, text, x, y, m):
    dx, dy = LABEL_OFFSET.get(chart, {}).get(m, (8, 4))
    ax.annotate(text, (x, y), xytext=(dx, dy), textcoords="offset points", fontsize=9, color=INK,
                ha="right" if dx < 0 else "left")


def category(task):
    data = task.get("data", {})
    return data.get("category") or data.get("item_id", "X-OTHER-0").split("-")[1]


# ---------------------------------------------------------------- naturalness
tasks = json.loads(Path(args.naturalness).read_text(encoding="utf-8"))
ratings = defaultdict(list)
by_cat = defaultdict(lambda: defaultdict(list))
raw_ratings = []
for t in tasks:
    c = category(t)
    for a in t.get("annotations", []):
        if a.get("was_cancelled"):
            continue
        for r in a.get("result", []):
            m = re.fullmatch(r"rating(\d+)", r.get("from_name", ""))
            if r.get("type") != "rating" or not m:
                continue
            model = t["data"].get(f"model{m.group(1)}")
            value = r.get("value", {}).get("rating")
            if model and value is not None:
                ratings[model].append(value)
                by_cat[c][model].append(value)
                raw_ratings.append((t["data"].get("item_id", ""), c, model, rater(a.get("completed_by")), value))

def wilson_rating(v, z=1.96):
    """95% Wilson score interval for an average 1-5 star rating.

    The Wilson formula needs a share in 0..1, so the average is rescaled with
    (rating - 1) / 4, the interval is computed with n = number of ratings, and
    both ends are mapped back to stars with 1 + 4 * value.
    """
    n = len(v)
    p = (sum(v) / n - 1) / 4
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return 1 + 4 * (c - h), 1 + 4 * (c + h)


nat = {m: (sum(v) / len(v), *wilson_rating(v)) for m, v in ratings.items()}
order = sorted(nat, key=lambda m: -nat[m][0])  # best first
write_csv("naturalness.csv", ["rank", "model_id", "model", "mean_rating", "ci95_low", "ci95_high", "n_ratings"],
          [(i + 1, m, label(m), f"{nat[m][0]:.3f}", f"{nat[m][1]:.3f}", f"{nat[m][2]:.3f}", len(ratings[m]))
           for i, m in enumerate(order)])
write_csv("ratings_naturalness.csv", ["item_id", "domain", "model_id", "rater", "rating"], sorted(raw_ratings))
nat_order = order
bars(order, [nat[m][0] for m in order], "Average star rating, 1 to 5 (higher is better)",
     "Naturalness: average star rating with 95% Wilson score confidence intervals", "naturalness.png",
     lambda v: f"{v:.2f}", err=([nat[m][1] for m in order], [nat[m][2] for m in order]), ylim=5.6)

cols = [c for c in CATS if c in by_cat]
vals = [[(sum(by_cat[c][m]) / len(by_cat[c][m])) if by_cat[c].get(m) else None for c in cols] for m in order]
heatmap(order, [f"{CATS[c]} ({len(next(iter(by_cat[c].values())))})" for c in cols], vals,
        lambda v: f"{v:.2f}", LinearSegmentedColormap.from_list("seq_rev", SEQ[::-1]), 1, 5,
        "Average rating (higher is better)", "Naturalness: average star rating by domain", "naturalness_by_category.png")

# ---------------------------------------------------------------- A/B
pairs = []
raw_ab = []
for path in args.ab:
    wins = defaultdict(int)
    for t in json.loads(Path(path).read_text(encoding="utf-8")):
        # A task can carry more than one annotation when a rater reopened and
        # redid it; use only the most recent one so it isn't double-counted.
        for a in sorted(t.get("annotations", []),
                         key=lambda a: a.get("created_at", ""), reverse=True):
            if a.get("was_cancelled"):
                continue
            counted = False
            for r in a.get("result", []):
                if r.get("type") == "choices" and r.get("from_name") == "preference":
                    n = re.search(r"\d+", str((r["value"].get("choices") or [""])[0]))
                    model = t["data"].get(f"model{n.group()}") if n else None
                    if model:
                        wins[model] += 1
                        counted = True
                        raw_ab.append((t["data"].get("item_id", ""), category(t), t["data"].get("model1"),
                                       t["data"].get("model2"), model, rater(a.get("completed_by"))))
            if counted:
                break
    if len(wins) == 2:
        (a, aw), (b, bw) = sorted(wins.items(), key=lambda kv: -kv[1])
        pairs.append((a, aw, b, bw))


def wilson(w, n, z=1.96):
    p = w / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return 100 * (c - h), 100 * (c + h)


write_csv("ab_test.csv", ["winner_id", "winner", "loser_id", "loser", "winner_wins", "loser_wins", "comparisons",
                         "winner_share_pct", "ci95_low_pct", "ci95_high_pct"],
          [(a, label(a), b, label(b), aw, bw, aw + bw, f"{100 * aw / (aw + bw):.1f}",
            *(f"{x:.1f}" for x in wilson(aw, aw + bw))) for a, aw, b, bw in pairs])
write_csv("ratings_ab.csv", ["item_id", "domain", "model1_id", "model2_id", "preferred_id", "rater"], sorted(raw_ab))

fig, ax = figure(12, 3.6)
for k, (a, aw, b, bw) in enumerate(reversed(pairs)):
    i = k * 1.7
    n = aw + bw
    share = 100 * aw / n
    lo, hi = wilson(aw, n)
    ax.barh(i, share, height=0.42, color=colour(a), zorder=2)
    ax.barh(i, 100 - share - 0.4, left=share + 0.4, height=0.42, color=colour(b), zorder=2)  # surface gap
    ax.plot([50, 50], [i - 0.3, i + 0.3], color=INK, linewidth=1.5, zorder=3)
    ax.text(0, i + 0.3, f"{label(a)}  {share:.0f}%", va="bottom", fontsize=10, fontweight="bold", color=INK)
    ax.text(100, i + 0.3, f"{100 - share:.0f}%  {label(b)}", va="bottom", ha="right", fontsize=10, color=INK)
    ax.text(0, i - 0.3, f"{aw} of {n} comparisons won · 95% interval {lo:.0f}% to {hi:.0f}%",
            va="top", fontsize=9, color=INK_2)
ax.set_facecolor(SURFACE)
ax.set_xlim(0, 100)
ax.set_ylim(-0.9, (len(pairs) - 1) * 1.7 + 0.8)
ax.set_xticks([])
ax.set_yticks([])
for s_ in ax.spines.values():
    s_.set_visible(False)
title(ax, "A/B test: share of comparisons won (the dark mark is 50%, a coin flip)")
save(fig, "ab_test.png")

# ---------------------------------------------------------------- intelligibility
stt = json.loads(Path(args.stt).read_text(encoding="utf-8"))
board = sorted(stt["board"], key=lambda b: b["cer"])  # best first
write_csv("intelligibility.csv", ["rank", "model_id", "model", "cer_pct", "wer_pct", "cer_strict_pct",
                                  "perfect_pct", "clips_scored", "clips_missing"],
          [(i + 1, b["model"], label(b["model"]), b["cer"], b["wer"], b["cer_strict"], b["perfect"],
            b["scored"], b["missing"]) for i, b in enumerate(board)])
write_csv("by_domain.csv", ["model_id", "model", "domain_code", "domain", "mean_rating", "n_ratings", "cer_pct"],
          [(m, label(m), c, CATS[c],
            f"{sum(by_cat[c][m]) / len(by_cat[c][m]):.3f}" if by_cat[c].get(m) else "",
            len(by_cat[c].get(m, [])), stt["heat"].get(m, {}).get(c, ""))
           for m in nat_order for c in CATS if c in by_cat or c in stt["cats"]])
bars([b["model"] for b in board], [b["cer"] for b in board],
     "Character error rate (lower is better)",
     "Intelligibility: character error rate of Sarvam Saaras v4 transcripts", "intelligibility.png",
     lambda v: f"{v:.1f}%", yfmt=lambda v, _: f"{v:.0f}%")

rows = [b["model"] for b in board]
cols = [c for c in CATS if c in stt["cats"]]
vals = [[stt["heat"][m].get(c) for c in cols] for m in rows]
heatmap(rows, [CATS[c] for c in cols], vals, lambda v: f"{v:.1f}",
        LinearSegmentedColormap.from_list("seq", SEQ), 0, max(v for r in vals for v in r if v is not None),
        "CER % (lower is better)", "Intelligibility: character error rate (%) by domain",
        "intelligibility_by_category.png")

# ---------------------------------------------------------------- speed and cost
rows_m = [json.loads(line) for line in Path(args.manifest).read_text(encoding="utf-8").splitlines() if line.strip()]
times = defaultdict(list)
chars = defaultdict(int)
paths = defaultdict(list)
for r in rows_m:
    if r.get("status") == "ok" and r.get("total_ms"):
        times[r["run_id"]].append(r["total_ms"] / 1000)
    chars[r["run_id"]] += r.get("billed_chars") or 0
    if r.get("local_audio_path"):
        paths[r["run_id"]].append(here / r["local_audio_path"])

speed = {m: sum(v) / len(v) for m, v in times.items()}
order = sorted(speed, key=lambda m: speed[m])  # fastest first
write_csv("speed.csv", ["rank", "model_id", "model", "mean_seconds_per_sentence", "n_sentences"],
          [(i + 1, m, label(m), f"{speed[m]:.3f}", len(times[m])) for i, m in enumerate(order)])
bars(order, [speed[m] for m in order], "Seconds (lower is better)",
     "Batch speed: mean time per sentence, including network time", "speed.png",
     lambda v: f"{v:.2f}s", yfmt=lambda v, _: f"{v:.1f}")

fig, ax = figure(9, 6)
for m in speed:
    x, y = speed[m], nat[m][0]
    ax.scatter([x], [y], s=90, color=colour(m), edgecolor=SURFACE, linewidth=2, zorder=3)
    label_at(ax, "speed", label(m), x, y, m)
ax.set_xlim(0, max(speed.values()) * 1.15)
ax.set_ylim(min(nat[m][0] for m in speed) - 0.3, 5)
ax.set_xlabel("Mean time per sentence, seconds (lower is better)", color=INK_2, fontsize=10)
ax.set_ylabel("Average star rating (higher is better)", color=INK_2, fontsize=10)
title(ax, "Naturalness vs. batch speed\nBest is top-left.")
style(ax, grid_axis="both")
save(fig, "speed_vs_naturalness.png")


def duration(p):
    res = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                         capture_output=True, text=True)
    return float(res.stdout.strip() or 0)


with ThreadPoolExecutor(8) as pool:
    minutes = {m: sum(pool.map(duration, ps)) / 60 for m, ps in paths.items()}

# Published prices, read on each provider's pricing page on 16 October 2026 (see README, Cost).
INR_PER_USD = 96
COST = {  # run_id: (low, high) cost of our run in USD
    "soniox-prod": [chars["soniox-prod"] * 0.3 * 4 / 1e6 + minutes["soniox-prod"] / 60 * 30000 * 21.5 / 1e6] * 2,
    "gemini-3-8": [minutes["gemini-3-8"] * 60 * 25 * 9 / 1e6] * 2,
    "sarvem": [chars["sarvem"] * 2.70 / 1000 / INR_PER_USD, chars["sarvem"] * 3.00 / 1000 / INR_PER_USD],
    "cartesia-3-6": [chars["cartesia-3-6"] * 37.38 / 1e6, chars["cartesia-3-6"] * 65 / 1e6],
    "elevenlabs-v4": [chars["elevenlabs-v4"] * 0.08 / 1000] * 2,
}

write_csv("cost.csv", ["model_id", "model", "billed_chars", "audio_minutes", "cost_usd_low", "cost_usd_high",
                      "mean_rating"],
          [(m, label(m), chars[m], f"{minutes.get(m, 0):.2f}",
            f"{COST[m][0]:.4f}" if m in COST else "", f"{COST[m][1]:.4f}" if m in COST else "",
            f"{nat[m][0]:.3f}" if m in nat else "")
           for m in nat_order])

fig, ax = figure(9, 6)
for m, (lo, hi) in COST.items():
    y = nat[m][0]
    mid = (lo + hi) / 2
    if hi > lo:
        ax.plot([lo, hi], [y, y], color=colour(m), linewidth=2, solid_capstyle="round", zorder=2)
    ax.scatter([mid], [y], s=90, color=colour(m), edgecolor=SURFACE, linewidth=2, zorder=3)
    label_at(ax, "cost", label(m), mid, y, m)
ax.set_xlim(0, 1.1)
ax.set_ylim(3, 5)
ax.set_xlabel("Cost of the 211-sentence run, USD (lower is better)", color=INK_2, fontsize=10)
ax.set_ylabel("Average star rating (higher is better)", color=INK_2, fontsize=10)
ax.xaxis.set_major_formatter(lambda v, _: f"${v:.2f}")
title(ax, "Naturalness vs. cost\nBest is top-left. Lines show a price range across plans; "
          "OpenAI and Azure prices are unconfirmed.")
style(ax, grid_axis="both")
save(fig, "cost_vs_naturalness.png")
