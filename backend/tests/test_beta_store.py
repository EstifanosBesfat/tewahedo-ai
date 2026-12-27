"""Testers, their daily use, and their feedback, kept without any question text."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pixeltable_pgserver
import psycopg
import pytest

from app.answers.cost import record_usage
from app.beta import RESERVED_USD, BetaStore, LimitReached, Limits

LIMITS = Limits(questions_per_person=2, usd_per_day=1.0)
CENTS_30 = {"promptTokenCount": 1_000_000, "totalTokenCount": 1_000_000}


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2027, 1, 14, 9, 0, tzinfo=timezone.utc)

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture()
def clock() -> Clock:
    return Clock()


@pytest.fixture(scope="session")
def postgres(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    server = pixeltable_pgserver.get_server(tmp_path_factory.mktemp("postgres"), cleanup_mode="stop")
    yield server.get_uri()
    server.cleanup()


@pytest.fixture(params=["file", "postgres"])
def where(request: pytest.FixtureRequest, tmp_path: Path) -> Path | str:
    """Every rule must hold in the laptop's file and in the online database."""

    if request.param == "file":
        return tmp_path / "state" / "beta.db"
    url = request.getfixturevalue("postgres")
    with psycopg.connect(url, autocommit=True) as db:
        db.execute("DROP SCHEMA public CASCADE")
        db.execute("CREATE SCHEMA public")
    return url


@pytest.fixture()
def store(where: Path | str, clock: Clock) -> BetaStore:
    return BetaStore(where, clock)


def _person(store: BetaStore, name: str = "tester-01") -> int:
    person = store.person(store.sign_in(store.invite(name)))
    assert person is not None
    return person


def _ask(store: BetaStore, person: int, limits: Limits = LIMITS, usage: object = None) -> None:
    with store.question(person, limits):
        if usage is not None:
            record_usage(usage)


def test_an_invite_code_signs_a_person_in(store: BetaStore) -> None:
    code = store.invite("tester-01")
    token = store.sign_in(code)
    assert token is not None
    assert store.person(token) is not None


def test_a_code_works_however_it_is_typed(store: BetaStore) -> None:
    code = store.invite("tester-01")
    assert store.sign_in(f"  {code.lower().replace('-', ' ')} ") is not None


def test_wrong_codes_and_unknown_sign_ins_are_refused(store: BetaStore) -> None:
    store.invite("tester-01")
    assert store.sign_in("AAAAA-AAAAA") is None
    assert store.sign_in("") is None
    assert store.person("made-up") is None
    assert store.person(None) is None


def test_a_removed_person_is_signed_out_at_once(store: BetaStore) -> None:
    code = store.invite("tester-01")
    token = store.sign_in(code)
    assert store.remove("tester-01") is True
    assert store.person(token) is None
    assert store.sign_in(code) is None
    assert store.remove("tester-01") is False


def test_a_name_is_used_once(store: BetaStore) -> None:
    store.invite("tester-01")
    with pytest.raises(ValueError):
        store.invite("tester-01")


def test_no_code_and_no_sign_in_is_kept(store: BetaStore, tmp_path: Path) -> None:
    code = store.invite("tester-01")
    token = store.sign_in(code)
    content = store.backup(tmp_path / "backups").read_bytes()
    assert b"tester-01" in content
    assert code.encode() not in content
    assert code.replace("-", "").encode() not in content
    assert token.encode() not in content


def test_each_person_has_a_daily_number_of_questions(store: BetaStore) -> None:
    first, second = _person(store), _person(store, "tester-02")
    _ask(store, first)
    _ask(store, first)
    with pytest.raises(LimitReached) as reached:
        _ask(store, first)
    assert reached.value.code == "personal_limit"
    _ask(store, second)


def test_the_day_starts_at_midnight_in_addis_ababa(store: BetaStore, clock: Clock) -> None:
    person = _person(store)
    clock.now = datetime(2027, 1, 14, 20, 59, tzinfo=timezone.utc)
    _ask(store, person)
    _ask(store, person)
    with pytest.raises(LimitReached):
        _ask(store, person)
    clock.now += timedelta(minutes=2)
    _ask(store, person)


def test_the_spending_stop_holds_for_everyone_together(store: BetaStore) -> None:
    limits = Limits(questions_per_person=100, usd_per_day=0.60 + RESERVED_USD / 2)
    first, second = _person(store), _person(store, "tester-02")
    _ask(store, first, limits, CENTS_30)
    _ask(store, second, limits, CENTS_30)
    with pytest.raises(LimitReached) as reached:
        _ask(store, second, limits)
    assert reached.value.code == "daily_limit"


