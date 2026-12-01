#!/usr/bin/env python3
"""Build stt-leaderboard.html: TTS intelligibility scored with Saaras v4 transcripts.

Reads audio_stt_saaras_v4.json (JSON Lines from speech-to-text.py). For every clip
it compares the Saaras transcript (`speech_to_text`) with the expected reading and
reports character error rate (CER, primary) and word error rate (WER) per TTS model,
per category, and per item. Lower is better.

Scoring
- Normalization (both sides): Unicode NFC, style tags like [warmly] or <sigh> removed,
  punctuation (incl. । and ॥) removed, Bangla digits mapped to 0-9, lowercase,
  whitespace collapsed. CER ignores spaces (Bangla spacing varies a lot).
- References: Saaras writes numbers as digits ("৫০০ টাকা"), while `spoken_form`
  spells them out ("পাঁচশো টাকা"). So each clip is scored against its closest
  acceptable reference: spoken_form, each accepted variant, and the original text.
  "CER (spoken form)" scores against spoken_form only, for comparison.
- Aggregates are corpus level: total edits / total reference characters.
- Rows without a transcript (no audio) are listed as missing and not scored.

Caveat: this measures how well ONE speech recognizer understands each voice. It
does not capture naturalness, and English words written in Bangla script by Saaras
(e.g. "থ্যাঙ্ক ইউ") still count as errors against an English reference.

Usage:
    python3 build_stt_leaderboard.py
    python3 build_stt_leaderboard.py -i audio_stt_saaras_v4.json -o stt-leaderboard.html
"""
import argparse
import json
import re
import unicodedata
from collections import defaultdict
from datetime import datetime
from pathlib import Path

here = Path(__file__).parent
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("-i", "--input", default=here / "audio_stt_saaras_v4.json")
ap.add_argument("-o", "--output", default=here / "stt-leaderboard.html")
ap.add_argument("--json-out", default=here / "stt-results.json",
                help="also write the scores (no per-clip rows) as JSON, used by make_plots.py")
args = ap.parse_args()

# ---------------------------------------------------------------- normalization
BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
TAGS = re.compile(r"\[[^\]]*\]|<[^>]*>")
PUNCT = re.compile(r"[।॥.,!?;:'\"“”‘’()\[\]{}…/\\|*_~`@#^&+=<>-]|[–—]")


def normalize(text):
    t = unicodedata.normalize("NFC", text or "")
    t = TAGS.sub(" ", t).translate(BN_DIGITS).lower()
    t = PUNCT.sub(" ", t)
    return re.sub(r"\s+", " ", t).strip()


def edits(a, b):
    """Levenshtein distance between two sequences (strings or word lists)."""
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def score(ref, hyp):
    """(char edits, ref chars, word edits, ref words) after normalization."""
    r, h = normalize(ref), normalize(hyp)
    rc, hc = r.replace(" ", ""), h.replace(" ", "")
    rw, hw = r.split(), h.split()
    return edits(rc, hc), len(rc), edits(rw, hw), len(rw)


def references(row):
    """Acceptable readings: spoken form, accepted variants, original text."""
    refs = [("spoken form", row.get("spoken_form"))]
    variants = row.get("accepted_variants") or []
    if isinstance(variants, str):
        variants = variants.split("|")
    refs += [("accepted variant", v) for v in variants if v and not v.strip().endswith("...")]
    refs.append(("original text", row.get("text")))
    return [(name, t) for name, t in refs if t and normalize(t)]


def category(row):
    return row.get("category") or (row["item_id"].split("-")[1] if row["item_id"].count("-") >= 2 else "OTHER")


# ---------------------------------------------------------------- scoring
rows = [json.loads(l) for l in Path(args.input).read_text(encoding="utf-8").splitlines() if l.strip()]

models = {}                                   # run_id -> label
tot = defaultdict(lambda: [0, 0, 0, 0, 0, 0])  # run_id -> ce, cn, we, wn, strict_ce, strict_cn
by_cat = defaultdict(lambda: [0, 0])          # (run_id, cat) -> ce, cn
counts = defaultdict(lambda: {"scored": 0, "missing": 0, "perfect": 0})
items = []

