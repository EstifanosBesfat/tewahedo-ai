# Month plan: 28 December 2026 to 24 January 2027

**Goal on 24 January:** a private beta that 10 to 20 invited people use from their phones, in Amharic,
with every answer tied to a book page. A public launch comes later, after the publishers give permission.

The product decisions in `roadmap.md` still apply. This plan only sets the order for the next four weeks.

## Where we stopped

**Last updated: 2 January 2027.** Week 1. Claude's part is finished except for the steady misses and the unseen test, and most of
Week 2 is done early. **The lead decided: no paid server** (see "Deployment options").

- **Applied on 2 January, not tested with Gemini yet: the word «መወለዱ» in ምስጢረ ሜሮን, page 1.** The lead approved it. The old text said that the baptised person
  is "taken" from the Holy Spirit; now Gemini reads "born", as the page says. Only this word in one passage changed. Google's daily limit was used up,
  so the answers are tested on 3 January. The other four corrections wait.
- **Tested on 2 January and taken out again: a new reading of ምስጢረ ሜሮን.** Four questions about its wrong or missing lines went from 0 right answers in 12 to
  12 in 12. But question 18, about another book, was refused in 2 of 5 tries, which never happened before. The lead's rule was to undo it if
  answers get worse, so the app has the old text. The test is not finished, because Google's daily limit was used up. The new text is ready.
  Report: `backend/data/evaluation/reading-check-meron-2027-01-02-report.md`
- **New finding: lost lines.** The old cleaning step dropped the first line of text on five pages of አሠርቱ ትእዛዛት (25, 38, 44, 46, 47) and three lines of
  ምስጢረ ሜሮን. The app cannot answer from them. Not repaired yet.
- **Done on 1 January:** ህላዌ እግዚአብሔር was read again from the typed letters in its PDF, and this text is in the app. Four questions about its wrong sentences
  went from 1 right answer in 12 to 12 in 12. The old reading is kept (`backend/data/replaced/README.md`).
- **Done on 31 December:** the first word correction is applied, so answers no longer call Joshua God (nine tries). The free search index
  is complete, and the comparison was repeated. All work is on GitHub, and a hook sends every new commit there after a safety check.
- **Test score with the free search: 31 of 37 complete, 94 of 101 points, 5 of 5 outside questions declined.** One point less than on 31 December:
  question 4 left out one point in its first new try, and was complete in the other six. The main test hardly reads this book. Judged only by Claude.
- **No wrong claim that was found should be left,** but "taken from the Holy Spirit" still has to be tested, and only some answers were compared with the books. The Jacob mistake in answer 13 did not come back
  in three tries, and can still happen.
- **Misread letters stay in the other books.** ምስጢረ ሜሮን still has a mistake in 55 of 688 words. አሠርቱ ትእዛዛት and
  ሰማዕትነት አያምልጣችሁ are scans, have God's name wrong 18% of the time, and need another way.
- **Testing and readers share Google's limit of 500 requests a day.** A day like 2 January would leave nothing for the testers. Before the beta starts, tests
  need their own Google project or a fixed time.
- **GitHub is still public.** Four files with long passages of ሃይማኖተ አበው were taken out of the unsent commits and stay on the
  laptop. The three oldest books were already public there, whole. This plan can be read there too.
- **Not done:** nothing has run on the real host. Going back to an older version is not tried. The unseen test has no score. The steady
  misses (14, 15, 16, 19) are not fixed. The laptop still uses the old search, with the new text in it.
- **Next for Claude:** on 3 January, test the corrected word first, and question 18 with it; find out why question 18 was refused, and finish the test of ምስጢረ ሜሮን; the lost lines of አሠርቱ ትእዛዛት; the steady misses, and the unseen test as soon as the questions arrive. Then the first start on the real host.
- **Waiting on the lead:** make the GitHub repository private; make the free Render and Neon accounts and a private GitHub repository for the
  packed app; send 30 real questions; decide about the other 4 word corrections; confirm 8 test questions; check the Amharic
  wording; choose testers (adults, outside Europe); ask for permissions.

## Where we start (24 December 2026)

- 6 books live (974 search units). ሃይማኖተ አበው is prepared but set aside.
- Answer test: 28 of 37 complete, 90 of 101 points, 5 of 5 outside questions declined.
  Judged by Claude, one try each, and partly tuned on the same questions.
