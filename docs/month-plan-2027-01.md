# Month plan: 28 December 2026 to 24 January 2027

**Goal on 24 January:** a private beta that 10 to 20 invited people use from their phones, in Amharic,
with every answer tied to a book page. A public launch comes later, after the publishers give permission.

The product decisions in `roadmap.md` still apply. This plan only sets the order for the next four weeks.

## Where we stopped

**Last updated: 27 December 2026.** Claude's part of Week 1 is finished except for the steady misses and the unseen test.
Week 2 started a week early.

- **Done:** all 37 test questions were asked with the finished check: 27 of 37 complete, 91 of 101 points, 5 of 5 outside
  questions declined. That is about the same as on 24 December (28 complete, 90 points). For Week 2: invite codes, daily
  limits, a spending stop, page pictures instead of whole PDFs, no uploads over the internet, an Amharic start page made for
  phones, feedback buttons, backups, container files and server instructions.
- **Not done:** the container was never built or run, because the laptop has too little free memory. So the Week 2 goal
  (the same test score from the container) is open, and going back to an older version is written down but not tried.
  The unseen test has no score. The steady misses (14, 15, 16, 18, 19) are not fixed. Answer 8 still calls Joshua God.
- **Next for Claude:** build and test the container as soon as there is a server, or enough free memory on the laptop.
- **Waiting on the lead:** choose the hosting, approve the 6 word corrections (most urgent: the first one), send 30 real
  questions, confirm 8 test questions, check the Amharic wording, and decide on paid Gemini, the private repository and
  the permissions.

## Where we start (24 December 2026)

- 6 books live (974 search units). ሃይማኖተ አበው is prepared but set aside.
- Answer test: 28 of 37 complete, 90 of 101 points, 5 of 5 outside questions declined.
  Judged by Claude, one try each, and partly tuned on the same questions.
- Everything runs on one laptop. There are no Dockerfiles, although `docker-compose.yml` expects them.
- Before anyone else can use it: the frontend calls a fixed `http://127.0.0.1:8000`, the API only accepts
  the local frontend, there is no sign-in or request limit, and the PDF ingestion route must not be public.
  All of this was solved on 27 December (see Week 2).
- The GitHub repository is public and the newer work has never been pushed.

## Week 1 (28 Dec to 3 Jan): an honest test and safer answers

| Claude | Project lead |
|---|---|
| Build a new test from the lead's real questions. Never tune on it. | Collect 30 real questions from church friends, youth and family, in their own words |
| Ask varying questions three times and report how steady the answers are | Confirm question 12 and the 7 changed drafts (3, 6, 9, 20, 21, 32, 33) in the answer test |
| Measure a second Gemini check of the finished answer; keep it only if it catches real errors | Decide on paid Gemini (see "Costs") |
| Fix the steady misses (14, 15, 16, 18, 19) without wording made for those questions | Make the GitHub repository private |
| Clear Amharic messages for a limit, an outage and "not in our books" | Start asking for permissions (see "Lead's jobs") |

**Done when:** the unseen test has a first score, and no unsupported claim is found in the answers checked against their pages.

**Progress on 27 December 2026.** Week 1 is not finished: the unseen test has no score yet, and answer 8 still holds a wrong claim
until its word correction is approved. Details: `backend/data/evaluation/answer-test-week1-2026-12-26-report.md`

| Task | State |
|---|---|
| Unseen test | **Waiting for the lead's questions.** The test runner is ready. Questions go in `backend/data/private/real-questions.txt`, which stays out of Git |
| Test with the finished check | Done, one try each, judged only by Claude: 27 of 37 complete, 91 of 101 points, 5 of 5 outside questions declined. Incomplete: 2, 6, 9, 14, 15, 16, 18, 19, 21, 28 |
| Steadiness, three tries each | Done for the 9 incomplete questions: 53 of 78 points. 14, 15 and 19 miss the same point every time |
| Second Gemini check | **Kept.** It found a real error that the 24 December reading missed, and it corrects only the wrong claim. It is a safety net: it also let that error pass once |
| Steady misses 14, 15, 16, 18, 19 | **Not fixed.** The cause is known. Two general wordings were tried and neither was kept |
| Amharic messages | Done. "The books disagree" no longer sends the reader to a priest. "Not in our books" still does. A native reader still has to check the wording |
| Cost per question | Measured: see "Costs" |
| Lead: approve 6 corrections | Open, most urgent. Without the first one, answers can call Joshua God |
| Lead: confirm 8 questions | Open: `backend/data/evaluation/answer-test-confirm-8.md` |
| Lead: paid Gemini, private repository, permissions | Open |

## Week 2 (4 to 10 Jan): ready to deploy

Christmas (ገና) is on 7 January, so the lead's list is short.

| Claude | Project lead |
|---|---|
| Dockerfiles, a configurable API address, health check, start and update instructions | Choose the hosting option below |
| Invite code or simple sign-in, limits per person and per day, a daily spending stop | Create the hosting account and pay for it |
| Block ingestion from the internet; send only the needed page pictures, not whole PDFs | Put the Gemini key on the server personally; never in chat or Git |
| Phone layout check; "good / wrong / missing" buttons under each answer | Choose 10 to 20 testers |
| Backups and a tested way back to the previous version | |
| An Amharic start page: today's page is an English page for developers | Check the Amharic wording |

