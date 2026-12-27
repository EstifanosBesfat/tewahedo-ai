# Running the app on a server

**Not tried yet.** These steps were written on 27 December 2026. The parts were tested on the laptop, but the
containers were never built, because the laptop did not have enough free memory. Try everything once before inviting anyone.

You need a server with 8 GB of memory, Docker, and a web name that points to it. HTTPS does not work without a name.
Run the commands in the project folder on the server.

## First start

1. Get the code: `git clone`, then switch to the version you want.
2. Copy what Git does not hold from the laptop to the same folders on the server:
   - `backend/data/raw`, `backend/data/processed/books`, `backend/data/positions/books`
   - `backend/data/vectorstore/bge-m3-6-books`
   - the search model (2.2 GB), from `.cache/huggingface/tewahedo-bge-m3` in your user folder
3. Copy `backend/.env.example` to `backend/.env` and type the Gemini key into it **yourself**.
4. Copy `.env.example` to `.env`, and set `VERSION`, `SITE_ADDRESS`, `MODEL_DIR` and the limits.
5. Start: `docker compose up -d --build`
6. Wait until `docker compose ps` says `healthy`. Loading the search model takes a few minutes.

Only the books in the search index go into the server's version. If one of their files is missing or changed, the build stops.

## Testers

```bash
docker compose exec backend python -m scripts.beta invite tester-01   # prints the code once
docker compose exec backend python -m scripts.beta people             # who is invited, questions today
docker compose exec backend python -m scripts.beta remove tester-01   # takes access away at once
docker compose exec backend python -m scripts.beta report             # questions, cost and feedback for each day
```

Use names like `tester-01`, not real names. The app never stores a question or an answer's text. Feedback keeps only the
answer's pages, and it is not tied to a person.

## Limits

- `QUESTIONS_PER_PERSON` (20) and `DAILY_USD` (2 dollars for everyone together) are set in `.env`. The day starts at
  midnight in Addis Ababa. After a change, run `docker compose up -d`.
- The app stops about 10 cents early, because it sets money aside for each question being answered.
- The app counts with the prices in `backend/.env`. Change them there when the Gemini model changes.
- Also set a budget in Google's own console. It is the second lock if the app counts wrongly.

## Backups

```bash
docker compose exec backend python -m scripts.beta backup             # keeps the newest 14
docker compose cp backend:/state/backups ./backups                    # copies them out of the container
```

To make one every night at 2:00, run `crontab -e` and add this line with the real folder:

```
0 2 * * * cd /srv/tewahedo-ai && docker compose exec -T backend python -m scripts.beta backup
```

Backups on the same server do not help if the server is lost, so copy them to the laptop every week. The books, the index and
the code are already on the laptop.

To put a backup back:

```bash
docker compose stop backend
docker compose run --rm --no-deps backend cp /state/backups/THE-BACKUP.db /state/beta.db
docker compose start backend
```

## Update, and go back

A version is the code together with its books, so going back also brings the old books back.

1. Make a backup.
2. Get the new code and books, and write a new name in `VERSION`, for example the date.
3. `docker compose up -d --build`
4. Ask two or three questions. If something is wrong, write the old name in `VERSION` and run
   `docker compose up -d --no-build`.

Keep at least the last two versions. `docker image ls` shows them.
