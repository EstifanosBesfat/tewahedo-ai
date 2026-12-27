"""The lead's commands for testers, the daily report, and backups."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.beta import BetaStore, beta_location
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


def test_online_means_the_testers_of_the_running_app(
    state: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # Any address would do here: test_beta_store.py proves that Postgres follows the same rules.
    online = tmp_path / "online.db"
    opened: list[object] = []

    def open_store(where: object) -> BetaStore:
        opened.append(where)
        return BetaStore(online)

    monkeypatch.setattr("scripts.beta.BetaStore", open_store)
    monkeypatch.setattr("scripts.beta.load_backend_env", lambda: None)
    monkeypatch.setenv("ONLINE_DATABASE_URL", "postgresql://example/beta")
    assert run(["--online", "invite", "tester-01"]) == 0
    assert opened == ["postgresql://example/beta"]
    assert BetaStore(state / "beta.db").people() == []


def test_online_without_an_address_changes_nothing(
    state: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("scripts.beta.load_backend_env", lambda: None)
    monkeypatch.delenv("ONLINE_DATABASE_URL", raising=False)
    assert run(["--online", "invite", "tester-01"]) == 1
    assert "ONLINE_DATABASE_URL" in capsys.readouterr().out
    assert BetaStore(state / "beta.db").people() == []


def test_the_server_uses_the_online_database_when_it_is_named(
    state: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert beta_location() == state / "beta.db"
    monkeypatch.setenv("TEWAHEDO_DATABASE_URL", "postgresql://example/beta")
    assert beta_location() == "postgresql://example/beta"
