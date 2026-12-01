#!/usr/bin/env python3
"""Build ab-leaderboard.html: A/B test results as Riverborn-branded charts.

Reads one or more Label Studio A/B exports (the same input as rank_ab.py, whose
scoring it reuses) and writes one self-contained HTML page with:

  1. Win rate per model: a bar per model with its 95% confidence interval and a
     50% "coin flip" line. Each model is labelled with who it was compared against.
  2. Head to head: one split bar per pair of models that met, with each side's share in percent.
  3. Win rate by category: models x categories, colored by how far above (green)
     or below (violet) 50% the model scored. Cells with few comparisons are faded.
  4. A data table of the overall numbers.

Win rates are only directly comparable between models that met each other; the
page says so next to the first chart.

Usage:
    python3 build_ab_leaderboard.py -i gemini-elevenabs.json sarvam-soniox.json
    python3 build_ab_leaderboard.py -i export.json -o ab-leaderboard.html -q preference
"""
import argparse
import json
import math
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from rank_ab import collect, rank  # noqa: E402  (same scoring as the text leaderboard)

here = Path(__file__).parent
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("-i", "--input", nargs="+", required=True, help="one or more Label Studio JSON exports")
ap.add_argument("-o", "--output", default=here / "ab-leaderboard.html")
ap.add_argument("-q", "--question", default="preference", help="name of the Choices tag (default: preference)")
ap.add_argument("--min-comparisons", type=int, default=10, help="fade category cells with fewer comparisons than this")
args = ap.parse_args()

# Display names for known run_ids; anything else shows its run_id.
LABELS = {
    "azure-prod": "Azure Neural",
    "cartesia-3-6": "Cartesia Sonic 3.6",
    "elevenlabs-v4": "ElevenLabs v4",
    "gemini-3-8": "Gemini 3.8 Flash",
    "openai-prod": "OpenAI gpt-4o-mini-tts",
    "sarvem": "Sarvam Bulbul v3",
    "soniox-prod": "Soniox TTS RT v2",
}


def wilson(wins, n, z=1.96):
    """95% Wilson score interval for a win rate, as percentages."""
    if not n:
        return None, None
    p = wins / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(100 * max(0, c - h), 1), round(100 * min(1, c + h), 1)


tasks = []
for path in args.input:
    tasks += json.loads(Path(path).read_text(encoding="utf-8"))
wins, games, h2h, task_counts, skipped = collect(tasks, args.question)
for reason, n in skipped.items():
    print(f"warning: skipped {n} annotations: {reason}", file=sys.stderr)
if not games:
    sys.exit("No usable A/B answers found. Check that the export has annotation results "
             f"and that the Choices tag is named '{args.question}' (use -q to change it).")

# Overall per model.
all_w, all_n = defaultdict(int), defaultdict(int)
for cat in games:
    for m, n in games[cat].items():
        all_n[m] += n
        all_w[m] += wins[cat].get(m, 0)
opponents = defaultdict(set)
for (a, b), w in h2h.items():
    if sum(w):
        opponents[a].add(b)
        opponents[b].add(a)

board = []
for row in rank(all_w, all_n):
    m = row["model"]
    lo, hi = wilson(row["wins"], row["n"])
    board.append({"id": m, "label": LABELS.get(m, m), "rate": round(100 * row["win_rate"], 1),
                  "lo": lo, "hi": hi, "wins": row["wins"], "losses": row["losses"], "n": row["n"],
                  "rank": row["rank"], "vs": sorted(LABELS.get(o, o) for o in opponents[m])})

pairs = []
for (a, b), (aw, bw) in sorted(h2h.items()):
    if aw + bw:
        # Put the winner of the pair on the left.
        if bw > aw:
            a, b, aw, bw = b, a, bw, aw
        pairs.append({"a": LABELS.get(a, a), "b": LABELS.get(b, b), "aw": aw, "bw": bw,
                      "share": round(100 * aw / (aw + bw), 1)})

cats = sorted(games)
heat = [{"label": b["label"],
         "cells": [{"cat": c, "rate": round(100 * wins[c].get(b["id"], 0) / games[c][b["id"]], 1),
                    "wins": wins[c].get(b["id"], 0), "n": games[c][b["id"]]}
                   if games[c].get(b["id"]) else None for c in cats]}
        for b in board]

