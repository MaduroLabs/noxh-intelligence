FROM python:3.12-slim-bookworm

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN python -m pip install --no-cache-dir "uv==0.9.17"
WORKDIR /workspace
COPY experiments/poc-01-collection /workspace/experiments/poc-01-collection
COPY experiments/poc-03-persistence /workspace/experiments/poc-03-persistence
COPY experiments/poc-04-outbox-recovery /workspace/experiments/poc-04-outbox-recovery
COPY experiments/poc-05-job-queue /workspace/experiments/poc-05-job-queue
RUN uv sync --project experiments/poc-05-job-queue --group dev --locked
WORKDIR /workspace/experiments/poc-05-job-queue
