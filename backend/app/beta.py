"""Who may use the private beta, how much they used today, and what they thought of the answers.

A small SQLite file on the lead's computer, a Postgres database online: the free
host erases its disk whenever it sleeps. Neither ever holds a question, the text
of an answer, or a code or sign-in that could be read back. Feedback is not tied
to a person.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal, Protocol

from app.answers.cost import metered

BACKEND_ROOT = Path(__file__).resolve().parents[1]
ADDIS_ABABA = timezone(timedelta(hours=3))
# No 0, O, 1, I or L: people copy these codes by hand.
_CODE_LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
# Set aside for each question being answered. Only a very long one costs this much.
RESERVED_USD = 0.10
BACKUPS_KEPT = 14

Verdict = Literal["good", "wrong", "missing"]

# Every statement in this file works in both SQLite and Postgres.
_TABLES = (
    """CREATE TABLE IF NOT EXISTS people (
    id BIGINT PRIMARY KEY, name TEXT NOT NULL UNIQUE, code_hash TEXT NOT NULL UNIQUE)""",
    """CREATE TABLE IF NOT EXISTS sign_ins (
    token_hash TEXT PRIMARY KEY, person_id BIGINT NOT NULL REFERENCES people (id) ON DELETE CASCADE)""",
    """CREATE TABLE IF NOT EXISTS usage (
    day TEXT NOT NULL, person_id BIGINT NOT NULL, questions INTEGER NOT NULL,
    usd DOUBLE PRECISION NOT NULL, PRIMARY KEY (day, person_id))""",
    """CREATE TABLE IF NOT EXISTS answers (
    id TEXT PRIMARY KEY, day TEXT NOT NULL, result TEXT NOT NULL, pages TEXT NOT NULL, verdict TEXT)""",
    "CREATE TABLE IF NOT EXISTS secrets (name TEXT PRIMARY KEY, value TEXT NOT NULL)",
)
_COLUMNS = {
    "people": "id, name, code_hash",
    "usage": "day, person_id, questions, usd",
    "answers": "id, day, result, pages, verdict",
    "secrets": "name, value",
}


class _Database(Protocol):
    def execute(self, sql: str, values: Sequence[object] = (), /) -> Any: ...


@dataclass(frozen=True)
class Limits:
    """``questions_per_person`` is None on the lead's own computer."""

    questions_per_person: int | None
    usd_per_day: float


class LimitReached(Exception):
    """``code`` is personal_limit or daily_limit."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass
class DayReport:
    """One day's totals. ``wrong`` and ``missing`` list the pages those answers showed."""

    day: str
    questions: int = 0
    usd: float = 0.0
    declined: int = 0
    good: int = 0
    wrong: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)


def beta_location() -> Path | str:
    """The online database if TEWAHEDO_DATABASE_URL names one, else the local file."""

    return os.environ.get("TEWAHEDO_DATABASE_URL", "").strip() or state_dir() / "beta.db"


def state_dir() -> Path:
    """Where the beta file and its backups live. Git ignores the default folder."""

    configured = os.environ.get("TEWAHEDO_STATE_DIR", "").strip()
    return Path(configured) if configured else BACKEND_ROOT / "data" / "private"


