# Putting the app on the internet for free

**Not online yet.** On 27 December 2026 the packed app was started on the laptop with only the packages the free host gets.
It answered real questions with about 125 MB of memory. The host allows 512 MB. The container itself was never built: the
host builds it, and the laptop has too little free memory.

| Part | Where | Cost |
|---|---|---|
| The page and the server | [Render](https://render.com/docs/free), free web service | 0 |
| Testers, daily limits, feedback | [Neon](https://neon.com/pricing), free Postgres database | 0 |
| Answers and search | Gemini, free key | 0 |
| The packed app | A **private** GitHub repository | 0 |

## What free means

- **It sleeps.** After 15 quiet minutes Render stops the app. The next visitor waits about a minute, once. Tell the testers.
- **About 250 questions a day** for everyone together, because a free Gemini key allows 500 requests and a question needs two.
  With 20 testers that is 12 each, which is the limit in `render.yaml`.
- **Google may use the questions** to improve its products, and people at Google may read them. The page says so.
- **Adults outside Europe only.** Google's terms for a free key do not allow users in the European Economic Area,
  Switzerland or the United Kingdom, or an app meant for people under 18.
- **5 GB of traffic a month.** An answer with its pictures is under 1 MB, so this is enough for thousands of answers.
- Render says free services are not meant for a finished product. For 10 to 20 testers they are enough.

## Before the first start

Only the lead can do these, because they make accounts or hold secrets.

1. **Neon:** sign in at neon.com, make a project in **Frankfurt**, and copy its connection address (`postgresql://…`).
   Put it in `backend/.env` as `ONLINE_DATABASE_URL=…`. It holds a password, so never put it in chat or Git.
2. **GitHub:** make a new **private** repository, for example `tewahedo-beta`. It must be private: it holds book text and page
   pictures.
3. **Render:** sign in at render.com with GitHub, and allow it to see only that repository.

## Pack the app

From `backend/`:

```powershell
.\.venv\Scripts\python.exe -m scripts.build_live_index
```

This makes the search index. A free key allows 1,000 texts a day. If it stops, run it again the next day.

```powershell
npm --prefix ..\frontend run build
```

```powershell
.\.venv\Scripts\python.exe -m scripts.prepare_deploy
```

The folder `deploy/` then holds everything the host needs. A missing or changed book stops the packing. PDFs, keys and private
data never go in.

## First start

1. Send `deploy/` to the private repository:

   ```powershell
   git -C ..\deploy init -b main
   ```

   ```powershell
   git -C ..\deploy remote add origin https://github.com/YOUR-NAME/tewahedo-beta.git
   ```

   Then the three commands under "Update".
2. In Render choose **New > Blueprint** and the repository. Render reads `render.yaml` and asks for two values. Type them
   yourself: `GEMINI_API_KEY`, and `TEWAHEDO_DATABASE_URL` with the address from Neon.
3. When it says "Live", open the address. The page must ask for a code.
4. Invite yourself first (see "Testers"), ask three questions on a phone, and compare the answers with the page pictures.

Without the database address the app refuses to start. That is on purpose: the free host erases its disk whenever it sleeps, and
the testers' codes would be lost.

## Update

Pack the app again, then:

```powershell
git -C ..\deploy add -A
```

```powershell
git -C ..\deploy commit -m "Version of 2027-01-11"
```

```powershell
git -C ..\deploy push -u origin main
```

Render builds the new version and switches to it when it is healthy. The testers stay signed in.

## Go back

In Render open **Deploys**, find the last good version and choose **Rollback**. The books go back together with the code. A free
service can go back only to its two latest earlier versions, and old builds are kept for 7 days. After a rollback Render stops
updating by itself: turn automatic deploys on again in **Settings** when the problem is solved. For an older version, take back the
change in `deploy/` with `git revert` and push.

## Testers

From `backend/` on the laptop:

```powershell
.\.venv\Scripts\python.exe -m scripts.beta --online invite tester-01
```

It prints the code once. The other commands are `people`, `remove tester-01`, `report` (questions, cost and feedback for each
day) and `backup`. Without `--online` they change only the laptop's own list.

Use names like `tester-01`, not real names. The app never stores a question or an answer's text. Feedback keeps only the
answer's pages, and it is not tied to a person.

## Limits

- `TEWAHEDO_QUESTIONS_PER_PERSON` (12) and `TEWAHEDO_DAILY_USD` (6) are in `render.yaml`. The day starts at midnight in Addis
  Ababa. Google's own day starts at 10 or 11 in the morning there.
- With a free key nothing is ever charged. The dollar limit only matters if the key becomes a paid one. The report still shows
  what the questions would cost.

## Backups

```powershell
.\.venv\Scripts\python.exe -m scripts.beta --online backup
```

It saves a copy in `backend/data/private/backups` and keeps the newest 14. Do it once a week. If the database is ever lost,
invite the testers again; the copy keeps the feedback. The books, the index and the code are already on the laptop.
