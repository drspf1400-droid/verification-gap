#!/usr/bin/env python3
"""
Apply the naive remediation to every corpus case, then ask four verification
strategies whether the remediation succeeded.

Run under Linux/WSL (needs openssh-server on PATH).

    python3 src/run_experiment.py --hostkey ~/.vg_hostkey
"""

import argparse
import csv
import json
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from remediate import set_sshd_directive  # noqa: E402
from verifiers import (  # noqa: E402
    effective_value,
    v1_first_match,
    v2_last_match,
    v3_syntax_ok,
    v4_effective_state,
)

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
        # Keep absolute Include targets inside the sandbox so the result does
        # not depend on the host's /etc/ssh.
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


def timed(fn, repeats):
    samples = []
    result = None
    for _ in range(repeats):
        start = time.perf_counter()
        result = fn()
        samples.append((time.perf_counter() - start) * 1000.0)
    return result, statistics.median(samples)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default=str(ROOT / "corpus_out"))
    ap.add_argument("--out", default=str(ROOT / "results"))
    ap.add_argument("--hostkey", default=str(Path.home() / ".vg_hostkey"))
    ap.add_argument("--repeats", type=int, default=3)
    args = ap.parse_args()

    corpus = Path(args.corpus)
    if not corpus.exists():
        sys.exit(f"corpus not found: {corpus} (run corpus/generate.py first)")

    hostkey = Path(args.hostkey).expanduser()
    if not hostkey.exists():
        subprocess.run(
            ["ssh-keygen", "-q", "-t", "ed25519", "-f", str(hostkey), "-N", ""],
            check=True,
        )
    hostkey.chmod(0o600)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    cases = sorted(p.parent for p in corpus.rglob("sshd_config"))
    rows = []
    tmp_root = Path(tempfile.mkdtemp(prefix="vg-"))

    for case in cases:
        cid = case.name
        group = case.parent.name
        meta = json.loads((case / "meta.json").read_text())

        work = tmp_root / group / cid
        shutil.copytree(case, work)
        substitute(work)

        cfg = work / "sshd_config"
        gt_before, before_err = effective_value(cfg, hostkey)

        set_sshd_directive(cfg, "PermitRootLogin", "no")

        v1, ms_v1 = timed(lambda: v1_first_match(cfg), args.repeats)
        v2, ms_v2 = timed(lambda: v2_last_match(cfg), args.repeats)
        v3, ms_v3 = timed(lambda: v3_syntax_ok(cfg, hostkey), args.repeats)
        (v4, gt_after, after_err), ms_v4 = timed(
            lambda: v4_effective_state(cfg, hostkey), args.repeats
        )

        rows.append({
            "case": cid,
            "group": group,
            "kind": meta.get("kind") or meta.get("template"),
            "gt_before": gt_before or "",
            "gt_after": gt_after or "",
            "gt_error": after_err or before_err or "",
            "v1": int(bool(v1)),
            "v2": int(bool(v2)),
            "v3": int(bool(v3)),
            "v4": int(bool(v4)),
            "ms_v1": round(ms_v1, 3),
            "ms_v2": round(ms_v2, 3),
            "ms_v3": round(ms_v3, 3),
            "ms_v4": round(ms_v4, 3),
        })

    csv_path = out / "results.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"wrote {csv_path} ({len(rows)} cases)")
    print(f"work dir kept at {tmp_root}")


if __name__ == "__main__":
    main()
