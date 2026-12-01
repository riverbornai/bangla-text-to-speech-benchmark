#!/usr/bin/env python3
"""Generate labeling_config_radio.xml (Label Studio).

Default mode "ab": every audio player is shown, then ONE radio question with
one option per audio ("Audio 1 is Better", "Audio 2 is Better", ...). Options
sit side by side with a wide gap (hard to mis-click), and extra space is left
below them so the last row is never hidden behind Label Studio's bottom bar.
Hotkeys 1..N pick the option (shown as [1], [2]). The saved value is the audio
number ("1", "2", ...), which maps to model{N} in tasks.json.

Mode "per-audio": a Correct/Incorrect radio under each audio (saved "1" / "0"),
laid out horizontally the same way.

The number of audios is read from tasks.json (audio1..audioN keys).
Writes only labeling_config_radio.xml.

Usage:
    python3 make_config_radio.py
    python3 make_config_radio.py --gap 140 --font-size 20 --bottom-space 160
    python3 make_config_radio.py --vertical
    python3 make_config_radio.py --mode per-audio --label1 Correct --label0 Incorrect
"""
import argparse, json, os, re
from xml.sax.saxutils import quoteattr

here = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("--tasks", default=os.path.join(here, "tasks.json"), help="tasks file used to count audioN fields")
ap.add_argument("--models", type=int, default=None, help="number of audios; default = detect from --tasks")
ap.add_argument("--mode", choices=["ab", "per-audio"], default="ab")
ap.add_argument("--question", default="Which audio speaks the expected form better?")
ap.add_argument("--choice-text", default="Audio {i} is Better", help="ab mode: option text; {i} = audio number")
ap.add_argument("--label1", default="Correct", help="per-audio mode: display text for value 1")
ap.add_argument("--label0", default="Incorrect", help="per-audio mode: display text for value 0")
ap.add_argument("--gap", type=int, default=96, help="horizontal space in px between options")
ap.add_argument("--font-size", type=int, default=18, help="option text size in px")
ap.add_argument("--bottom-space", type=int, default=120, help="empty space in px under the options (stops clipping by the bottom bar)")
ap.add_argument("--vertical", action="store_true", help="stack options instead of side by side")
ap.add_argument("--out", default=os.path.join(here, "labeling_config_radio.xml"))
ap.add_argument("--optional", action="store_true", help="don't require an answer")
args = ap.parse_args()

n = args.models
if n is None:
    with open(args.tasks, encoding="utf-8") as f:
        first = json.load(f)[0]["data"]
    n = len([k for k in first if re.fullmatch(r"audio\d+", k)])
    assert n >= 1, f"no audioN fields found in {args.tasks}"
if args.mode == "ab":
    assert n <= 9, "ab mode uses single-digit hotkeys, so at most 9 audios"

req = "false" if args.optional else "true"
layout = "" if args.vertical else ' layout="inline"'
parts = [
    '<View>',
    '  <Header value="Sentence"/>',
    '  <Text name="text" value="$text"/>',
    '  <Header value="Expected spoken form"/>',
    '  <Text name="spoken_form" value="$spoken_form"/>',
    '  <Header value="Accepted variants"/>',
    '  <Text name="accepted_variants" value="$accepted_variants"/>',
]
# Label Studio classes: lsf-choices(_layout_inline) > lsf-choice__item > label
style = [
    '  <Style>',
    f'    .lsf-choices {{ margin-bottom: {args.bottom_space}px; }}',
]
if not args.vertical:
    style += [
        f'    .lsf-choices_layout_inline {{ display: flex; flex-wrap: wrap; gap: {args.gap}px; margin-top: 12px; }}',
        '    .lsf-choices_layout_inline .lsf-choice__item { margin: 0 !important; }',
    ]
style += [
    f'    .lsf-choice__item label {{ font-size: {args.font_size}px; }}',
    '  </Style>',
]
parts += style

if args.mode == "ab":
    for i in range(1, n + 1):
        parts += [f'  <Header value="Audio {i}"/>', f'  <Audio name="audio{i}" value="$audio{i}"/>']
    to = ",".join(f"audio{i}" for i in range(1, n + 1))
    parts += [
        f'  <Header value={quoteattr(args.question)}/>',
        f'  <Choices name="preference" toName="{to}" choice="single-radio"{layout} required="{req}">',
    ]
    for i in range(1, n + 1):
        parts.append(f'    <Choice value={quoteattr(args.choice_text.format(i=i))} alias="{i}" hotkey="{i}"/>')
    parts.append('  </Choices>')
else:
    parts.append(f'  <Header value={quoteattr(args.question)}/>')
    for i in range(1, n + 1):
        parts += [
            f'  <Header value="Audio {i}"/>',
            f'  <Audio name="audio{i}" value="$audio{i}"/>',
            f'  <Choices name="rating{i}" toName="audio{i}" choice="single-radio"{layout} required="{req}">',
            f'    <Choice value={quoteattr(args.label1)} alias="1"/>',
            f'    <Choice value={quoteattr(args.label0)} alias="0"/>',
            '  </Choices>',
        ]
parts.append('</View>')

with open(args.out, "w", encoding="utf-8") as f:
    f.write("\n".join(parts) + "\n")
print(f"Wrote {args.out} (mode={args.mode}, {n} audios, {'vertical' if args.vertical else 'horizontal'})")