data = {"board": board, "pairs": pairs, "cats": cats, "heat": heat, "minCount": args.min_comparisons,
        "tasks": sum(task_counts.values()),
        "source": [Path(p).name for p in args.input], "built": datetime.now().strftime("%Y-%m-%d %H:%M")}
payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Riverborn A/B Leaderboard</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Besley:wght@600;700&family=Schibsted+Grotesk:wght@400;600&family=Noto+Sans+Bengali:wght@400;600&display=swap" rel="stylesheet">
<style>
/* Riverborn palette. Dark is the brand default; the button switches to light.
   --better / --worse are the diverging poles, validated per theme (lightness band,
   colour-blind separation, contrast vs the card surface). */
:root {
  --bg: #0D2B22; --surface: #123A2E; --chip: #1A4A3C; --line: #24564A; --grid: #1E4A3D;
  --text: #F2FFEE; --muted: #9FCEBE; --accent: #D4F53C;
  --bar: #D4F53C; --track: #2B5A2E; --whisker: #F2FFEE;
  --better: #7C9C18; --worse: #7887EC;
  color-scheme: dark;
}
:root[data-theme="light"] {
  --bg: #F2FFEE; --surface: #FFFFFF; --chip: #E3F2DC; --line: #CFE3C8; --grid: #E3EEDF;
  --text: #0D2B22; --muted: #3F6B5C; --accent: #0D2B22;
  --bar: #0D2B22; --track: #C9DDC3; --whisker: #0D2B22;
  --better: #4C8C1F; --worse: #6A55C8;
  color-scheme: light;
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--text);
  font: 15px/1.55 "Schibsted Grotesk", "Noto Sans Bengali", system-ui, sans-serif; }
main { max-width: 1100px; margin: 0 auto; padding: 32px 16px 64px; }
.brand { display: flex; justify-content: space-between; align-items: center; margin-bottom: 28px; }
.mark { color: var(--accent); font-weight: 600; font-size: 14px; letter-spacing: 6px; }
h1, h2 { font-family: Besley, "Noto Sans Bengali", serif; font-weight: 700; }
h1 { font-size: 40px; line-height: 1.1; margin: 0 0 10px; }
h2 { font-size: 24px; margin: 0 0 4px; }
.lead, .sub, .note, .meta { color: var(--muted); margin: 0; }
.lead { font-size: 17px; max-width: 760px; }
.meta { font-size: 13px; margin-top: 8px; }
.sub { font-size: 14px; margin-bottom: 18px; }
.note { font-size: 13px; margin-top: 14px; max-width: 900px; }
section.card { background: var(--surface); border: 1px solid var(--line); border-radius: 14px;
  padding: 24px; margin-top: 28px; }
button { font: inherit; font-weight: 600; border: 1px solid var(--line); background: var(--surface);
  color: var(--text); border-radius: 10px; padding: 8px 14px; min-height: 44px; cursor: pointer; }
button:hover { border-color: var(--accent); }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }

/* Hero */
.hero { display: flex; flex-wrap: wrap; gap: 32px; margin-top: 24px; }
.hero .value { font-size: 52px; font-weight: 600; line-height: 1; font-variant-numeric: proportional-nums; }
.hero .label { color: var(--muted); font-size: 14px; margin-top: 6px; }

/* Win-rate bars */
.bars { --label: 220px; --value: 70px; }
.axis, .row { display: grid; grid-template-columns: var(--label) 1fr var(--value); align-items: center; gap: 12px; }
.axis { color: var(--muted); font-size: 12px; margin-bottom: 4px; }
.axis .ticks { position: relative; height: 16px; }
.axis .ticks span { position: absolute; transform: translateX(-50%); }
.row { min-height: 52px; }
.row .name { font-weight: 600; }
.row .name small { display: block; color: var(--muted); font-weight: 400; font-size: 12px; }
.plot { position: relative; height: 48px; }
.plot .grid { position: absolute; top: 0; bottom: 0; width: 1px; background: var(--grid); }
.plot .coin { position: absolute; top: -4px; bottom: -4px; width: 1px; background: var(--muted); }
.plot .bar { position: absolute; left: 0; top: 6px; height: 20px; background: var(--bar);
  border-radius: 0 4px 4px 0; }