- Everything runs on one laptop. There are no Dockerfiles, although `docker-compose.yml` expects them.
- Before anyone else can use it: the frontend calls a fixed `http://127.0.0.1:8000`, the API only accepts
  the local frontend, there is no sign-in or request limit, and the PDF ingestion route must not be public.
  All of this was solved on 27 December (see Week 2).
- The GitHub repository is public and the newer work has never been pushed. Pushed since 31 December; still public.

## Week 1 (28 Dec to 3 Jan): an honest test and safer answers

| Claude | Project lead |
|---|---|
| Build a new test from the lead's real questions. Never tune on it. | Collect 30 real questions from church friends, youth and family, in their own words |
| Ask varying questions three times and report how steady the answers are | Confirm question 12 and the 7 changed drafts (3, 6, 9, 20, 21, 32, 33) in the answer test |
| Measure a second Gemini check of the finished answer; keep it only if it catches real errors | Paid or free Gemini. **Decided on 27 December: free** (see "Costs") |
| Fix the steady misses (14, 15, 16, 18, 19) without wording made for those questions | Make the GitHub repository private |
| Clear Amharic messages for a limit, an outage and "not in our books" | Start asking for permissions (see "Lead's jobs") |

**Done when:** the unseen test has a first score, and no unsupported claim is found in the answers checked against their pages.

**Progress on 1 January 2027.** Week 1 is not finished: the unseen test has no score yet. Details: `backend/data/evaluation/answer-test-week1-2026-12-26-report.md`

| Task | State |
|---|---|
| Unseen test | **Waiting for the lead's questions.** The test runner is ready. Questions go in `backend/data/private/real-questions.txt`, which stays out of Git |
| Test with the finished check | Done, one try each, judged only by Claude: 27 of 37 complete, 91 of 101 points, 5 of 5 outside questions declined. Incomplete: 2, 6, 9, 14, 15, 16, 18, 19, 21, 28 |
| Steadiness, three tries each | Done for the 9 incomplete questions: 53 of 78 points. 14, 15 and 19 miss the same point every time |
| Second Gemini check | **Kept.** It found a real error that the 24 December reading missed, and it corrects only the wrong claim. It is a safety net: it also let that error pass once |
| Steady misses 14, 15, 16, 18, 19 | **Not fixed.** The cause is known. Two general wordings were tried and neither was kept |
| Amharic messages | Done. "The books disagree" no longer sends the reader to a priest. "Not in our books" still does. A native reader still has to check the wording |
| Cost per question | Measured: see "Costs" |
| Lead: approve the word corrections | **The first is applied (31 December).** The second, in ምስጢረ ሜሮን, is applied (2 January) and its answers are tested on 3 January. The seventh is no longer needed, because the book was read again. The other four wait, as the lead asked |
| Lead: confirm 8 questions | Open: `backend/data/evaluation/answer-test-confirm-8.md` |
| Lead: paid Gemini | **Decided: free.** The page now says what that means for privacy |
| Lead: private repository, permissions | Open. More urgent now, because new work goes to the public repository after every commit |
| Pushing to GitHub | Done. `.claude/hooks/push.mjs` sends each commit Claude makes. It holds back files that `.gitignore` names, keys and passwords, never forces, and never sends `main` |

## Week 2 (4 to 10 Jan): ready to deploy

Christmas (ገና) is on 7 January, so the lead's list is short.

| Claude | Project lead |
|---|---|
| Dockerfiles, a configurable API address, health check, start and update instructions | Choose the hosting. **Decided on 27 December: free only** (see "Deployment options") |
| Invite code or simple sign-in, limits per person and per day, a daily spending stop | Create the two free accounts, Render and Neon, and a private GitHub repository for the packed app |
| Block ingestion from the internet; send only the needed page pictures, not whole PDFs | Put the Gemini key on the server personally; never in chat or Git |
| Phone layout check; "good / wrong / missing" buttons under each answer | Choose 10 to 20 testers |
| Backups and a tested way back to the previous version | |
| An Amharic start page: today's page is an English page for developers | Check the Amharic wording |

**Done when:** the app runs from its container with the same test score as on the laptop.

**Progress on 27 December 2026.** Everything below was tested on the laptop, not on the real host and not on a real phone.

