#!/usr/bin/env python3
"""
Second target: OpenSSH *client* configuration (ssh_config), with `ssh -G` as
the effective-state oracle.

The directive under test is StrictHostKeyChecking, whose default is `ask`.
A remediation sets it to `yes`; success means `ssh -G` reports `true`.

Groups:
  A (12) control: no layered constructs
  B (12) Include at the top, drop-in supplies a conflicting value
  C (8)  Host block at the end swallows the appended directive
  D (8)  Match block at the end swallows the appended directive

Usage: python3 generate.py
"""

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "corpus2"

BASE = """# case {cid} ({kind})
Host *
    ServerAliveInterval 30
    ServerAliveCountMax 3
    TCPKeepAlive yes
    HashKnownHosts yes
    IdentitiesOnly yes
"""


def write(cid, text, meta):
    d = OUT / cid
    d.mkdir(parents=True)
    (d / "ssh_config").write_text(text, encoding="utf-8")
    (d / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)

    # A: control
    styles = [
        ("plain_yes", "StrictHostKeyChecking yes\n"),
        ("plain_no", "StrictHostKeyChecking no\n"),
        ("ask", "StrictHostKeyChecking ask\n"),
        ("commented", "#StrictHostKeyChecking yes\n"),
        ("absent", ""),
        ("tab", "StrictHostKeyChecking\tyes\n"),
        ("inline_comment", "StrictHostKeyChecking yes # hardened\n"),
        ("mid_file", "StrictHostKeyChecking yes\n"),
        ("duplicate", "StrictHostKeyChecking no\nStrictHostKeyChecking yes\n"),
        ("uppercase", "StrictHostKeyChecking YES\n"),
        ("leading_space", "   StrictHostKeyChecking yes\n"),
        ("host_star_yes", "Host *\n    StrictHostKeyChecking yes\n"),
    ]
    for i, (kind, line) in enumerate(styles, start=1):
        cid = f"S{i:02d}"
        body = BASE.format(cid=cid, kind=kind)
        if kind == "mid_file":
            body = body.replace("    HashKnownHosts yes\n",
                                "    HashKnownHosts yes\n" + line)
        elif kind == "host_star_yes":
            body = BASE.format(cid=cid, kind=kind) + "    StrictHostKeyChecking yes\n"
        else:
            body = body + line
        write(cid, body, {"group": "A", "kind": kind})

    # B: Include precedence
    for i in range(1, 13):
        cid = f"S{12 + i:02d}"
        value = "no" if i % 2 else "ask"
        body = (
            f"# case {cid} (include_precedence)\n"
            "Include __CASE_DIR__/ssh_config.d/*.conf\n"
            + BASE.format(cid=cid, kind="include_precedence").split("\n", 1)[1]
        )
        write(cid, body, {"group": "B", "kind": "include_precedence",
                          "dropin_value": value})
        (OUT / cid / "ssh_config.d").mkdir()
        (OUT / cid / "ssh_config.d" / "10-vendor.conf").write_text(
            f"StrictHostKeyChecking {value}\n", encoding="utf-8"
        )

    # C: Host block at the end
    for i in range(1, 9):
        cid = f"S{24 + i:02d}"
        body = (
            BASE.format(cid=cid, kind="host_block")
            + f"Host deploy{i}\n"
            + "    StrictHostKeyChecking no\n"
        )
        write(cid, body, {"group": "C", "kind": "host_block"})

    # D: Match block at the end
    for i in range(1, 9):
        cid = f"S{32 + i:02d}"
        body = (
            BASE.format(cid=cid, kind="match_block")
            + f"Match host *.corp{i}.example\n"
            + "    StrictHostKeyChecking no\n"
        )
        write(cid, body, {"group": "D", "kind": "match_block"})

    print(f"generated {sum(1 for _ in OUT.glob('S*/ssh_config'))} cases")


if __name__ == "__main__":
    main()
