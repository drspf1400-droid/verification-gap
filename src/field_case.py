#!/usr/bin/env python3
"""
Field case: reproduce the defect on the stock sshd_config shipped by the
host distribution, rather than on a synthetic corpus case.

On Debian/Ubuntu the main file begins with

    Include /etc/ssh/sshd_config.d/*.conf

before any directive. A vendor drop-in that enables root login therefore wins
the first-obtained-value rule, and appending a directive to the end of the
main file does not change the effective configuration.

Usage:  python3 src/field_case.py
"""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from remediate import set_sshd_directive  # noqa: E402
from verifiers import effective_value, v1_first_match  # noqa: E402

STOCK = Path("/etc/ssh/sshd_config")


def main():
    if not STOCK.exists():
        sys.exit("no /etc/ssh/sshd_config on this host")

    hostkey = Path.home() / ".vg_hostkey"
    hostkey.chmod(0o600)

    work = Path(tempfile.mkdtemp(prefix="vg-field-"))
    cfg = work / "sshd_config"
    shutil.copy(STOCK, cfg)
    (work / "sshd_config.d").mkdir()

    # Redirect the absolute Include to the sandbox so the real /etc is untouched.
    text = cfg.read_text()
    text = text.replace(
        "Include /etc/ssh/sshd_config.d/*.conf",
        f"Include {work}/sshd_config.d/*.conf",
    )
    cfg.write_text(text)

    (work / "sshd_config.d" / "50-vendor-defaults.conf").write_text(
        "PermitRootLogin yes\n"
    )

    before, _ = effective_value(cfg, hostkey)

    set_sshd_directive(cfg, "PermitRootLogin", "no")
    after, _ = effective_value(cfg, hostkey)

    print(f"effective before remediation : {before}")
    print(f"verification (textual)       : {v1_first_match(cfg)}")
    print(f"effective after remediation  : {after}")
    print(f"silent success               : {v1_first_match(cfg) and after != 'no'}")


if __name__ == "__main__":
    main()
