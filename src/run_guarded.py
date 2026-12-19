#!/usr/bin/env python3
"""
Evaluate the guarded remediation on the same corpus.

For every case the guarded strategy must leave the effective setting at "no"
or refuse the change (fail closed). Any silent success is a defect.
"""

import argparse
import csv
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from guarded_remediate import UnsafeRemediation, guarded_set  # noqa: E402
from verifiers import effective_value  # noqa: E402

ROOT = HERE.parent
TOKEN = "__CASE_DIR__"


def substitute(case_dir):
    sandbox_etc = case_dir / "etc" / "ssh"
    sandbox_etc.mkdir(parents=True, exist_ok=True)
    for path in case_dir.rglob("*"):
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        changed = text.replace(TOKEN, str(case_dir.resolve()))
        lines = []
        for line in changed.splitlines(keepends=True):
            stripped = line.lstrip()
            if stripped.lower().startswith("include") and "/etc/ssh/" in line:
                line = line.replace(
                    "/etc/ssh/", str(sandbox_etc.resolve()) + "/"
                )
            lines.append(line)
        changed = "".join(lines)
        if changed != text:
            path.write_text(changed, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default=str(ROOT / "corpus_out"))
    ap.add_argument("--out", default=str(ROOT / "results"))
    ap.add_argument("--hostkey", default=str(Path.home() / ".vg_hostkey"))
    args = ap.parse_args()

    hostkey = Path(args.hostkey).expanduser()
    hostkey.chmod(0o600)

    corpus = Path(args.corpus)
    tmp_root = Path(tempfile.mkdtemp(prefix="vg-guarded-"))

    rows = []
    for case in sorted(p.parent for p in corpus.rglob("sshd_config")):
        work = tmp_root / case.parent.name / case.name
        shutil.copytree(case, work)
        substitute(work)
        cfg = work / "sshd_config"

        refused = False
        strategy = ""
        try:
            outcome = guarded_set(cfg, "PermitRootLogin", "no", hostkey)
            strategy = outcome["attempts"][-1]["strategy"]
        except UnsafeRemediation:
            refused = True
            strategy = "refused"

        value, err = effective_value(cfg, hostkey)
        rows.append({
            "case": case.name,
            "group": case.parent.name,
            "refused": int(refused),
            "strategy": strategy,
            "effective_after": value or "",
            "silent_success": int(value not in (None, "no")),
        })

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "guarded.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    silent = [r for r in rows if r["silent_success"]]
    refused = [r for r in rows if r["refused"]]
    print(f"cases: {len(rows)}")
    print(f"silent successes (tool claims ok, effective not 'no'): {len(silent)}")
    print(f"fail-closed refusals: {len(refused)}")
    for r in silent:
        print("  SILENT:", r["case"], r["effective_after"])

    (out / "guarded_summary.json").write_text(
        json.dumps(
            {
                "cases": len(rows),
                "silent_success": len(silent),
                "fail_closed": len(refused),
            },
            indent=2,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