/* whisker sits just under the bar so it reads on any bar colour */
.plot .ci { position: absolute; top: 36px; height: 2px; background: var(--whisker); }
.plot .ci::before, .plot .ci::after { content: ""; position: absolute; top: -4px; width: 2px; height: 10px; background: var(--whisker); }
.plot .ci::before { left: 0; } .plot .ci::after { right: 0; }
.plot .hit { position: absolute; inset: 0; cursor: default; }
.row .val { font-weight: 600; font-variant-numeric: tabular-nums; text-align: right; }

/* Head to head */
.pair { margin-bottom: 20px; }
.pair-head { display: flex; justify-content: space-between; gap: 12px; font-size: 14px; margin-bottom: 6px; }
.pair-head b { font-weight: 600; }
.pair-head span { color: var(--muted); font-variant-numeric: tabular-nums; }
.split { position: relative; display: flex; height: 20px; gap: 2px; }
.split .a { background: var(--bar); border-radius: 4px 0 0 4px; }
.split .b { background: var(--track); border-radius: 0 4px 4px 0; flex: 1; }
.split .coin { position: absolute; left: 50%; top: -4px; bottom: -4px; width: 1px; background: var(--muted); }

/* Category heatmap */
.heat-wrap { overflow-x: auto; }
table { border-collapse: separate; border-spacing: 2px; font-variant-numeric: tabular-nums; }
.heat th { font-size: 12px; text-transform: uppercase; letter-spacing: .08em; color: var(--muted);
  font-weight: 600; padding: 6px 8px; text-align: center; }
.heat th.rowh { text-align: left; text-transform: none; letter-spacing: 0; font-size: 14px; color: var(--text); white-space: nowrap; }
.heat td { min-width: 56px; height: 40px; text-align: center; font-size: 13px; font-weight: 600; border-radius: 4px; }
.heat td.empty { color: var(--muted); font-weight: 400; }
.heat td.few { opacity: .45; }
.legend { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-top: 14px; font-size: 13px; color: var(--muted); }
.ramp { width: 200px; height: 12px; border-radius: 3px; }

/* Data table */
details { margin-top: 18px; }
summary { cursor: pointer; font-weight: 600; min-height: 44px; display: flex; align-items: center; }
.data { width: 100%; border-collapse: collapse; margin-top: 8px; }
.data th, .data td { padding: 8px 10px; border-bottom: 1px solid var(--line); text-align: right; }
.data th:first-child, .data td:first-child { text-align: left; }
.data th { color: var(--muted); font-size: 12px; text-transform: uppercase; letter-spacing: .06em; }

/* Tooltip */
#tip { position: fixed; pointer-events: none; z-index: 10; background: var(--bg); color: var(--text);
  border: 1px solid var(--line); border-radius: 10px; padding: 8px 12px; font-size: 13px;
  box-shadow: 0 6px 24px rgba(0,0,0,.25); max-width: 280px; display: none; }
#tip b { display: block; margin-bottom: 2px; }

@media (max-width: 640px) {
  .bars { --label: 1fr; }
  .axis { grid-template-columns: 1fr var(--value); } .axis > :first-child { display: none; }
  .row { grid-template-columns: 1fr var(--value); }
  .row .name { grid-column: 1 / -1; margin-top: 8px; }
  h1 { font-size: 32px; }
}
</style>
</head>
<body>
<main>
  <div class="brand"><span class="mark">RIVERBORN</span><button id="theme" type="button">Light theme</button></div>
  <h1>Bangla TTS A/B results</h1>
  <p class="lead">Raters heard two voices read the same sentence and picked the one that spoke the expected form better.</p>
  <p class="meta" id="meta"></p>
  <div class="hero" id="hero"></div>

  <section class="card">
    <h2>Win rate</h2>
    <p class="sub">Share of comparisons each model won. The line marks 50%, a coin flip. Whiskers show the 95% confidence range.</p>
    <div class="bars" id="bars"></div>
    <p class="note">Each model only met the models named under it, so compare win rates within a pairing, not across pairings.</p>
    <details>
      <summary>Show the numbers as a table</summary>
      <table class="data" id="dataTable"></table>
    </details>
  </section>

  <section class="card">
    <h2>Head to head</h2>
    <p class="sub">Share of comparisons each side won, pair by pair. The pair's winner is on the left.</p>
    <div id="pairs"></div>
  </section>

  <section class="card">
    <h2>Win rate by category</h2>
    <p class="sub">Green cells are above 50%, violet cells are below. Faded cells have too few comparisons to trust.</p>
    <div class="heat-wrap"><table class="heat" id="heat"></table></div>
    <div class="legend"><span>0%</span><div class="ramp" id="ramp"></div><span>100%</span><span id="fewNote"></span></div>
  </section>
