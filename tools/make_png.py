#!/usr/bin/env python3
"""
Render the two result figures as PNG (for embedding in the DOCX).

Runs on Windows or Linux; needs Pillow and a TrueType font.

    python tools/make_png.py
"""

import csv
import json
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
PAPER = ROOT / "paper"

FONT_CANDIDATES = [
    "C:/Windows/Fonts/arial.ttf",
    "C:/Windows/Fonts/segoeui.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]

CLASSES = {
    "include_precedence": "Include precedence",
    "include_and_match": "Include precedence",
    "commented_then_include": "Include precedence",
    "include_two_files": "Include precedence",
    "dropin_nonconf": "Include precedence",
    "include_after": "Include precedence",
    "include_missing": "Include precedence",
    "trailing_match": "Match shadowing",
    "include_inside_match": "Match shadowing",
    "match_multi_criteria": "Match shadowing",
    "tab_match_body": "Match shadowing",
    "match_all_last": "Match shadowing",
    "no_then_match_yes": "Match shadowing",
    "duplicate_main": "Duplicate directives",
    "duplicate_conflict": "Duplicate directives",
    "duplicate_yes": "Duplicate directives",
    "crlf": "Formatting",
    "tab_separated": "Formatting",
    "multi_space": "Formatting",
    "leading_space": "Formatting",
    "inline_comment": "Formatting",
    "quoted_value": "Formatting",
    "uppercase_value": "Formatting",
    "noise": "Formatting",
    "no_trailing_newline": "Formatting",
    "commented_indented": "Formatting",
    "real_world": "Real-world sample",
}

ORDER = ["Include precedence", "Match shadowing", "Duplicate directives",
         "Formatting", "Control (no trap)", "Real-world sample"]

W, H = 1800, 820
LEFT = 470
BAR_H = 62
GAP = 26
TOP = 150


def font(size, bold=False):
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def draw_chart(counts, title, out):
    height = TOP + len(counts) * (BAR_H + GAP) + 70
    img = Image.new("RGB", (W, height), "white")
    d = ImageDraw.Draw(img)
    f_title = font(34, True)
    f_label = font(27)
    f_value = font(26)

    d.text((LEFT, 48), title, fill="#111111", font=f_title)

    maxv = max(v for _, v, _t in counts) or 1
    width = W - LEFT - 170

    for i, (label, value, total) in enumerate(counts):
        y = TOP + i * (BAR_H + GAP)
        frac = value / maxv
        d.text((LEFT - 22, y + 14), label, fill="#111111",
               font=f_label, anchor="ra")
        d.rectangle([LEFT, y, LEFT + width, y + BAR_H], fill="#eceff1")
        d.rectangle([LEFT, y, LEFT + max(2, int(width * frac)), y + BAR_H],
                    fill="#2f6fb3")
        d.text((LEFT + width + 18, y + 14), f"{value}/{total}",
               fill="#111111", font=f_value, anchor="la")

    d.line([LEFT, TOP - 10, LEFT, TOP + len(counts) * (BAR_H + GAP) - GAP + 10],
           fill="#90a4ae", width=2)
    img.save(out, dpi=(300, 300))
    print(f"wrote {out}")


def main():
    rows = list(csv.DictReader((RESULTS / "results.csv").open(encoding="utf-8")))
    rows = [r for r in rows if r["gt_after"] and not r["gt_error"]]
    buckets = defaultdict(list)
    for r in rows:
        buckets[CLASSES.get(r["kind"], "Control (no trap)")].append(r)

    class_counts = []
    for name in ORDER:
        rs = buckets.get(name, [])
        if not rs:
            continue
        failed = sum(1 for r in rs if r["gt_after"] != "no")
        class_counts.append((name, failed, len(rs)))

    draw_chart(
        class_counts,
        "Effective configuration unchanged, by failure class",
        PAPER / "fig_verification_gap.png",
    )

    m = json.loads((RESULTS / "summary.json").read_text())["methods"]
    method_counts = [
        ("V1 first-match text", m["v1"]["fp"], m["v1"]["fp"] + m["v1"]["tn"]),
        ("V2 last-match text", m["v2"]["fp"], m["v2"]["fp"] + m["v2"]["tn"]),
        ("V3 syntax only (sshd -t)", m["v3"]["fp"], m["v3"]["fp"] + m["v3"]["tn"]),
        ("V4 effective state (sshd -T)", m["v4"]["fp"],
         m["v4"]["fp"] + m["v4"]["tn"]),
    ]
    draw_chart(
        method_counts,
        "False successes reported by each verifier",
        PAPER / "fig_false_success.png",
    )


if __name__ == "__main__":
    main()
