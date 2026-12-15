FROM python:3.12-slim-bookworm

ARG UV_VERSION=0.9.17

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

RUN python -m pip install --no-cache-dir "uv==${UV_VERSION}"

WORKDIR /workspace

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --group dev

COPY . ./

ENTRYPOINT ["uv", "run", "--locked"]
