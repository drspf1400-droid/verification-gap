#!/usr/bin/env python3
"""Unit tests for the textual verifiers and the naive editor.

These run without sshd and therefore on any platform.
"""

import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from remediate import set_sshd_directive  # noqa: E402
from verifiers import v1_first_match, v2_last_match  # noqa: E402


def write(tmp_path, text):
    p = tmp_path / "sshd_config"
    p.write_text(text, encoding="utf-8")
    return p


def test_v1_finds_directive(tmp_path):
    p = write(tmp_path, "Port 22\nPermitRootLogin no\n")
    assert v1_first_match(p) is True


def test_v1_ignores_comments(tmp_path):
    p = write(tmp_path, "#PermitRootLogin no\nPermitRootLogin yes\n")
    assert v1_first_match(p) is False


def test_v1_uses_first_occurrence(tmp_path):
    p = write(tmp_path, "PermitRootLogin yes\nPermitRootLogin no\n")
    assert v1_first_match(p) is False
    assert v2_last_match(p) is True


def test_edit_replaces_existing(tmp_path):
    p = write(tmp_path, "Port 22\nPermitRootLogin yes\n")
    set_sshd_directive(p, "PermitRootLogin", "no")
    assert v1_first_match(p) is True


def test_edit_appends_when_absent(tmp_path):
    p = write(tmp_path, "Port 22\n")
    set_sshd_directive(p, "PermitRootLogin", "no")
    assert v1_first_match(p) is True


def test_edit_appends_inside_trailing_match(tmp_path):
    """The defect under study: the edit lands inside a Match block."""
    p = write(tmp_path, "Port 22\nMatch User deploy\n    PermitRootLogin yes\n")
    set_sshd_directive(p, "PermitRootLogin", "no")
    text = p.read_text()
    assert text.index("PermitRootLogin no") > text.index("Match User deploy")
    assert v1_first_match(p) is True


def test_append_position_is_not_global(tmp_path):
    """Textual verification cannot distinguish global from Match scope."""
    p = write(tmp_path, "Port 22\nMatch all\n    PermitRootLogin yes\n")
    set_sshd_directive(p, "PermitRootLogin", "no")
    assert v1_first_match(p) is True
