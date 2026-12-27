# Tewahedo AI

Project layout for the Tewahedo AI application.

```
tewahedo-ai/
├── backend/
│   ├── app/                 Application code
│   ├── scripts/             Utility and data scripts
│   ├── data/
│   │   ├── raw/             Original source files
│   │   ├── extracted/       Extracted text and intermediate output
│   │   └── processed/       Cleaned data ready for use
│   ├── tests/               Backend tests
│   └── requirements.txt     Python dependencies
├── frontend/                Client application
├── render.yaml              Settings for the free host (see docs/deploy.md)
└── README.md
```

## Backend

Python service. Dependencies go in `backend/requirements.txt`. Source data moves from `data/raw` through `data/extracted` into `data/processed`.

Document ingestion uses PyMuPDF first and falls back page-by-page to Tesseract
OCR when direct text is missing or unusable. Tesseract must be installed with
the Amharic `amh` language model.

From `backend/`, extract a PDF already stored in `data/raw/`:

```powershell
.\.venv\Scripts\python.exe scripts\extract_pdf.py document.pdf
```

## Gemini answers

Live answers use Gemini Flash through the free Google AI Studio API. The key stays in `backend/.env`, which Git ignores. `scripts/answer_question.py` calls `GEMINI_MODEL` and does not substitute another model. Retrieval, the prompt, abstention, and citation checks are the same path as before.

Create a key at [Google AI Studio](https://aistudio.google.com/apikey), then put these lines in `backend/.env`. Paste the key only in that file. Do not paste it into chat, source files, or tests:

```
GEMINI_API_KEY=
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_TIMEOUT_SECONDS=60
```

`gemini-3.5-flash-lite` is the model the answers were tested with. `backend/.env.example` lists the same names, and the prices the daily spending stop counts with.

The Groq sample scripts still read `GROQ_API_KEY` and `GROQ_MODEL`. Those scripts are separate from `answer_question.py`.

From `backend/`, install dependencies and confirm Git ignores the key file without printing it:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
git check-ignore -v backend/.env
```

`git check-ignore` should name `.gitignore`. It should not ignore `backend/.env.example`.

Start the server from `backend/`. Books are added with scripts, never over the network:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Ask one question from `backend/`. The first run loads the local BGE-M3 retrieval model, then sends the top retrieved parent passages to Gemini:

```powershell
.\.venv\Scripts\python.exe scripts\answer_question.py "ሰንበትን የማክበር ትእዛዝ መቼ ተሰጠ?"
```

A four-question Groq sample writes `backend/data/evaluation/groq-answer-sample.json` and does not replace the frozen retrieval files:

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_groq_sample.py
```

If Gemini rejects the key, the process exits with `authentication`. A rate limit exits with `rate_limit`. An unknown or unavailable model exits with `model_unavailable` and is not replaced. A missing key exits with the message to set `GEMINI_API_KEY` in `backend/.env`.

## Frontend

The Amharic page lives in `frontend/`. Start the server first, then run `npm run dev` there and open http://localhost:3000. The page reaches the server under its own address, at `/api`.

On your own computer no invite code is needed. On the internet, `TEWAHEDO_REQUIRE_INVITE=1` closes everything to people without one.

## Put it on the internet

See [docs/deploy.md](docs/deploy.md) for the free host: starting, updating, going back, testers, limits and backups.
