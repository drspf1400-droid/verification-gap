#!/usr/bin/env python3
"""
Turn results/results.csv into the tables used in the paper.

    python3 src/analyze.py
"""

import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

METHODS = [
    ("v1", "V1 first-match text"),
    ("v2", "V2 last-match text"),
    ("v3", "V3 syntax only (sshd -t)"),
    ("v4", "V4 effective state (sshd -T)"),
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
    "crlf": "Formatting variations",
    "tab_separated": "Formatting variations",
    "multi_space": "Formatting variations",
    "leading_space": "Formatting variations",
    "inline_comment": "Formatting variations",
    "quoted_value": "Formatting variations",
    "uppercase_value": "Formatting variations",
    "noise": "Formatting variations",
    "no_trailing_newline": "Formatting variations",
    "commented_indented": "Formatting variations",
    "real_world": "Real-world sample",
}

ORDER = [
    "Include precedence",
    "Match shadowing",
    "Duplicate directives",
    "Formatting variations",
    "Control (no trap)",
    "Real-world sample",
]


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - margin), min(1.0, centre + margin))


def load():
    with (RESULTS / "results.csv").open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def valid_rows(rows):
    return [r for r in rows if r["gt_after"] and not r["gt_error"]]


def is_true(cell):
    return cell == "1"


def analyse(rows, key):
    failed = [r for r in rows if r["gt_after"] != "no"]
    succeeded = [r for r in rows if r["gt_after"] == "no"]

    fp = sum(1 for r in failed if is_true(r[key]))
    tn = len(failed) - fp
    tp = sum(1 for r in succeeded if is_true(r[key]))
    fn = len(succeeded) - tp

    return {
        "n": len(rows),
        "fp": fp, "tn": tn, "tp": tp, "fn": fn,
        "fsr": fp / len(failed) if failed else 0.0,
        "fsr_ci": wilson(fp, len(failed)),
        "ffr": fn / len(succeeded) if succeeded else 0.0,
        "accuracy": (tp + tn) / len(rows) if rows else 0.0,
        "ms": mean(float(r[f"ms_{key}"]) for r in rows) if rows else 0.0,
    }


def table(stats):
    lines = [
        "| Method | False-success (95% CI) | False-failure | Accuracy | Mean latency |",
        "|---|---|---|---|---|",
    ]
    for key, label in METHODS:
        s = stats[key]
        lo, hi = s["fsr_ci"]
        lines.append(
            f"| {label} | {s['fp']}/{s['fp'] + s['tn']} "
            f"({s['fsr'] * 100:.1f}%, {lo * 100:.1f}-{hi * 100:.1f}%) "
            f"| {s['fn']}/{s['fn'] + s['tp']} ({s['ffr'] * 100:.1f}%) "
            f"| {s['accuracy'] * 100:.1f}% | {s['ms']:.2f} ms |"
        )
    return "\n".join(lines)


def group_table(all_rows, rows):
    lines = [
        "| Group | Cases | Rejected by oracle | Usable | Effective change failed | V1 false-success |",
        "|---|---|---|---|---|---|",
    ]
    by_group = defaultdict(list)
    for r in all_rows:
        by_group[r["group"]].append(r)
    for g in sorted(by_group):
        rs = by_group[g]
        good = [r for r in rs if r["gt_after"] and not r["gt_error"]]
        failed = [r for r in good if r["gt_after"] != "no"]
        v1 = sum(1 for r in failed if is_true(r["v1"]))
        lines.append(
            f"| {g} | {len(rs)} | {len(rs) - len(good)} | {len(good)} | "
            f"{len(failed)} | {v1}/{len(failed)} |"
        )
    return "\n".join(lines)


def class_table(rows):
    lines = [
        "| Failure class | Cases | Effective change failed | Naive verification said OK |",
        "|---|---|---|---|",
    ]
    buckets = defaultdict(list)
    for r in rows:
        buckets[CLASSES.get(r["kind"], "Control (no trap)")].append(r)
    for name in ORDER:
        rs = buckets.get(name, [])
        if not rs:
            continue
        failed = [r for r in rs if r["gt_after"] != "no"]
        ok = sum(1 for r in failed if is_true(r["v1"]))
        lines.append(f"| {name} | {len(rs)} | {len(failed)} | {ok} |")
    return "\n".join(lines)


def kind_table(rows):
    lines = [
        "| Corpus template | Cases | Effective change failed | Naive verification said OK |",
        "|---|---|---|---|",
    ]
    kinds = defaultdict(list)
    for r in rows:
        kinds[r["kind"]].append(r)
    for k in sorted(kinds):
        rs = kinds[k]
        failed = [r for r in rs if r["gt_after"] != "no"]
        ok = sum(1 for r in failed if is_true(r["v1"]))
        lines.append(f"| {k} | {len(rs)} | {len(failed)} | {ok} |")
    return "\n".join(lines)


def main():
    all_rows = load()
    rows = valid_rows(all_rows)
    stats = {key: analyse(rows, key) for key, _ in METHODS}

    print(f"cases: {len(all_rows)}  usable: {len(rows)}  "
          f"rejected: {len(all_rows) - len(rows)}")
    print()
    print(table(stats))
    print()
    print(group_table(all_rows, rows))
    print()
    print(class_table(rows))

    payload = {
        "cases_total": len(all_rows),
        "cases_valid": len(rows),
        "cases_rejected": len(all_rows) - len(rows),
        "methods": {
            k: {kk: vv for kk, vv in v.items() if kk != "fsr_ci"}
            | {"fsr_ci": list(v["fsr_ci"])}
            for k, v in stats.items()
        },
    }
    (RESULTS / "summary.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )

    guarded_path = RESULTS / "guarded_summary.json"
    guarded = (
        json.loads(guarded_path.read_text(encoding="utf-8"))
        if guarded_path.exists() else None
    )

    rejected = [r for r in all_rows if r["gt_error"]]

    md = [
        "# Verification Gap - summary",
        "",
        f"- cases: {len(all_rows)}",
        f"- usable after `sshd -T`: {len(rows)}",
        f"- rejected by the oracle: {len(rejected)}",
        f"- naive remediation left the effective setting unchanged: "
        f"{stats['v1']['fp']}",
        "",
        "## Verification methods",
        "",
        table(stats),
        "",
        "## By corpus group",
        "",
        group_table(all_rows, rows),
        "",
        "## By failure class",
        "",
        class_table(rows),
        "",
        "### Raw corpus templates",
        "",
        kind_table(rows),
    ]
    if guarded:
        md += [
            "",
            "## Guarded remediation (proposed)",
            "",
            f"- cases: {guarded['cases']}",
            f"- silent successes: {guarded['silent_success']}",
            f"- fail-closed refusals: {guarded['fail_closed']}",
        ]
    if rejected:
        md += ["", "## Cases rejected by the oracle", ""]
        for r in rejected:
            md.append(f"- {r['case']}: {r['gt_error'].splitlines()[0]}")

    (RESULTS / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\nwrote {RESULTS / 'summary.md'}")


if __name__ == "__main__":
    main()