for r in rows:
    rid = r["run_id"]
    models[rid] = f"{r.get('provider', '')} · {r.get('model', '')}".strip(" ·") or rid
    cat = category(r)
    hyp = r.get("speech_to_text")
    if hyp is None:
        counts[rid]["missing"] += 1
        continue
    refs = references(r)
    if not refs:
        continue
    scored = [(name, ref, score(ref, hyp)) for name, ref in refs]
    best_name, best_ref, (ce, cn, we, wn) = min(scored, key=lambda s: s[2][0] / max(s[2][1], 1))
    sce, scn = scored[0][2][:2] if scored[0][0] == "spoken form" else (ce, cn)
    t = tot[rid]
    t[0] += ce; t[1] += cn; t[2] += we; t[3] += wn; t[4] += sce; t[5] += scn
    by_cat[(rid, cat)][0] += ce
    by_cat[(rid, cat)][1] += cn
    counts[rid]["scored"] += 1
    counts[rid]["perfect"] += ce == 0
    items.append({"m": rid, "id": r["item_id"], "c": cat, "cer": round(ce / max(cn, 1), 4),
                  "ref": best_ref, "rk": best_name, "hyp": hyp, "txt": r.get("text", "")})


def pct(e, n):
    return round(100 * e / n, 2) if n else None


board = []
for rid, (ce, cn, we, wn, sce, scn) in tot.items():
    c = counts[rid]
    board.append({"model": rid, "label": models[rid], "cer": pct(ce, cn), "wer": pct(we, wn),
                  "cer_strict": pct(sce, scn), "scored": c["scored"], "missing": c["missing"],
                  "perfect": round(100 * c["perfect"] / max(c["scored"], 1), 1)})
board.sort(key=lambda b: (b["cer"] is None, b["cer"]))
for i, b in enumerate(board, 1):
    b["rank"] = i

cats = sorted({c for _, c in by_cat})
heat = {b["model"]: {c: pct(*by_cat[(b["model"], c)]) if (b["model"], c) in by_cat else None for c in cats}
        for b in board}
cat_avg = {c: pct(sum(by_cat[(m, c)][0] for m in models if (m, c) in by_cat),
                  sum(by_cat[(m, c)][1] for m in models if (m, c) in by_cat)) for c in cats}

data = {"board": board, "cats": cats, "heat": heat, "catAvg": cat_avg, "items": items,
        "labels": models, "source": Path(args.input).name,
        "built": datetime.now().strftime("%Y-%m-%d %H:%M"), "rows": len(rows)}
payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

# ---------------------------------------------------------------- page
PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Riverborn STT Leaderboard</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Besley:wght@600;700&family=Schibsted+Grotesk:wght@400;600&family=Noto+Sans+Bengali:wght@400;600&display=swap" rel="stylesheet">
<style>
/* Riverborn palette: deep green ground, lime accent, mint secondary, off-white text.
   Dark is the brand default; the Theme button switches to the light variant. */
:root {
  --bg: #0D2B22; --surface: #123A2E; --chip: #1A4A3C; --line: #24564A;
  --text: #F2FFEE; --muted: #9FCEBE; --accent: #D4F53C; --bar: #D4F53C;
  --good: #D4F53C; --bad: #FF9A7A; --heat: 212, 245, 60; --on-heat: #0D2B22;
  color-scheme: dark;
}
:root[data-theme="light"] {
  --bg: #F2FFEE; --surface: #FFFFFF; --chip: #E3F2DC; --line: #CFE3C8;
  --text: #0D2B22; --muted: #3F6B5C; --accent: #0D2B22; --bar: #0D2B22;
  --good: #2B7A3D; --bad: #B4432F; --heat: 13, 43, 34; --on-heat: #F2FFEE;
  color-scheme: light;
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--text);
  font: 15px/1.55 "Schibsted Grotesk", "Noto Sans Bengali", system-ui, sans-serif; }
main { max-width: 1100px; margin: 0 auto; padding: 32px 16px 64px; }
.brand { display: flex; justify-content: space-between; align-items: center; margin-bottom: 28px; }
.brand .mark { color: var(--accent); font-weight: 600; font-size: 14px; letter-spacing: 6px; }
h1, h2 { font-family: Besley, "Noto Sans Bengali", serif; font-weight: 700; color: var(--text); }
h1 { font-size: 40px; line-height: 1.1; margin: 0 0 10px; }
h2 { font-size: 24px; margin: 48px 0 14px; }
p.lead, .meta, .note { color: var(--muted); margin: 0; }
p.lead { font-size: 17px; max-width: 760px; }
.meta { margin-top: 8px; font-size: 13px; }
.note { font-size: 13px; margin-top: 10px; max-width: 900px; }
.card { background: var(--surface); border: 1px solid var(--line); border-radius: 14px; overflow-x: auto; }
table { border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; }
th, td { padding: 10px 14px; text-align: left; border-bottom: 1px solid var(--line); white-space: nowrap; }
th { font-size: 12px; text-transform: uppercase; letter-spacing: .08em; color: var(--muted); font-weight: 600; }
tr:last-child td { border-bottom: 0; }
td.num, th.num { text-align: right; }
.rank { font-family: Besley, serif; font-weight: 700; font-size: 18px; width: 40px; color: var(--accent); }
.model small { display: block; color: var(--muted); font-size: 12px; }
.bar { position: relative; min-width: 160px; }
.bar span { position: absolute; left: 14px; top: 50%; height: 8px; transform: translateY(-50%);
  background: var(--bar); border-radius: 4px; }
