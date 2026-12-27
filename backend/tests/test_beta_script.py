"""The lead's commands for testers, the daily report, and backups."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.beta import BetaStore
from scripts.beta import run


@pytest.fixture()
def state(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("TEWAHEDO_STATE_DIR", str(tmp_path))
    return tmp_path


def test_invite_prints_a_code_that_works(state: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(["invite", "tester-01"]) == 0
    code = capsys.readouterr().out.split("Code:")[1].split()[0]
    assert BetaStore(state / "beta.db").sign_in(code) is not None


def test_people_and_remove(state: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(["invite", "tester-01"])
    capsys.readouterr()
    run(["people"])
    assert "tester-01" in capsys.readouterr().out
    assert run(["remove", "tester-01"]) == 0
    assert run(["remove", "tester-01"]) == 1
    assert "No one is called tester-01" in capsys.readouterr().out


def test_inviting_the_same_name_twice_is_explained(state: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(["invite", "tester-01"])
    assert run(["invite", "tester-01"]) == 1
    assert "already invited" in capsys.readouterr().out


def test_report_names_the_pages_behind_wrong_answers(state: Path, capsys: pytest.CaptureFixture[str]) -> None:
    store = BetaStore(state / "beta.db")
    store.record_feedback(store.record_answer("none", ["meron:1"]), "wrong")
    run(["report"])
    assert "meron:1" in capsys.readouterr().out


def test_backup_lands_next_to_the_file(state: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run(["invite", "tester-01"])
    assert run(["backup"]) == 0
    assert len(list((state / "backups").glob("beta-*.db"))) == 1
