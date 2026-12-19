#!/usr/bin/env python3
"""
Naive remediation, copied verbatim in behaviour from the pipeline under study
(`modules/remediation.py`, commit 4da007f of cloud-security-labs).

It replaces every non-commented occurrence of the directive and, when none is
found, appends the directive to the end of the file. No `sshd -t` validation
and no awareness of Include/Match precedence.
"""

import re
from pathlib import Path


def set_sshd_directive(config_path, directive, value):
    path = Path(config_path)

    if not path.exists():
        raise ValueError(f"SSH config not found: {path}")

    lines = path.read_text().splitlines(keepends=True)

    pattern = re.compile(
        rf"^(\s*){re.escape(directive)}\s+.*$",
        re.IGNORECASE,
    )

    output = []
    replaced = False

    for line in lines:
        raw = line.rstrip("\n")

        if not raw.lstrip().startswith("#"):
            match = pattern.match(raw)

            if match:
                newline = "\n" if line.endswith("\n") else ""
                output.append(
                    f"{match.group(1)}{directive} {value}{newline}"
                )
                replaced = True
                continue

        output.append(line)

    if not replaced:
        if output and not output[-1].endswith("\n"):
            output[-1] += "\n"

        output.append(f"{directive} {value}\n")

    path.write_text("".join(output))