.bar b { position: relative; font-weight: 600; }
.heat td { text-align: center; font-size: 13px; }
.heat td.model, .heat th:first-child { text-align: left; }
.heat td.hot { color: var(--on-heat); font-weight: 600; }
.controls { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }
select, input { font: inherit; padding: 8px 12px; border: 1px solid var(--line); border-radius: 10px;
  background: var(--surface); color: var(--text); min-height: 44px; }
input { flex: 1 1 200px; }
input::placeholder { color: var(--muted); }
.items td { white-space: normal; vertical-align: top; }
.items td.txt { min-width: 220px; }
.items .ref { color: var(--muted); font-size: 12px; }
.pill { display: inline-block; padding: 1px 9px; border-radius: 999px; background: var(--chip); color: var(--muted); font-size: 12px; }
.cer-0 { color: var(--good); font-weight: 600; }
.cer-hi { color: var(--bad); font-weight: 600; }
button { font: inherit; font-weight: 600; border: 1px solid var(--line); background: var(--surface); color: var(--text);
  border-radius: 10px; padding: 8px 14px; min-height: 44px; cursor: pointer; }
button:hover { border-color: var(--accent); }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
</style>
</head>
<body>
<main>
  <div class="brand"><span class="mark">RIVERBORN</span><button id="theme" type="button">Light theme</button></div>
  <h1>Bangla TTS intelligibility</h1>
  <p class="lead">Each TTS clip transcribed by Sarvam Saaras v4 and compared with the expected reading. Lower error is better.</p>
  <p class="meta" id="meta"></p>

  <h2>Leaderboard</h2>
  <div class="card"><table id="board"></table></div>
  <p class="note">CER is the character error rate against the closest acceptable reading (spoken form, accepted variants or original text), ignoring spaces and punctuation. "CER (spoken form)" uses the spoken form only, so numbers written as digits count as errors there. Perfect is the share of clips with zero character errors.</p>

  <h2>CER by category</h2>
  <div class="card"><table class="heat" id="heat"></table></div>
  <p class="note">Darker cells mean more errors. Categories with numbers, dates or English words are where recognition and reference conventions differ most.</p>

  <h2>Per clip</h2>
  <div class="controls">
    <select id="fModel"><option value="">All models</option></select>
    <select id="fCat"><option value="">All categories</option></select>
    <select id="fSort"><option value="worst">Worst first</option><option value="best">Best first</option><option value="id">By item</option></select>
    <input id="fText" type="search" placeholder="Search item, text or transcript">
  </div>
  <div class="card"><table class="items" id="items"></table></div>
  <p class="note" id="itemsNote"></p>
</main>
<script id="data" type="application/json">__DATA__</script>
<script>
const D = JSON.parse(document.getElementById('data').textContent);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt = v => v == null ? '—' : v.toFixed(1) + '%';

document.getElementById('meta').textContent =
  `${D.board.length} models · ${D.rows} clips · source ${D.source} · built ${D.built}`;

// Leaderboard
const maxCer = Math.max(...D.board.map(b => b.cer || 0), 1);
document.getElementById('board').innerHTML =
  '<tr><th>#</th><th>Model</th><th>CER</th><th class="num">WER</th><th class="num">CER (spoken form)</th><th class="num">Perfect</th><th class="num">Scored</th></tr>' +
  D.board.map(b => `<tr>
    <td class="rank">${b.rank}</td>
    <td class="model">${esc(b.label)}<small>${esc(b.model)}</small></td>
    <td class="bar"><span style="width:${(b.cer || 0) / maxCer * 120}px"></span><b style="padding-left:${(b.cer || 0) / maxCer * 120 + 8}px">${fmt(b.cer)}</b></td>
    <td class="num">${fmt(b.wer)}</td>
    <td class="num">${fmt(b.cer_strict)}</td>
    <td class="num">${b.perfect.toFixed(0)}%</td>
    <td class="num">${b.scored}${b.missing ? ` <span class="pill">${b.missing} missing</span>` : ''}</td>
  </tr>`).join('');

