#!/usr/bin/env python3
"""
Four post-remediation verification strategies.

V1  first-match textual check      (the implementation under study)
V2  last-match textual check       (a common "fix" for V1)
V3  syntax-only validation         (sshd -t; what a config linter tells you)
V4  effective-state verification   (sshd -T; the proposed approach)

Ground truth is the value reported by `sshd -T` for the global context,
which is the configuration sshd itself would apply.
"""

import subprocess
from pathlib import Path

DIRECTIVE = "permitrootlogin"


def _lines(path):
    return Path(path).read_text(errors="replace").splitlines()


def _parse_value(text):
    parts = text.split(None, 1)
    if len(parts) != 2:
        return None
    return parts[1].strip()


def _textual(path, mode):
    value = None
    for line in _lines(path):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        parts = stripped.split(None, 1)
        if len(parts) == 2 and parts[0].lower() == DIRECTIVE:
            value = parts[1].strip().lower()
            if mode == "first":
                return value
    return value


def v1_first_match(path):
    return _textual(path, "first") == "no"


def v2_last_match(path):
    return _textual(path, "last") == "no"


def v3_syntax_ok(path, hostkey, timeout=20):
    proc = subprocess.run(
        ["sshd", "-t", "-f", str(path), "-h", str(hostkey)],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    return proc.returncode == 0


def effective_value(path, hostkey, timeout=20):
    """Raw global value of PermitRootLogin according to sshd -T."""
    proc = subprocess.run(
        ["sshd", "-T", "-f", str(path), "-h", str(hostkey)],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if proc.returncode != 0:
        return None, proc.stderr.strip()
    for line in proc.stdout.splitlines():
        parts = line.split(None, 1)
        if len(parts) == 2 and parts[0].lower() == DIRECTIVE:
            return parts[1].strip(), None
    return None, "directive absent from sshd -T output"


def v4_effective_state(path, hostkey):
    value, err = effective_value(path, hostkey)
    return value == "no", value, err