</main>
<div id="tip" role="tooltip"></div>
<script id="data" type="application/json">__DATA__</script>
<script>
const D = JSON.parse(document.getElementById('data').textContent);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pct = v => v == null ? '—' : v.toFixed(1) + '%';
const $ = id => document.getElementById(id);

$('meta').textContent = `${D.board.length} models · ${D.tasks} rated sentences · ${D.source.join(', ')} · built ${D.built}`;

// Hero: the leader of each pairing.
$('hero').innerHTML = D.pairs.map(p => `<div><div class="value">${p.share.toFixed(0)}%</div>
  <div class="label">${esc(p.a)} over ${esc(p.b)}</div></div>`).join('');

// Tooltip shared by every mark (mouse and keyboard focus).
const tip = $('tip');
function showTip(el, html, ev) {
  tip.innerHTML = html; tip.style.display = 'block';
  const r = el.getBoundingClientRect();
  const x = ev && ev.clientX != null ? ev.clientX : r.left + r.width / 2;
  const y = ev && ev.clientY != null ? ev.clientY : r.top;
  const w = tip.offsetWidth, h = tip.offsetHeight;
  tip.style.left = Math.max(8, Math.min(window.innerWidth - w - 8, x + 12)) + 'px';
  tip.style.top = Math.max(8, y - h - 12) + 'px';
}
function bindTip(el, html) {
  el.tabIndex = 0;
  el.setAttribute('aria-label', html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim());
  el.addEventListener('mousemove', e => showTip(el, html, e));
  el.addEventListener('focus', () => showTip(el, html));
  el.addEventListener('mouseleave', () => tip.style.display = 'none');
  el.addEventListener('blur', () => tip.style.display = 'none');
}

// 1. Win-rate bars, 0-100% scale.
const ticks = [0, 25, 50, 75, 100];
$('bars').innerHTML =
  `<div class="axis"><div></div><div class="ticks">${ticks.map(t => `<span style="left:${t}%">${t}%</span>`).join('')}</div><div></div></div>` +
  D.board.map((b, i) => `<div class="row">
    <div class="name">${esc(b.label)}<small>vs ${esc(b.vs.join(', ') || '—')}</small></div>
    <div class="plot">
      ${ticks.filter(t => t !== 50).map(t => `<div class="grid" style="left:${t}%"></div>`).join('')}
      <div class="bar" style="width:${b.rate}%"></div>
      ${b.lo != null ? `<div class="ci" style="left:${b.lo}%;width:${Math.max(b.hi - b.lo, 0.5)}%"></div>` : ''}
      <div class="coin" style="left:50%"></div>
      <div class="hit" data-i="${i}"></div>
    </div>
    <div class="val">${pct(b.rate)}</div>
  </div>`).join('');
document.querySelectorAll('#bars .hit').forEach(el => {
  const b = D.board[+el.dataset.i];
  bindTip(el, `<b>${esc(b.label)}</b>Win rate ${pct(b.rate)} (95% range ${pct(b.lo)} to ${pct(b.hi)})<br>${b.wins} wins, ${b.losses} losses of ${b.n}<br>vs ${esc(b.vs.join(', '))}`);
});

$('dataTable').innerHTML = '<tr><th>Model</th><th>Win rate</th><th>95% range</th><th>Wins</th><th>Losses</th><th>Comparisons</th></tr>' +
  D.board.map(b => `<tr><td>${esc(b.label)}</td><td>${pct(b.rate)}</td><td>${pct(b.lo)} – ${pct(b.hi)}</td><td>${b.wins}</td><td>${b.losses}</td><td>${b.n}</td></tr>`).join('');

