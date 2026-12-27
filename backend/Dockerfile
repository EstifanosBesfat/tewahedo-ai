# The app for the free host. scripts/prepare_deploy.py puts this file, the code, the page and
# the live books together in deploy/, and the host builds from there. Steps: docs/deploy.md
FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements-server.txt constraints.txt ./
RUN pip install --no-cache-dir -r requirements-server.txt -c constraints.txt
COPY app ./app
COPY page ./page
COPY data ./data
# The free host has a tenth of a processor, so everything possible is done here already.
RUN python -m compileall -q app && useradd app
# Only invited people. One thread for arithmetic: more would only take memory.
ENV TEWAHEDO_REQUIRE_INVITE=1 OPENBLAS_NUM_THREADS=1 \
    TEWAHEDO_VECTOR_STORE=data/vectorstore/gemini-6-books
USER app
# The host chooses the port. One process: the daily limits are counted inside it.
CMD ["sh", "-c", "exec uvicorn --factory app.site:create_site --host 0.0.0.0 --port ${PORT:-10000}"]
