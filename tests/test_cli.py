"""CLI smoke tests."""

from __future__ import annotations

import json

import pytest

from sandbox.cli import main


def test_list(capsys):
    rc = main(["list"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Scenarios:" in out
    assert "Detectors:" in out
    assert "kinematic" in out


def test_run_text(capsys):
    rc = main(["run", "speedhack", "--no-color"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Speedhack User" in out
    assert "kinematic" in out


def test_run_json(capsys):
    rc = main(["run", "macro", "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["scenario"] == "macro"
    assert any(p["overall_verdict"] != "clean" for p in payload["players"])


def test_run_unknown_scenario(capsys):
    rc = main(["run", "definitely-not-a-scenario"])
    assert rc != 0


def test_demo(capsys):
    rc = main(["demo", "--no-color"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "all_in_one" in out


@pytest.mark.parametrize("flag", ["--help"])
def test_help_exits_clean(flag):
    with pytest.raises(SystemExit) as excinfo:
        main([flag])
    assert excinfo.value.code == 0
