FROM python:3.11-slim AS base

WORKDIR /app

RUN apt-get update && \
    apt-get install -y --no-install-recommends curl && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ app/
COPY data/ data/
COPY models/ models/
COPY static/ static/
COPY templates/ templates/

ENV HAWAS_HOST=0.0.0.0
ENV HAWAS_PORT=8000
ENV HAWAS_LOG_LEVEL=info
ENV HAWAS_WORKERS=1

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:${HAWAS_PORT}/health || exit 1

CMD uvicorn app.main:app \
    --host ${HAWAS_HOST} \
    --port ${HAWAS_PORT} \
    --log-level ${HAWAS_LOG_LEVEL} \
    --workers ${HAWAS_WORKERS}
