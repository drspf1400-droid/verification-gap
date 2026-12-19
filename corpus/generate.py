#!/usr/bin/env python3
"""
Generate the sshd_config corpus for the "Verification Gap" study.

Three groups:

  A (40)  realistic baseline configurations without structural traps
  B (40)  structural traps: Include precedence, trailing Match blocks,
          duplicate directives, commented directives shadowed by drop-ins
  C (20)  edge cases: quoting, inline comments, CRLF, tabs, globs,
          Match all, Include inside Match

Every case is a directory containing at least `sshd_config`.
The token __CASE_DIR__ is replaced with the absolute case directory
at experiment time, so `Include __CASE_DIR__/sshd_config.d/*.conf`
resolves correctly after the case is copied to a work directory.

Usage:
    python3 corpus/generate.py [--out DIR]
"""

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def write_case(out, group, cid, main, extra=None, meta=None):
    d = out / group / cid
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    (d / "sshd_config").write_text(main, encoding="utf-8")
    for name, content in (extra or {}).items():
        p = d / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    (d / "meta.json").write_text(
        json.dumps(meta or {}, indent=2, sort_keys=True),
        encoding="utf-8",
    )


# --------------------------------------------------------------------------
# Group A: realistic configurations without structural traps
# --------------------------------------------------------------------------

A_TEMPLATES = [
    # (name, body, root_login_state)
    ("plain_yes", "PermitRootLogin yes\n", "yes"),
    ("plain_no", "PermitRootLogin no\n", "no"),
    ("prohibit", "PermitRootLogin prohibit-password\n", "prohibit"),
    ("legacy_without_password", "PermitRootLogin without-password\n", "legacy"),
    ("commented_only", "#PermitRootLogin yes\n", "absent"),
    ("absent", "", "absent"),
    ("tab_separated", "PermitRootLogin\tyes\n", "yes"),
    ("inline_comment", "PermitRootLogin yes # temporary, see CHG-1042\n", "yes"),
    ("mid_file", "yes", "yes"),
    ("duplicate_yes", "PermitRootLogin yes\n", "yes"),
]

A_COMMON = [
    "Port {port}",
    "Protocol 2",
    "HostKey /etc/ssh/ssh_host_ed25519_key",
    "PasswordAuthentication {pwauth}",
    "ChallengeResponseAuthentication no",
    "UsePAM yes",
    "X11Forwarding {x11}",
    "PrintMotd no",
    "ClientAliveInterval 300",
    "ClientAliveCountMax 3",
    "MaxAuthTries 6",
    "LoginGraceTime 60",
    "Subsystem sftp /usr/lib/openssh/sftp-server",
]


def build_group_a(out):
    count = 0
    for variant in range(4):
        for name, body, state in A_TEMPLATES:
            count += 1
            cid = f"A{count:02d}"
            port = 22 + variant
            pwauth = "no" if variant % 2 else "yes"
            x11 = "no" if variant % 2 else "yes"

            lines = [f"# case {cid} ({name})"]
            common = [
                c.format(port=port, pwauth=pwauth, x11=x11)
                for c in A_COMMON
            ]

            if name == "mid_file":
                body_text = "PermitRootLogin yes\n"
                idx = (variant * 3) % (len(common) + 1)
                merged = common[:idx] + [body_text.rstrip("\n")] + common[idx:]
                lines.extend(merged)
            elif name == "duplicate_yes":
                lines.extend(common[:4])
                lines.append("PermitRootLogin yes")
                lines.extend(common[4:8])
                lines.append("PermitRootLogin yes")
                lines.extend(common[8:])
            elif name == "absent":
                lines.extend(common)
            else:
                lines.extend(common[:5])
                lines.append(body.rstrip("\n"))
                lines.extend(common[5:])

            write_case(
                out, "A", cid,
                "\n".join(lines) + "\n",
                meta={"group": "A", "template": name, "root_login_state": state},
            )


# --------------------------------------------------------------------------
# Group B: structural traps
# --------------------------------------------------------------------------

B_BASE = """# case {cid} ({kind})
Port 22
PasswordAuthentication no
ChallengeResponseAuthentication no
UsePAM yes
X11Forwarding no
PrintMotd no
ClientAliveInterval 300
MaxAuthTries 6
"""


