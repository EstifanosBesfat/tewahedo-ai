"""Manage the private beta: people, the daily report, and backups.

From backend/, for example:
    .venv/Scripts/python.exe -m scripts.beta invite tester-01
    .venv/Scripts/python.exe -m scripts.beta --online report

--online means the testers of the app on the internet. Its address is
ONLINE_DATABASE_URL in backend/.env. Without --online, only this computer's file
is used, so trying the app here never touches the real testers.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence

from app.answers.env import load_backend_env
from app.beta import BetaStore, state_dir


def run(argv: Sequence[str]) -> int:
    parser = argparse.ArgumentParser(description="Manage the private beta.")
    parser.add_argument("--online", action="store_true", help="the app on the internet")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("invite", help="add a person and print their code").add_argument("name")
    commands.add_parser("remove", help="take a person's access away at once").add_argument("name")
    commands.add_parser("people", help="who is invited, and today's questions")
    commands.add_parser("report", help="questions, cost and feedback for each day")
    commands.add_parser("backup", help="save a copy in the backups folder on this computer")
    args = parser.parse_args(argv)
    where = state_dir() / "beta.db"
    if args.online:
        load_backend_env()
        where = os.environ.get("ONLINE_DATABASE_URL", "").strip()
        if not where:
            print("Add ONLINE_DATABASE_URL to backend/.env first: the address from Neon.")
            return 1
    store = BetaStore(where)

    if args.command == "invite":
        try:
            code = store.invite(args.name)
        except ValueError as exc:
            print(exc)
            return 1
        print(f"{args.name} is invited. Code: {code}")
        print("Send it now: it is not kept in readable form, so it cannot be shown again.")
    elif args.command == "remove":
        if not store.remove(args.name):
            print(f"No one is called {args.name}.")
            return 1
        print(f"{args.name} can no longer use the app.")
    elif args.command == "people":
        for name, questions in store.people():
            print(f"{name}: {questions} questions today")
    elif args.command == "report":
        for day in store.report():
            print(
                f"{day.day}: {day.questions} questions, ${day.usd:.2f}, {day.declined} declined, "
                f"{day.good} good, {len(day.wrong)} pages in wrong answers, "
                f"{len(day.missing)} pages in answers with something missing"
            )
            for label, pages in (("wrong", day.wrong), ("missing", day.missing)):
                if pages:
                    print(f"  {label}: {', '.join(pages)}")
    else:
        print(f"Saved {store.backup(state_dir() / 'backups')}")
    return 0


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