| Task | State |
|---|---|
| Dockerfile, address, health check, instructions | Rewritten for the free host: `docs/deploy.md`. The packed app ran on the laptop with only the host's packages: ready in 2 seconds, about 125 MB of the 512 MB. **The container itself was never built**: the host builds it |
| Small enough for a free host | Done. The 2 GB search model on the laptop is replaced online by Google's free search. See `backend/data/evaluation/search-comparison-2026-12-27-report.md` |
| Search index for the free host | Done on 31 December: all 978 texts. The comparison gave the same numbers as before |
| Same score from the container | On the laptop with the free search: 31 of 37 complete, 94 of 101 points (1 January). The last wrong claim found, "taken" in ምስጢረ ሜሮን, is corrected but not tested yet. **Open** on the real host |
| Invite codes, limits, spending stop | Done. Online: 12 questions a person each day, because a free key answers about 250 a day for everyone. Codes and limits are kept in a free database (Neon), because the free host erases its disk. Tested with a real database of the same kind on the laptop |
| No uploads, page pictures only | Done. The upload address and the whole PDFs are gone. A reader can open only pages that an answer showed |
| Phone layout and feedback buttons | Done, checked on a phone-sized screen. Feedback keeps the pages, never the question, so a "wrong" click does not say what was asked |
| Backups | Done for the laptop's list and the online one. Going back to an older version is **not tried**: it needs the real host |
| Amharic start page | Done. It shows the live books, and says that questions go to Google, that Google may use them, and that people may read them |
| Lead: hosting | **Decided: free only** |
| Lead: two accounts, private repository, Gemini key on the host, testers, Amharic wording | Open |

## Week 3 (11 to 17 Jan): private beta and more books

| Claude | Project lead |
|---|---|
| Deploy, then check speed, memory and errors on the server | Try it on a phone and send the first problems |
| Prepare 3 to 5 new books, one at a time; run the full test after each | Supply those books as clean PDFs with permission, including one on how ሜሮን is prepared |
| Fix the worst scanning errors through a correction list; the original text stays unchanged. Built on 26 December. 2 corrections are applied, 1 is no longer needed and 4 wait for approval in `backend/data/sources/corrections.json` | Check the listed words against the printed pages |
| Read two books again from the typed letters inside their PDFs. ህላዌ እግዚአብሔር is done and in the app (1 January). ምስጢረ ሜሮን was tested and taken out again (2 January); its test must be finished | **Approved for both books.** Check the joined words in `backend/data/layouts/halewotegziabher.json` (32) and `meron.json` (27) |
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

**Decided on 27 December 2026: free only.** The offers were checked on that day. Steps and limits: `docs/deploy.md`.

| Option | Good | Bad | Result |
|---|---|---|---|
| **Render free service + Neon free database** | No card asked for on their free pages, HTTPS, going back to an older version | Sleeps after 15 quiet minutes, then needs about a minute; 512 MB of memory | **Chosen** |
| Hugging Face Space | 16 GB of memory | Our kind of Space now needs a paid plan | No |
| Oracle free server | Large and always on | Halved in June 2026, sign-up is often refused, idle servers are taken back | No |
| Google Cloud free server | Always on | Needs a billing account with a card | No |
| Laptop plus a secure tunnel | Works today | Stops when the laptop sleeps | Only to show a few people for an hour |
| Rented server, 8 GB | Always on, private data stays with us | About 10 euros a month | Later, if there is money |

The search model (BGE-M3) needs over 2 GB, so it cannot run on any free host that fits us. Google's free search takes its place.

## Costs and what free means

- **The whole beta costs 0.** Nothing is charged with a free Gemini key: it stops at its limit instead.
- **The price of free is privacy.** Google may use free questions to improve its products, and people there may read them.
  The page says so before the reader asks. This changes the earlier plan, which wanted the paid key for this reason.
- **Google's rules for a free key:** no users in the European Economic Area, Switzerland or the United Kingdom, and
  not for people under 18. Choose testers in Ethiopia or elsewhere outside Europe.
- **Limits:** 500 requests a day, which is about 250 questions for all readers together and about 7 a minute.
- **If there is money later,** a paid key costs about 2.4 US cents a question (measured on 26 December), half of it for the
  second check. Paid questions are not used by Google to improve its products.
- **Domain name:** not needed. Render gives a free address.

## Lead's jobs that Claude cannot do

1. **Permissions.** የንስሐ ሕይወት and ሰማዕትነት አያምልጣችሁ are marked "All Rights Reserved". Write to the translators or publishers.
2. **A church reviewer.** One priest or teacher willing to read about 20 answers a week.
3. **Real questions.** They are the best guide to what to fix.
4. **Books.** For each one: a clean PDF, title, author, publisher, and where it came from.
5. **Accounts, payments and keys.** These stay in the lead's hands.

## Not this month

500 books, a native phone app, voice, full accounts with history, follow-up questions, and training our own model.
