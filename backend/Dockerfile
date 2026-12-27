# One version of the app: the code together with the books it answers from, so going
# back to an older version brings back its books too. Steps: docs/deploy.md
FROM python:3.13-slim AS base
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements-server.txt constraints.txt ./
RUN pip install --no-cache-dir -r requirements-server.txt -c constraints.txt

FROM base AS books
COPY . .
RUN python -m scripts.collect_live_books /books

FROM base
# On the internet: only invited people. The search model is mounted, never downloaded.
ENV TEWAHEDO_REQUIRE_INVITE=1 TEWAHEDO_STATE_DIR=/state HF_HUB_OFFLINE=1
RUN useradd --create-home app && install -d -o app /state
COPY app ./app
COPY scripts ./scripts
COPY --from=books --chown=app /books ./data
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=5m CMD ["python", "-c", "import json, urllib.request as r; assert json.load(r.urlopen('http://127.0.0.1:8000/health'))['resources'] != 'failed'"]
# One process only: each one would load its own copy of the search model.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
