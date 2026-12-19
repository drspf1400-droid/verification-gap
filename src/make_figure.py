#!/usr/bin/env python3
"""
Render two publication-style bar charts as SVG, without external plotting
libraries.

    python3 src/make_figure.py

Output: results/fig_verification_gap.svg
"""

import csv
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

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

W, H = 960, 420
BAR_H = 30
GAP = 14
LEFT = 250


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def bar_chart(counts, title, out):
    maxv = max(v for _, v, _t in counts) or 1
    top = 70
    width = W - LEFT - 60
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}" font-family="DejaVu Sans, Arial, sans-serif">',
        f'<rect width="{W}" height="{H}" fill="white"/>',
        f'<text x="{LEFT}" y="36" font-size="18" font-weight="bold">'
        f'{esc(title)}</text>',
    ]
    for i, (label, value, total) in enumerate(counts):
        y = top + i * (BAR_H + GAP)
        frac = value / maxv
        parts.append(
            f'<text x="{LEFT - 12}" y="{y + 20}" font-size="14" '
            f'text-anchor="end">{esc(label)}</text>'
        )
        parts.append(
            f'<rect x="{LEFT}" y="{y}" width="{width}" height="{BAR_H}" '
            f'fill="#eceff1"/>'
        )
        parts.append(
            f'<rect x="{LEFT}" y="{y}" width="{max(1, width * frac)}" '
            f'height="{BAR_H}" fill="#2f6fb3"/>'
        )
        parts.append(
            f'<text x="{LEFT + width * frac + 10}" y="{y + 20}" '
            f'font-size="14">{value}/{total}</text>'
        )
    parts.append(
        f'<line x1="{LEFT}" y1="{top - 6}" x2="{LEFT}" '
        f'y2="{top + len(counts) * (BAR_H + GAP)}" stroke="#90a4ae"/>'
    )
    parts.append("</svg>")
    out.write_text("\n".join(parts), encoding="utf-8")


def main():
    rows = list(csv.DictReader((RESULTS / "results.csv").open(encoding="utf-8")))
    rows = [r for r in rows if r["gt_after"] and not r["gt_error"]]

    buckets = defaultdict(list)
    for r in rows:
        buckets[CLASSES.get(r["kind"], "Control (no trap)")].append(r)

    counts = []
    for name in ORDER:
        rs = buckets.get(name, [])
        if not rs:
            continue
        failed = sum(1 for r in rs if r["gt_after"] != "no")
        counts.append((name, failed, len(rs)))

    out = RESULTS / "fig_verification_gap.svg"
    bar_chart(
        counts,
        "Effective configuration unchanged after naive remediation, by failure class",
        out,
    )
    print(f"wrote {out}")

    summary = json.loads((RESULTS / "summary.json").read_text())
    m = summary["methods"]
    method_counts = [
        ("V1 first-match text", m["v1"]["fp"], m["v1"]["fp"] + m["v1"]["tn"]),
        ("V2 last-match text", m["v2"]["fp"], m["v2"]["fp"] + m["v2"]["tn"]),
        ("V3 syntax only (sshd -t)", m["v3"]["fp"], m["v3"]["fp"] + m["v3"]["tn"]),
        ("V4 effective state (sshd -T)", m["v4"]["fp"],
         m["v4"]["fp"] + m["v4"]["tn"]),
    ]
    out2 = RESULTS / "fig_false_success.svg"
    bar_chart(method_counts, "False successes reported by each verifier", out2)
    print(f"wrote {out2}")


if __name__ == "__main__":
    main()