// Heatmap
const allHeat = Object.values(D.heat).flatMap(o => Object.values(o)).filter(v => v != null);
const hMax = Math.max(...allHeat, 1);
const cell = v => {
  if (v == null) return '<td>—</td>';
  // Two shade bands so the number stays readable (>= 4.5:1) in both themes:
  // lower half 0.08-0.30 with normal text, upper half 0.70-0.92 with inverted text.
  const r = v / hMax, hot = r > 0.5;
  const a = hot ? 0.70 + 0.44 * (r - 0.5) : 0.08 + 0.44 * r;
  return `<td class="${hot ? 'hot' : ''}" style="background: rgba(var(--heat), ${a.toFixed(2)})">${v.toFixed(1)}</td>`;
};
document.getElementById('heat').innerHTML =
  '<tr><th>Model</th>' + D.cats.map(c => `<th>${esc(c)}</th>`).join('') + '</tr>' +
  D.board.map(b => `<tr><td class="model">${esc(b.label)}</td>${D.cats.map(c => cell(D.heat[b.model][c])).join('')}</tr>`).join('') +
  `<tr><td class="model"><b>All models</b></td>${D.cats.map(c => cell(D.catAvg[c])).join('')}</tr>`;

// Per clip explorer
const fModel = document.getElementById('fModel'), fCat = document.getElementById('fCat');
D.board.forEach(b => fModel.insertAdjacentHTML('beforeend', `<option value="${esc(b.model)}">${esc(b.label)}</option>`));
D.cats.forEach(c => fCat.insertAdjacentHTML('beforeend', `<option>${esc(c)}</option>`));
const LIMIT = 300;
function renderItems() {
  const m = fModel.value, c = fCat.value, q = document.getElementById('fText').value.trim().toLowerCase();
  const sort = document.getElementById('fSort').value;
  let list = D.items.filter(i => (!m || i.m === m) && (!c || i.c === c) &&
    (!q || (i.id + ' ' + i.ref + ' ' + i.hyp + ' ' + i.txt).toLowerCase().includes(q)));
  list.sort(sort === 'best' ? (a, b) => a.cer - b.cer : sort === 'id' ? (a, b) => a.id.localeCompare(b.id) || a.m.localeCompare(b.m) : (a, b) => b.cer - a.cer);
  const shown = list.slice(0, LIMIT);
  document.getElementById('items').innerHTML =
    '<tr><th>Item</th><th>Model</th><th class="num">CER</th><th>Expected (closest reading)</th><th>Saaras v4 heard</th></tr>' +
    shown.map(i => `<tr>
      <td>${esc(i.id)}<br><span class="pill">${esc(i.c)}</span></td>
      <td>${esc(D.labels[i.m] || i.m)}</td>
      <td class="num ${i.cer === 0 ? 'cer-0' : i.cer >= 0.3 ? 'cer-hi' : ''}">${(100 * i.cer).toFixed(0)}%</td>
      <td class="txt">${esc(i.ref)}<div class="ref">${esc(i.rk)}</div></td>
      <td class="txt">${esc(i.hyp)}</td>
    </tr>`).join('');
  document.getElementById('itemsNote').textContent =
    `${list.length} clips match` + (list.length > LIMIT ? `, showing the first ${LIMIT}. Narrow the filters to see more.` : '.');
}
['fModel', 'fCat', 'fSort'].forEach(id => document.getElementById(id).addEventListener('change', renderItems));
document.getElementById('fText').addEventListener('input', renderItems);
renderItems();

// Theme toggle: Riverborn dark by default, light on request (remembered when storage works)
const root = document.documentElement, btn = document.getElementById('theme');
const applyTheme = t => {
  if (t === 'light') root.dataset.theme = 'light'; else delete root.dataset.theme;
  btn.textContent = t === 'light' ? 'Dark theme' : 'Light theme';
};
try { applyTheme(localStorage.getItem('stt-theme')); } catch (e) { applyTheme(null); }
btn.addEventListener('click', () => {
  const next = root.dataset.theme === 'light' ? 'dark' : 'light';
  applyTheme(next);
  try { localStorage.setItem('stt-theme', next); } catch (e) {}
});
</script>
</body>
</html>
"""

Path(args.output).write_text(PAGE.replace("__DATA__", payload), encoding="utf-8")
Path(args.json_out).write_text(json.dumps({k: v for k, v in data.items() if k != "items"},
                                          ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"Wrote {args.output}: {len(board)} models, {len(items)} scored clips")
for b in board:
    print(f"  {b['rank']}. {b['model']:<15} CER {b['cer']}%  WER {b['wer']}%  (spoken form {b['cer_strict']}%)")
