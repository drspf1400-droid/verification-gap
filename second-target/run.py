#!/usr/bin/env python3
"""
Run the second-target experiment: naive remediation plus textual verification
against `ssh -G` as the effective-state oracle.

Usage: python3 run.py
Output: results.csv, summary.md in this directory.
"""

import csv
import json
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from remediate import set_sshd_directive  # noqa: E402  (same naive algorithm)

DIRECTIVE = "StrictHostKeyChecking"
DESIRED = "yes"

TOKEN = "__CASE_DIR__"


def substitute(case_dir):
    for path in case_dir.rglob("*"):
        if path.is_file():
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            if TOKEN in text:
                path.write_text(
                    text.replace(TOKEN, str(case_dir.resolve())),
                    encoding="utf-8",
                )


def textual_ok(path):
    for line in Path(path).read_text(errors="replace").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        parts = s.split(None, 1)
        if len(parts) == 2 and parts[0].lower() == DIRECTIVE.lower():
            return parts[1].strip().lower() == DESIRED
    return False


def effective(cfg, host="example.com"):
    proc = subprocess.run(
        ["ssh", "-F", str(cfg), "-G", host],
        capture_output=True, text=True, timeout=20,
    )
    if proc.returncode != 0:
        return None, proc.stderr.strip()
    for line in proc.stdout.splitlines():
        parts = line.split(None, 1)
        if len(parts) == 2 and parts[0].lower() == DIRECTIVE.lower():
            return parts[1].strip(), None
    return None, "directive absent"


def main():
    cases = sorted(p.parent for p in (HERE / "corpus2").glob("S*/ssh_config"))
    tmp = Path(tempfile.mkdtemp(prefix="vg2-"))
    rows = []

    for case in cases:
        work = tmp / case.name
        shutil.copytree(case, work)
        substitute(work)
        # ssh refuses configuration files that are writable by others; the
        # corpus may live on a shared filesystem with permissive modes.
        for path in work.rglob("*"):
            path.chmod(0o700 if path.is_dir() else 0o600)
        cfg = work / "ssh_config"
        cfg.chmod(0o600)

        before, _ = effective(cfg)
        set_sshd_directive(cfg, DIRECTIVE, DESIRED)

        t = time.perf_counter()
        v1 = textual_ok(cfg)
        ms1 = (time.perf_counter() - t) * 1000

        t = time.perf_counter()
        after, err = effective(cfg)
        ms4 = (time.perf_counter() - t) * 1000

        rows.append({
            "case": case.name,
            "group": case.parent.name and json.loads(
                (case / "meta.json").read_text())["group"],
            "kind": json.loads((case / "meta.json").read_text())["kind"],
            "before": before or "",
            "after": after or "",
            "error": err or "",
            "v1": int(bool(v1)),
            "v4": int(after == "true"),
            "ms_v1": round(ms1, 3),
            "ms_v4": round(ms4, 3),
        })

    with (HERE / "results.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    valid = [r for r in rows if r["after"] and not r["error"]]
    failed = [r for r in valid if r["after"] != "true"]
    fp = sum(1 for r in failed if r["v1"] == 1)
    tp = sum(1 for r in valid if r["after"] == "true" and r["v1"] == 1)
    fn = sum(1 for r in valid if r["after"] == "true" and r["v1"] == 0)
    tn = len(failed) - fp

    md = [
        "# Second target: ssh_config",
        "",
        f"- cases: {len(rows)}",
        f"- usable: {len(valid)}",
        f"- effective change failed: {len(failed)}",
        f"- false successes (textual said yes, effective not true): "
        f"{fp}/{len(failed)}",
        f"- accuracy of textual check: "
        f"{(tp + tn) / len(valid) * 100:.1f}%",
        f"- V4 (ssh -G) false successes: "
        f"{sum(1 for r in failed if r['v4'] == 1)}/{len(failed)}",
        f"- mean latency: textual "
        f"{statistics.mean(r['ms_v1'] for r in valid):.2f} ms, "
        f"ssh -G {statistics.mean(r['ms_v4'] for r in valid):.2f} ms",
        "",
        "| Group | Cases | Failed | False successes |",
        "|---|---|---|---|",
    ]
    for g in sorted({r["group"] for r in valid}):
        rs = [r for r in valid if r["group"] == g]
        f = [r for r in rs if r["after"] != "true"]
        md.append(f"| {g} | {len(rs)} | {len(f)} | "
                  f"{sum(1 for r in f if r['v1'] == 1)}/{len(f)} |")

    (HERE / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