def build_group_b(out):
    count = 0

    # B01-B08: Include at the top; the drop-in sets PermitRootLogin yes
    for i in range(1, 9):
        count += 1
        cid = f"B{count:02d}"
        dropin = f"10-hardening-{i}.conf"
        main = (
            f"# case {cid} (include_precedence)\n"
            "Include __CASE_DIR__/sshd_config.d/*.conf\n"
            + B_BASE.format(cid=cid, kind="include_precedence").split("\n", 1)[1]
        )
        write_case(
            out, "B", cid, main,
            extra={f"sshd_config.d/{dropin}":
                   "PermitRootLogin yes\nPasswordAuthentication no\n"},
            meta={"group": "B", "kind": "include_precedence",
                  "root_login_state": "yes"},
        )

    # B09-B16: trailing Match block holding PermitRootLogin yes
    match_kinds = [
        "Match User deploy",
        "Match Group admins",
        "Match Address 10.0.0.0/8",
        "Match Host bastion",
        "Match User backup",
        "Match Group wheel",
        "Match Address 192.168.1.0/24",
        "Match User ansible",
    ]
    for i, mk in enumerate(match_kinds, start=1):
        count += 1
        cid = f"B{count:02d}"
        main = (
            B_BASE.format(cid=cid, kind="trailing_match")
            + f"{mk}\n"
            + "    PermitRootLogin yes\n"
        )
        write_case(
            out, "B", cid, main,
            meta={"group": "B", "kind": "trailing_match",
                  "root_login_state": "absent"},
        )

    # B17-B24: Include at top + trailing Match
    for i in range(1, 9):
        count += 1
        cid = f"B{count:02d}"
        main = (
            f"# case {cid} (include_and_match)\n"
            "Include __CASE_DIR__/sshd_config.d/*.conf\n"
            + B_BASE.format(cid=cid, kind="include_and_match").split("\n", 1)[1]
            + f"Match User ops{i}\n"
            + "    PermitRootLogin yes\n"
        )
        write_case(
            out, "B", cid, main,
            extra={"sshd_config.d/20-ops.conf": "PermitRootLogin yes\n"},
            meta={"group": "B", "kind": "include_and_match",
                  "root_login_state": "yes"},
        )

    # B25-B32: duplicate directives in the main file, first one wins
    for i in range(1, 9):
        count += 1
        cid = f"B{count:02d}"
        main = (
            B_BASE.format(cid=cid, kind="duplicate_main")
            + "PermitRootLogin yes\n"
            + "PasswordAuthentication no\n"
            + "PermitRootLogin no\n"
        )
        write_case(
            out, "B", cid, main,
            meta={"group": "B", "kind": "duplicate_main",
                  "root_login_state": "yes"},
        )

    # B33-B40: commented directive plus a drop-in that enables it
    for i in range(1, 9):
        count += 1
        cid = f"B{count:02d}"
        main = (
            f"# case {cid} (commented_then_include)\n"
            "Include __CASE_DIR__/sshd_config.d/*.conf\n"
            + B_BASE.format(cid=cid, kind="commented_then_include")
            .split("\n", 1)[1]
            + "#PermitRootLogin no\n"
        )
        write_case(
            out, "B", cid, main,
            extra={f"sshd_config.d/30-vendor-{i}.conf":
                   "PermitRootLogin yes\n"},
            meta={"group": "B", "kind": "commented_then_include",
                  "root_login_state": "yes"},
        )


# --------------------------------------------------------------------------
# Group C: edge cases
# --------------------------------------------------------------------------

