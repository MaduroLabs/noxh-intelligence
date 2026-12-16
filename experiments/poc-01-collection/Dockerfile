FROM python:3.12-slim-bookworm

ARG UV_VERSION=0.9.17

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_HTTP_TIMEOUT=120

RUN python -m pip install --no-cache-dir "uv==${UV_VERSION}"

WORKDIR /workspace/experiments/poc-01-collection

COPY experiments/poc-03-persistence /workspace/experiments/poc-03-persistence
COPY experiments/poc-01-collection/pyproject.toml experiments/poc-01-collection/uv.lock ./
RUN uv sync --locked --group dev

COPY experiments/poc-01-collection .

ENTRYPOINT ["uv", "run", "--locked"]
