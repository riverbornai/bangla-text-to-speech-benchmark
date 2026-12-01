#!/usr/bin/env python3
"""Generate labeling_config_ab.xml (Label Studio): ONE A/B choice across the audios.

Shows every audio player, then a single radio question with one option per
audio ("Audio 1 is Better", "Audio 2 is Better", ...). Hotkeys 1..N pick the option and
Label Studio displays them as [1], [2]. The saved value is the audio number
("1", "2", ...), so it maps to model{N} in tasks.json.
The number of audios is read from tasks.json (audio1..audioN keys).
Options sit side by side (layout="inline") with a wide gap so they are hard to
mis-click; use --gap / --font-size to tune, or --vertical to stack them.
Writes only labeling_config_ab.xml.

Usage:
    python3 make_config_ab.py
    python3 make_config_ab.py --question "Which audio is more natural?" --optional
    python3 make_config_ab.py --choice-text "Audio {i} is more natural"
"""
import argparse, json, os, re
from xml.sax.saxutils import quoteattr

here = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("--tasks", default=os.path.join(here, "tasks.json"))
ap.add_argument("--models", type=int, default=None, help="number of audios; default = detect from --tasks")
ap.add_argument("--question", default="Which audio speaks the expected form better?")
ap.add_argument("--choice-text", default="Audio {i} is Better",
                help='text of each option; {i} is the audio number (explicit wording avoids mis-clicks)')
ap.add_argument("--gap", type=int, default=96, help="horizontal space in px between the radio options")
ap.add_argument("--font-size", type=int, default=18, help="option text size in px")
ap.add_argument("--vertical", action="store_true", help="stack options vertically instead of side by side")
ap.add_argument("--out", default=os.path.join(here, "labeling_config_ab.xml"))
ap.add_argument("--optional", action="store_true")
args = ap.parse_args()

n = args.models
if n is None:
    with open(args.tasks, encoding="utf-8") as f:
        first = json.load(f)[0]["data"]
    n = len([k for k in first if re.fullmatch(r"audio\d+", k)])
    assert 1 <= n <= 9, f"need 1-9 audioN fields in {args.tasks}, found {n}"

req = "false" if args.optional else "true"
parts = [
    '<View>',
    '  <Header value="Sentence"/>',
    '  <Text name="text" value="$text"/>',
    '  <Header value="Expected spoken form"/>',
    '  <Text name="spoken_form" value="$spoken_form"/>',
    '  <Header value="Accepted variants"/>',
    '  <Text name="accepted_variants" value="$accepted_variants"/>',
]
for i in range(1, n + 1):
    parts += [f'  <Header value="Audio {i}"/>', f'  <Audio name="audio{i}" value="$audio{i}"/>']
# Point the question at ONE object: Label Studio only saves a Choices answer
# reliably when toName names a single object, so the question targets the text.
to = "text"
layout = "" if args.vertical else ' layout="inline"'
if not args.vertical:
    # Label Studio class names: lsf-choices_layout_inline > lsf-choice__item > label
    parts += [
        '  <Style>',
        f'    .lsf-choices_layout_inline {{ display: flex; flex-wrap: wrap; gap: {args.gap}px; margin-top: 12px; }}',
        '    .lsf-choices_layout_inline .lsf-choice__item { margin: 0 !important; }',
        f'    .lsf-choices_layout_inline .lsf-choice__item label {{ font-size: {args.font_size}px; }}',
        '  </Style>',
    ]
parts += [
    f'  <Header value={quoteattr(args.question)}/>',
    f'  <Choices name="preference" toName="{to}" choice="single-radio"{layout} required="{req}">',
]
for i in range(1, n + 1):
    parts.append(f'    <Choice value={quoteattr(args.choice_text.format(i=i))} alias="{i}" hotkey="{i}"/>')
parts += ['  </Choices>', '</View>']

with open(args.out, "w", encoding="utf-8") as f:
    f.write("\n".join(parts) + "\n")
print(f"Wrote {args.out} ({n} audios, single choice, hotkeys 1-{n})")
