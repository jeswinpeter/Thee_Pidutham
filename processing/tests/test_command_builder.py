"""
test_command_builder.py
-----------------------
Unit tests for command_builder module.
Run with: pytest processing/tests/
"""
import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from command_builder import build_command, safe_command


def test_pump_on_command():
    cmd = build_command(112.0, 75.0, pump=True)
    assert cmd == "X112Y75P1\n"


def test_pump_off_command():
    cmd = build_command(90.0, 90.0, pump=False)
    assert cmd == "X90Y90P0\n"


def test_safe_command():
    cmd = safe_command()
    assert cmd == "X90Y90P0\n"


def test_command_ends_with_newline():
    cmd = build_command(45, 135, True)
    assert cmd.endswith("\n")