class BetaStore:
    """``where`` is a file, or the address of a Postgres database."""

    def __init__(
        self, where: Path | str, clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc)
    ) -> None:
        self._where = where
        self._tables_made = False
        self._clock = clock
        self._lock = threading.Lock()
        self._running = 0
        self._page_secret: bytes | None = None

    # People

    def invite(self, name: str) -> str:
        """Add a person and return their code. It is shown once and cannot be read again."""

        code = "".join(secrets.choice(_CODE_LETTERS) for _ in range(10))
        with self._open() as db:
            # A random number, so a new person never inherits a removed person's count.
            added = db.execute(
                "INSERT INTO people (id, name, code_hash) VALUES (?, ?, ?) "
                "ON CONFLICT (name) DO NOTHING",
                (secrets.randbelow(2**62) + 1, name, _hash(code)),
            )
            if added.rowcount != 1:
                raise ValueError(f"{name} is already invited")
        return f"{code[:5]}-{code[5:]}"

    def remove(self, name: str) -> bool:
        """Take a person's access away at once."""

        with self._open() as db:
            return db.execute("DELETE FROM people WHERE name = ?", (name,)).rowcount == 1

    def people(self) -> list[tuple[str, int]]:
        """Each person's name and today's number of questions."""

        with self._open() as db:
            return db.execute(
                "SELECT name, COALESCE(questions, 0) FROM people "
                "LEFT JOIN usage ON person_id = people.id AND day = ? ORDER BY name",
                (self._today(),),
            ).fetchall()

    def sign_in(self, code: str) -> str | None:
        """A new sign-in for a right code, else None."""

        typed = "".join(letter for letter in code.upper() if letter in _CODE_LETTERS)
        with self._open() as db:
            row = db.execute(
                "SELECT id FROM people WHERE code_hash = ?", (_hash(typed),)
            ).fetchone()
            if row is None:
                return None
            token = secrets.token_urlsafe(32)
            db.execute(
                "INSERT INTO sign_ins (token_hash, person_id) VALUES (?, ?)", (_hash(token), row[0])
            )
        return token

    def person(self, token: str | None) -> int | None:
        if not token:
            return None
        with self._open() as db:
            row = db.execute(
                "SELECT person_id FROM sign_ins WHERE token_hash = ?", (_hash(token),)
            ).fetchone()
        return row[0] if row else None

    # Limits

    @contextmanager
    def question(self, person: int, limits: Limits) -> Iterator[None]:
        """Count one question and what it costs. Raises LimitReached before anything is spent.

        A question that fails is not counted against the person, but its cost is.
        """

        day = self._start_question(person, limits)
        answered = False
        with metered() as meter:
            try:
                yield
                answered = True
            finally:
                with self._lock:
                    self._running -= 1
                    with self._open() as db:
                        db.execute(
                            "UPDATE usage SET usd = usd + ?, questions = questions - ? "
                            "WHERE day = ? AND person_id = ?",
                            (meter.usd, 0 if answered else 1, day, person),
                        )

    def _start_question(self, person: int, limits: Limits) -> str:
        day = self._today()
        with self._lock:
            with self._open() as db:
                spent = db.execute(
                    "SELECT COALESCE(SUM(usd), 0) FROM usage WHERE day = ?", (day,)
                ).fetchone()[0]
                if spent + (self._running + 1) * RESERVED_USD > limits.usd_per_day:
                    raise LimitReached("daily_limit")
                asked = db.execute(
                    "SELECT questions FROM usage WHERE day = ? AND person_id = ?", (day, person)
                ).fetchone()
                if (
                    limits.questions_per_person is not None
                    and asked is not None
                    and asked[0] >= limits.questions_per_person
                ):
                    raise LimitReached("personal_limit")
                db.execute(
                    "INSERT INTO usage (day, person_id, questions, usd) VALUES (?, ?, 1, 0) "
                    "ON CONFLICT (day, person_id) DO UPDATE SET questions = usage.questions + 1",
                    (day, person),
                )
            self._running += 1
        return day

    # Answers and feedback

    def record_answer(self, result: str, pages: list[str]) -> str:
        """Remember which pages an answer showed, so feedback can point at them."""

        answer_id = secrets.token_urlsafe(16)
        with self._open() as db:
            db.execute(
                "INSERT INTO answers (id, day, result, pages) VALUES (?, ?, ?, ?)",
                (answer_id, self._today(), result, json.dumps(pages)),
            )
        return answer_id

    def record_feedback(self, answer_id: str, verdict: Verdict) -> bool:
        with self._open() as db:
            changed = db.execute(
                "UPDATE answers SET verdict = ? WHERE id = ?", (verdict, answer_id)
            )
            return changed.rowcount == 1

    def report(self) -> list[DayReport]:
        """Totals for every day, newest first."""

        days: dict[str, DayReport] = {}
        with self._open() as db:
            for day, questions, usd in db.execute(
                "SELECT day, SUM(questions), SUM(usd) FROM usage GROUP BY day"
            ):
                days[day] = DayReport(day, questions, usd)
            for day, result, pages, verdict in db.execute(
                "SELECT day, result, pages, verdict FROM answers"
            ):
                report = days.setdefault(day, DayReport(day))
                report.declined += result != "none"
                report.good += verdict == "good"
                if verdict == "wrong":
                    report.wrong.extend(json.loads(pages))
                elif verdict == "missing":
                    report.missing.extend(json.loads(pages))
        return [days[day] for day in sorted(days, reverse=True)]

    # Page pictures

    def page_key(self, document_id: str, page: int) -> str:
        """Goes into a picture's address, so only pages an answer showed can be opened."""

        if self._page_secret is None:
            with self._open() as db:
                db.execute(
                    "INSERT INTO secrets (name, value) VALUES ('page', ?) ON CONFLICT (name) DO NOTHING",
                    (secrets.token_hex(32),),
                )
                row = db.execute("SELECT value FROM secrets WHERE name = 'page'").fetchone()
            self._page_secret = bytes.fromhex(row[0])
        message = f"{document_id}:{page}".encode()
        return hmac.new(self._page_secret, message, hashlib.sha256).hexdigest()[:32]

    # Backups

    def backup(self, folder: Path, keep: int = BACKUPS_KEPT) -> Path:
        """Copy everything but the sign-ins into a new file, and delete all but the newest copies.

        The copy is a normal beta file. After it is put back, people type their code again.
        """

        folder.mkdir(parents=True, exist_ok=True)
        copy = folder / f"beta-{self._clock().astimezone(ADDIS_ABABA):%Y-%m-%d-%H%M%S}.db"
        with self._open() as db, BetaStore(copy)._open() as target:
            for table, columns in _COLUMNS.items():
                blanks = ", ".join("?" for _ in columns.split(","))
                for row in db.execute(f"SELECT {columns} FROM {table}"):
                    target.execute(f"INSERT INTO {table} ({columns}) VALUES ({blanks})", row)
        for old in sorted(folder.glob("beta-*.db"))[:-keep]:
            old.unlink()
        return copy

    def _today(self) -> str:
        return self._clock().astimezone(ADDIS_ABABA).date().isoformat()

    @contextmanager
    def _open(self) -> Iterator[_Database]:
        """One transaction: saved at the end of the block, undone if it fails."""

        connect = _open_file if isinstance(self._where, Path) else _open_postgres
        with connect(self._where) as db:
            if not self._tables_made:
                for table in _TABLES:
                    db.execute(table)
            yield db
        self._tables_made = True


@contextmanager
def _open_file(path: Path) -> Iterator[_Database]:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    try:
        db.execute("PRAGMA foreign_keys = ON")
        with db:
            yield db
    finally:
        db.close()


@contextmanager
def _open_postgres(url: str) -> Iterator[_Database]:
    import psycopg

    with psycopg.connect(url, connect_timeout=10) as connection:
        yield _Postgres(connection)


class _Postgres:
    """Takes the statements written for SQLite."""

    def __init__(self, connection: Any) -> None:
        self._connection = connection

    def execute(self, sql: str, values: Sequence[object] = (), /) -> Any:
        return self._connection.execute(sql.replace("?", "%s"), values)


def _hash(secret: str) -> str:
    # Codes and sign-ins are long and random, so a plain hash cannot be guessed back.
    return hashlib.sha256(secret.encode()).hexdigest()