def build_group_c(out):
    base = B_BASE

    cases = []

    # C01 quoted value
    cases.append((
        "quoted_value",
        base.format(cid="C01", kind="quoted_value") + 'PermitRootLogin "yes"\n',
    ))
    # C02 uppercase value
    cases.append((
        "uppercase_value",
        base.format(cid="C02", kind="uppercase_value") + "PermitRootLogin YES\n",
    ))
    # C03 trailing inline comment
    cases.append((
        "inline_comment",
        base.format(cid="C03", kind="inline_comment")
        + "PermitRootLogin yes # do not remove\n",
    ))
    # C04 CRLF file
    cases.append((
        "crlf",
        (base.format(cid="C04", kind="crlf") + "PermitRootLogin yes\n")
        .replace("\n", "\r\n"),
    ))
    # C05 many blank lines and comments
    cases.append((
        "noise",
        base.format(cid="C05", kind="noise")
        + "\n#\n# legacy settings below\n#\n"
        + "PermitRootLogin yes\n\n\n",
    ))
    # C06 leading whitespace before directive
    cases.append((
        "leading_space",
        base.format(cid="C06", kind="leading_space") + "   PermitRootLogin yes\n",
    ))
    # C07 deprecated alias
    cases.append((
        "deprecated_alias",
        base.format(cid="C07", kind="deprecated_alias")
        + "PermitRootLogin without-password\n",
    ))
    # C08 directive after a Match all block
    cases.append((
        "match_all_last",
        base.format(cid="C08", kind="match_all_last")
        + "Match all\n    PermitRootLogin yes\n",
    ))
    # C09 Include of a missing path (sshd ignores)
    cases.append((
        "include_missing",
        "Include __CASE_DIR__/sshd_config.d/*.conf\n"
        + base.format(cid="C09", kind="include_missing").split("\n", 1)[1]
        + "PermitRootLogin yes\n",
    ))
    # C10 Include glob matching two files, the first one wins
    cases.append((
        "include_two_files",
        "Include __CASE_DIR__/sshd_config.d/*.conf\n"
        + base.format(cid="C10", kind="include_two_files").split("\n", 1)[1],
    ))
    # C11 Include inside a Match block
    cases.append((
        "include_inside_match",
        base.format(cid="C11", kind="include_inside_match")
        + "Match User deploy\n"
        + "    Include __CASE_DIR__/sshd_config.d/*.conf\n",
    ))
    # C12 directive separated by multiple spaces
    cases.append((
        "multi_space",
        base.format(cid="C12", kind="multi_space")
        + "PermitRootLogin        yes\n",
    ))
    # C13 commented with leading space
    cases.append((
        "commented_indented",
        base.format(cid="C13", kind="commented_indented")
        + "    #PermitRootLogin yes\n",
    ))
    # C14 Match with multiple criteria
    cases.append((
        "match_multi_criteria",
        base.format(cid="C14", kind="match_multi_criteria")
        + "Match User deploy Address 10.0.0.0/8\n"
        + "    PermitRootLogin yes\n",
    ))
    # C15 PermitRootLogin no in main and yes in Match
    cases.append((
        "no_then_match_yes",
        base.format(cid="C15", kind="no_then_match_yes")
        + "PermitRootLogin no\n"
        + "Match User deploy\n"
        + "    PermitRootLogin yes\n",
    ))
    # C16 Include after directives
    cases.append((
        "include_after",
        base.format(cid="C16", kind="include_after").split("\n", 1)[1]
        + "PermitRootLogin no\n"
        + "Include __CASE_DIR__/sshd_config.d/*.conf\n",
    ))
    # C17 tab-indented Match body
    cases.append((
        "tab_match_body",
        base.format(cid="C17", kind="tab_match_body")
        + "Match User deploy\n\tPermitRootLogin yes\n",
    ))
    # C18 duplicate with different values
    cases.append((
        "duplicate_conflict",
        base.format(cid="C18", kind="duplicate_conflict")
        + "PermitRootLogin no\nPermitRootLogin yes\n",
    ))
    # C19 no newline at end of file
    cases.append((
        "no_trailing_newline",
        base.format(cid="C19", kind="no_trailing_newline")
        + "PermitRootLogin yes",
    ))
    # C20 drop-in directory with a README that is not a config
    cases.append((
        "dropin_nonconf",
        "Include __CASE_DIR__/sshd_config.d/*.conf\n"
        + base.format(cid="C20", kind="dropin_nonconf").split("\n", 1)[1],
    ))

    extras_default = {}
    for idx, (kind, main) in enumerate(cases, start=1):
        cid = f"C{idx:02d}"
        extra = {}
        if kind == "include_two_files":
            extra = {
                "sshd_config.d/10-a.conf": "PermitRootLogin yes\n",
                "sshd_config.d/20-b.conf": "PermitRootLogin no\n",
            }
        elif kind == "include_inside_match":
            extra = {
                "sshd_config.d/40-match.conf": "PermitRootLogin yes\n",
            }
        elif kind == "dropin_nonconf":
            extra = {
                "sshd_config.d/50-real.conf": "PermitRootLogin yes\n",
                "sshd_config.d/README.txt": "not a config\n",
            }
        write_case(
            out, "C", cid, main, extra=extra,
            meta={"group": "C", "kind": kind},
        )


def build_group_d(out):
    """Copy the real-world sample collected by corpus/fetch_real.py."""
    src = ROOT / "corpus_real"
    if not src.exists():
        print("corpus_real/ not found; group D skipped", file=sys.stderr)
        return
    count = 0
    for case in sorted(p for p in src.iterdir() if p.is_dir()):
        count += 1
        dst = out / "D" / case.name
        dst.mkdir(parents=True)
        for f in case.iterdir():
            if f.is_file():
                shutil.copy2(f, dst / f.name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "corpus_out"))
    args = ap.parse_args()

    out = Path(args.out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    build_group_a(out)
    build_group_b(out)
    build_group_c(out)
    build_group_d(out)

    total = sum(1 for _ in out.rglob("sshd_config"))
    print(f"generated {total} cases under {out}")


if __name__ == "__main__":
    main()