**Done when:** the app runs from its container with the same test score as on the laptop.

**Progress on 27 December 2026.** Everything below was tested on the laptop, not in a container and not on a real phone.

| Task | State |
|---|---|
| Dockerfiles, address, health check, instructions | Written: `docs/deploy.md`. **Never built or run.** The page and the server now share one address, so there is none to configure |
| Same score from the container | **Open.** Compare the found passages with the laptop's first: that costs no Gemini requests |
| Invite codes, limits, spending stop | Done. 20 questions a person and 2 dollars a day for everyone. Both are settings, and the lead can change them |
| No uploads, page pictures only | Done. The upload address and the whole PDFs are gone. A reader can open only pages that an answer showed |
| Phone layout and feedback buttons | Done, checked on a phone-sized screen. Feedback keeps the pages, never the question, so a "wrong" click does not say what was asked |
| Backups | Done, and putting one back was tested. Going back to an older version is **not tried**: it needs the container |
| Amharic start page | Done. It shows the live books and says that questions go to Google |
| Lead: hosting, account, Gemini key, testers, Amharic wording | Open |

## Week 3 (11 to 17 Jan): private beta and more books

| Claude | Project lead |
|---|---|
| Deploy, then check speed, memory and errors on the server | Try it on a phone and send the first problems |
| Prepare 3 to 5 new books, one at a time; run the full test after each | Supply those books as clean PDFs with permission, including one on how ሜሮን is prepared |
| Fix the worst scanning errors through a correction list; the original text stays unchanged. Built on 26 December, with 6 corrections waiting for approval in `backend/data/sources/corrections.json` | Check the listed words against the printed pages |
| If time allows: test whether a second AI reading of the page picture finds the 6 known scan mistakes. If it does, build a simple review screen (page picture beside the text, suspicious places or all pages) | Try the screen on one book |

**Done when:** five testers have used it, and no added book has lowered the score.

## Week 4 (18 to 24 Jan): learn and decide

ጥምቀት is on 19 January, so testing sits at the end of the week.

| Claude | Project lead |
|---|---|
| Group the feedback and fix the most common problems | Sit with 3 testers and watch without helping |
| Collect unanswered questions, only from testers who agreed | Take 20 answers to a priest or church teacher for review |
| List the most common questions the books do not answer | Ask one church teacher to write 3 to 5 short articles on them, and another to check them. They go into the app after the beta |
| Run both tests again; report quality, speed and cost per question | Decide: widen the beta, add books, or prepare the public launch |

**Public launch only when all of these are true**
1. Written permission for each book shown, or that book is removed.
2. A priest or church teacher has reviewed at least 50 answers and found no serious teaching error.
3. At least 85% complete on the unseen test, with every outside question declined.
4. A privacy page in Amharic, a way to report a wrong answer, and a working spending stop.

## Deployment options

The search model (BGE-M3) decides the choice. It needs several GB of memory, so small free hosts do not fit.

| Option | Good | Bad | Use for |
|---|---|---|---|
| A. Laptop plus a secure tunnel | No server to rent | Stops when the laptop sleeps; the 8 GB laptop is already tight | Showing a few people for an hour |
| B. Hugging Face Space (16 GB) | Enough memory, simple | Sleeps when idle; Docker may now need a paid plan; its disk is not kept | A demo |
| **C. Small rented server, 8 GB (recommended)** | Always on, full control, fixed price, private data stays with us | We do the updates and backups | The beta and the first public version |
| D. Managed cloud (for example Cloud Run) | Grows by itself | Slow first answer while the model loads; harder to predict the cost | Later, with many users |

For C, run the backend, the frontend and HTTPS on one server. Keep Chroma for now. Postgres becomes
worthwhile with accounts or far more books, not before. Do OCR and embedding away from the server.

## Costs to confirm before paying

- **Server:** about 8.50 to 10.50 euros a month for 8 GB at Hetzner, from articles about the June 2026 prices.
  The sources disagree and stock varies, so check the live page.
- **Gemini:** Google lists free-tier content as used to improve its products, and paid content as not.
  The beta needs the paid tier, because people may ask personal questions about sin and confession.
  Set a budget limit before inviting anyone.
- **Cost per question,** measured on 26 December: about 2.4 US cents at the paid price, half of it for the second check.
  That is about 24 dollars for 1,000 questions. Questions that need a whole book part cost more and were not measured.
  The free tier allows 500 requests a day for this model. With two requests for each question, all readers together
  can ask about 250 questions a day, and about 7 a minute.
- **Domain name:** optional for the beta.

## Lead's jobs that Claude cannot do

1. **Permissions.** የንስሐ ሕይወት and ሰማዕትነት አያምልጣችሁ are marked "All Rights Reserved". Write to the translators or publishers.
2. **A church reviewer.** One priest or teacher willing to read about 20 answers a week.
3. **Real questions.** They are the best guide to what to fix.
4. **Books.** For each one: a clean PDF, title, author, publisher, and where it came from.
5. **Accounts, payments and keys.** These stay in the lead's hands.

## Not this month

500 books, a native phone app, voice, full accounts with history, follow-up questions, and training our own model.