def test_questions_still_being_answered_count_towards_the_stop(store: BetaStore) -> None:
    person = _person(store)
    limits = Limits(questions_per_person=100, usd_per_day=RESERVED_USD * 1.5)
    with store.question(person, limits):
        with pytest.raises(LimitReached):
            _ask(store, person, limits)
    _ask(store, person, limits)


def test_a_question_that_failed_is_not_counted_but_its_cost_is(store: BetaStore) -> None:
    person = _person(store)
    for _ in range(3):
        with pytest.raises(RuntimeError), store.question(person, LIMITS):
            record_usage({"promptTokenCount": 1_000, "totalTokenCount": 1_000})
            raise RuntimeError("Gemini is down")
    today = store.report()[0]
    assert today.questions == 0
    assert today.usd == pytest.approx(3 * 0.0003)


def test_feedback_is_kept_without_the_person(store: BetaStore, tmp_path: Path) -> None:
    answer_id = store.record_answer("none", ["meron:1"])
    assert store.record_feedback(answer_id, "wrong") is True
    assert store.record_feedback("made-up", "wrong") is False
    assert store.report()[0].wrong == ["meron:1"]
    with sqlite3.connect(store.backup(tmp_path / "backups")) as db:
        columns = {row[1] for row in db.execute("PRAGMA table_info(answers)")}
    db.close()
    assert columns == {"id", "day", "result", "pages", "verdict"}


def test_a_reader_can_change_their_mind(store: BetaStore) -> None:
    answer_id = store.record_answer("none", ["meron:1"])
    store.record_feedback(answer_id, "wrong")
    store.record_feedback(answer_id, "good")
    today = store.report()[0]
    assert (today.good, today.wrong) == (1, [])


def test_the_report_counts_declined_answers_and_each_kind_of_feedback(store: BetaStore) -> None:
    store.record_feedback(store.record_answer("none", ["meron:1"]), "good")
    store.record_feedback(store.record_answer("none", ["meron:2"]), "missing")
    store.record_answer("missing_evidence", [])
    today = store.report()[0]
    assert today.day == "2027-01-14"
    assert (today.good, today.missing, today.declined) == (1, ["meron:2"], 1)


def test_a_page_key_opens_only_its_own_page(store: BetaStore, where: Path | str) -> None:
    key = store.page_key("meron", 1)
    assert store.page_key("meron", 2) != key
    assert store.page_key("tselot-slides", 1) != key
    # Pictures keep opening after the server restarts.
    assert BetaStore(where).page_key("meron", 1) == key


def test_a_backup_is_a_working_copy(store: BetaStore, tmp_path: Path, clock: Clock) -> None:
    code = store.invite("tester-01")
    person = store.person(store.sign_in(code))
    assert person is not None
    _ask(store, person)
    store.record_feedback(store.record_answer("none", ["meron:1"]), "wrong")
    copy = BetaStore(store.backup(tmp_path / "backups"), clock)
    store.remove("tester-01")
    assert copy.people() == [("tester-01", 1)]
    assert copy.report()[0].wrong == ["meron:1"]
    assert copy.person(copy.sign_in(code)) == person


def test_a_new_person_never_gets_a_removed_persons_count(store: BetaStore) -> None:
    first = _person(store)
    _ask(store, first)
    store.remove("tester-01")
    assert _person(store, "tester-02") != first
    assert store.people() == [("tester-02", 0)]


def test_only_the_newest_backups_are_kept(store: BetaStore, tmp_path: Path, clock: Clock) -> None:
    store.invite("tester-01")
    (tmp_path / "backups").mkdir()
    (tmp_path / "backups" / "notes.txt").write_text("not a backup")
    for _ in range(5):
        newest = store.backup(tmp_path / "backups", keep=3)
        clock.now += timedelta(days=1)
    names = sorted(path.name for path in (tmp_path / "backups").iterdir())
    assert len(names) == 4 and "notes.txt" in names and newest.name in names


def test_money_set_aside_is_released_even_when_the_file_cannot_be_written(
    store: BetaStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    person = _person(store)
    limits = Limits(questions_per_person=100, usd_per_day=RESERVED_USD * 1.5)
    works = store._open

    def broken():
        raise sqlite3.OperationalError("disk is full")

    with pytest.raises(sqlite3.OperationalError), store.question(person, limits):
        monkeypatch.setattr(store, "_open", broken)
    monkeypatch.setattr(store, "_open", works)
    _ask(store, person, limits)
