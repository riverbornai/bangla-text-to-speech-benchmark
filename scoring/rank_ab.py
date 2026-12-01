#!/usr/bin/env python3
"""Rank TTS models from Label Studio A/B exports ("which audio is better").

Each task shows audio1..audioN, made by model1..modelN (order shuffled per task).
The rater picks one audio in the `preference` choice (labeling_config_ab.xml).
The picked model gets a win; every other model in that task gets a loss.
Models are ranked by win rate = wins / comparisons, per category and overall,
plus a head-to-head table for every pair of models.

Several exports can be combined, e.g. gemini-vs-elevenlabs + sarvam-vs-soniox.
Note: win rates are only directly comparable between models that met each other;
check the head-to-head table.

Usage:
    python3 rank_ab.py -i gemini-elevenabs.json sarvam-soniox.json
    python3 rank_ab.py -i gemini-elevenabs.json -c ABR        # one category
    python3 rank_ab.py -i a.json b.json -o rankings_ab.json   # write JSON
Then embed it in the UI page:
    python3 build_rankings_ui.py -i rankings_ab.json -o rankings_ui.html
"""
import argparse
import json
import re
import sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path


def picked_index(res):
    """Audio number the rater picked, from a choices result, or None.

    Exports store the choice text ("Audio 2 is Better"); the alias ("2") is used
    if present. Either way the audio number is the first number in it.
    """
    if res.get("type") != "choices":
        return None
    choices = res.get("value", {}).get("choices") or []
    if len(choices) != 1:
        return None
    m = re.search(r"\d+", str(choices[0]))
    return int(m.group()) if m else None


def collect(tasks, question):
    """Return per-category counts and a summary of what was skipped."""
    wins = defaultdict(lambda: defaultdict(int))     # cat -> model -> wins
    games = defaultdict(lambda: defaultdict(int))    # cat -> model -> comparisons
    h2h = defaultdict(lambda: [0, 0])                # (a, b) sorted -> [a wins, b wins]
    task_counts = defaultdict(int)
    skipped = defaultdict(int)

    for task in tasks:
        data = task.get("data", {})
        cat = data.get("category", "UNKNOWN")
        models = {int(m.group(1)): v for k, v in data.items()
                  if (m := re.fullmatch(r"model(\d+)", k)) and v}
        # A task can carry more than one annotation when a rater reopened and
        # redid it (e.g. after submitting blank); use only the most recent one
        # so a re-annotated task is not double-counted.
        counted = False
        for ann in sorted(task.get("annotations", []),
                           key=lambda a: a.get("created_at", ""), reverse=True):
            if ann.get("was_cancelled"):
                skipped["cancelled annotation"] += 1
                continue
            if not ann.get("result"):
                skipped["submitted with no answer"] += 1
                continue
            picks = [picked_index(r) for r in ann["result"]
                     if r.get("from_name") == question and r.get("type") == "choices"]
            picks = [p for p in picks if p is not None]
            if len(picks) != 1:
                skipped[f"no single '{question}' choice"] += 1
                continue
            winner = models.get(picks[0])
            if winner is None:
                skipped["picked audio has no model field"] += 1
                continue
            counted = True
            for model in models.values():
                games[cat][model] += 1
                if model == winner:
                    wins[cat][model] += 1
            for other in models.values():
                if other == winner:
                    continue
                a, b = sorted((winner, other))
                h2h[(a, b)][0 if winner == a else 1] += 1
            break
        if counted:
            task_counts[cat] += 1
    return wins, games, h2h, task_counts, skipped


def rank(wins, games):
    rows = [
        {
            "model": m,
            "win_rate": round(wins.get(m, 0) / n, 3),
            "wins": wins.get(m, 0),
            "losses": n - wins.get(m, 0),
            "n": n,
        }
        for m, n in games.items() if n
    ]
    rows.sort(key=lambda r: (-r["win_rate"], -r["n"], r["model"]))
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    return rows


def print_table(title, rows, tasks):
    print(f"\n=== {title} ({tasks} tasks) ===")
    print(f"{'#':<3} {'Model':<18} {'Win %':>6} {'Wins':>5} {'Losses':>7} {'N':>5}")
    for r in rows:
        print(f"{r['rank']:<3} {r['model']:<18} {100 * r['win_rate']:>5.1f}% "
              f"{r['wins']:>5} {r['losses']:>7} {r['n']:>5}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-i", "--input", nargs="+", required=True, help="one or more Label Studio JSON exports")
    p.add_argument("-c", "--category", help="e.g. ABR, CUR, DOM (case-insensitive). Omit for all.")
    p.add_argument("-q", "--question", default="preference",
                   help="name of the Choices tag in the labeling config (default: preference)")
    p.add_argument("--json", action="store_true", help="print JSON to stdout instead of tables")
    p.add_argument("-o", "--output", help="write JSON to this file (e.g. rankings_ab.json)")
    args = p.parse_args()

    tasks = []
    for path in args.input:
        tasks += json.loads(Path(path).read_text(encoding="utf-8"))
    wins, games, h2h, task_counts, skipped = collect(tasks, args.question)

    for reason, n in skipped.items():
        print(f"warning: skipped {n} annotations: {reason}", file=sys.stderr)
    if not games:
        sys.exit("No usable A/B answers found. Check that the export has annotation results "
                 f"and that the Choices tag is named '{args.question}' (use -q to change it).")

    if args.category:
        cat = args.category.upper()
        if cat not in games:
            sys.exit(f"Unknown category '{args.category}'. Available: {', '.join(sorted(games))}")
        selected = [cat]
    else:
        selected = sorted(games)

    result = {
        "source": [Path(x).name for x in args.input],
        "metric": "win_rate",
        "categories": {c: {"tasks": task_counts[c], "ranking": rank(wins[c], games[c])} for c in selected},
    }
    if not args.category:
        all_wins, all_games = defaultdict(int), defaultdict(int)
        for c in selected:
            for m, n in games[c].items():
                all_games[m] += n
                all_wins[m] += wins[c].get(m, 0)
        result["overall"] = {"tasks": sum(task_counts[c] for c in selected), "ranking": rank(all_wins, all_games)}
        result["head_to_head"] = [
            {"model_a": a, "model_b": b, "a_wins": w[0], "b_wins": w[1],
             "a_win_rate": round(w[0] / (w[0] + w[1]), 3)}
            for (a, b), w in sorted(h2h.items()) if sum(w)
        ]

    if args.output:
        Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {args.output}", file=sys.stderr)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif not args.output:
        for c, block in result["categories"].items():
            print_table(c, block["ranking"], block["tasks"])
        if "overall" in result:
            print_table("OVERALL", result["overall"]["ranking"], result["overall"]["tasks"])
            print("\n=== HEAD TO HEAD ===")
            for h in result["head_to_head"]:
                print(f"{h['model_a']:<18} {h['a_wins']:>4} - {h['b_wins']:<4} {h['model_b']}")
            met = {m for h in result["head_to_head"] for m in (h["model_a"], h["model_b"])}
            unmet = [f"{a} vs {b}" for a, b in combinations(sorted(met), 2)
                     if (a, b) not in h2h or not sum(h2h[(a, b)])]
            if unmet:
                print(f"\nnote: never compared directly: {', '.join(unmet)}")


if __name__ == "__main__":
    main()