// 2. Head to head split bars.
$('pairs').innerHTML = D.pairs.map((p, i) => `<div class="pair">
  <div class="pair-head"><div><b>${esc(p.a)}</b> <span>${p.share.toFixed(0)}%</span></div><div><span>${(100 - p.share).toFixed(0)}%</span> <b>${esc(p.b)}</b></div></div>
  <div class="split" data-i="${i}"><div class="a" style="width:${p.share}%"></div><div class="b"></div><div class="coin"></div></div>
</div>`).join('');
document.querySelectorAll('#pairs .split').forEach(el => {
  const p = D.pairs[+el.dataset.i];
  bindTip(el, `<b>${esc(p.a)} vs ${esc(p.b)}</b>${esc(p.a)} won ${p.aw} of ${p.aw + p.bw} (${p.share.toFixed(1)}%)`);
});

// 3. Category heatmap: diverging around 50%, cell text picks dark or light ink by contrast.
const hex = s => { s = s.trim().replace('#', ''); return [0, 2, 4].map(i => parseInt(s.slice(i, i + 2), 16)); };
const lum = c => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
  return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
const contrast = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
function renderHeat() {
  const css = getComputedStyle(document.documentElement);
  const v = n => hex(css.getPropertyValue(n));
  const surf = v('--surface'), better = v('--better'), worse = v('--worse');
  const inkL = hex('#F2FFEE'), inkDark = hex('#0D2B22');
  const mix = (c, t) => c.map((x, i) => Math.round(surf[i] + (x - surf[i]) * t));
  const fill = r => { const t = Math.min(1, Math.abs(r - 50) / 50) * 0.9; return mix(r >= 50 ? better : worse, t); };
  const rgb = c => `rgb(${c.join(',')})`;
  const ink = c => contrast(c, inkDark) >= contrast(c, inkL) ? '#0D2B22' : '#F2FFEE';
  $('heat').innerHTML = '<tr><th></th>' + D.cats.map(c => `<th>${esc(c)}</th>`).join('') + '</tr>' +
    D.heat.map((row, ri) => `<tr><th class="rowh">${esc(row.label)}</th>${row.cells.map((c, ci) => {
      if (!c) return '<td class="empty">—</td>';
      const f = fill(c.rate);
      return `<td class="${c.n < D.minCount ? 'few' : ''}" data-r="${ri}" data-c="${ci}" style="background:${rgb(f)};color:${ink(f)}">${c.rate.toFixed(0)}</td>`;
    }).join('')}</tr>`).join('');
  document.querySelectorAll('#heat td[data-r]').forEach(el => {
    const row = D.heat[+el.dataset.r], c = row.cells[+el.dataset.c];
    bindTip(el, `<b>${esc(row.label)} · ${esc(c.cat)}</b>Won ${c.wins} of ${c.n} (${c.rate.toFixed(1)}%)${c.n < D.minCount ? '<br>Few comparisons, treat with care' : ''}`);
  });
  $('ramp').style.background = `linear-gradient(90deg, ${rgb(fill(0))}, ${rgb(surf)} 50%, ${rgb(fill(100))})`;
  $('ramp').style.border = `1px solid ${css.getPropertyValue('--line')}`;
  $('fewNote').textContent = `Faded: fewer than ${D.minCount} comparisons`;
}
renderHeat();

// Theme toggle: Riverborn dark by default, light on request (remembered when storage works).
const root = document.documentElement, btn = $('theme');
const applyTheme = t => {
  if (t === 'light') root.dataset.theme = 'light'; else delete root.dataset.theme;
  btn.textContent = t === 'light' ? 'Dark theme' : 'Light theme';
  renderHeat();
};
try { applyTheme(localStorage.getItem('ab-theme')); } catch (e) { applyTheme(null); }
btn.addEventListener('click', () => {
  const next = root.dataset.theme === 'light' ? 'dark' : 'light';
  applyTheme(next);
  try { localStorage.setItem('ab-theme', next); } catch (e) {}
});
</script>
</body>
</html>
"""

Path(args.output).write_text(PAGE.replace("__DATA__", payload), encoding="utf-8")
print(f"Wrote {args.output}: {len(board)} models, {len(pairs)} pairs, {len(cats)} categories")
for b in board:
    print(f"  {b['rank']}. {b['label']:<24} {b['rate']:5.1f}%  ({b['wins']}/{b['n']}, 95% {b['lo']}–{b['hi']})")
