#!/usr/bin/env python3
"""
Guarded remediation: apply a change, then accept it only if the effective
configuration (sshd -T) actually changed. Otherwise roll back and fail closed.

The naive edit is still attempted first, because in the common case it is
correct and minimally invasive. When the effective state does not change, the
guarded fallback prepends a global directive ahead of every Include/Match,
which wins the first-obtained-value rule, and re-checks.
"""

from pathlib import Path

from remediate import set_sshd_directive
from verifiers import effective_value


class UnsafeRemediation(RuntimeError):
    pass


def _prepend_global(config_path, directive, value):
    path = Path(config_path)
    text = path.read_text()
    path.write_text(f"{directive} {value}\n{text}")


def guarded_set(config_path, directive, value, hostkey, backups=None):
    path = Path(config_path)
    original = path.read_text()
    attempts = []

    set_sshd_directive(path, directive, value)
    observed, err = effective_value(path, hostkey)
    attempts.append({"strategy": "in_place_edit", "observed": observed})
    if observed == value:
        return {"ok": True, "attempts": attempts}

    _prepend_global(path, directive, value)
    observed, err = effective_value(path, hostkey)
    attempts.append({"strategy": "prepend_global", "observed": observed})
    if observed == value:
        return {"ok": True, "attempts": attempts}

    path.write_text(original)
    raise UnsafeRemediation(
        f"effective value is {observed!r}, expected {value!r}; rolled back"
    )
