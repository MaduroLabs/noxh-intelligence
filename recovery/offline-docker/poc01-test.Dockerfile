FROM python:3.12-slim-bookworm AS build

ARG UV_VERSION=0.9.17
ARG SETUPTOOLS_VERSION=80.9.0
ARG WHEEL_VERSION=0.45.1

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy

COPY recovery/docker-artifacts/linux-x86_64 /wheelhouse

RUN python -m pip install --no-index --no-cache-dir --find-links=/wheelhouse \
    "uv==${UV_VERSION}" "setuptools==${SETUPTOOLS_VERSION}" "wheel==${WHEEL_VERSION}"

COPY experiments/poc-03-persistence /src/poc03
COPY experiments/poc-01-collection /src/poc01

WORKDIR /src/poc03
RUN uv build --offline --no-index --find-links=/wheelhouse --out-dir=/dist/poc03

WORKDIR /src/poc01
RUN uv build --offline --no-index --find-links=/wheelhouse --out-dir=/dist/poc01

FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy

COPY recovery/docker-artifacts/linux-x86_64 /wheelhouse
COPY --from=build /dist/poc03/noxh_poc_03_persistence-0.1.0-py3-none-any.whl /local/
COPY --from=build /dist/poc01/noxh_poc_01_collection-0.1.0-py3-none-any.whl /local/

RUN python -m pip install --no-index --no-cache-dir --find-links=/wheelhouse uv==0.9.17
RUN uv venv /opt/venv

ENV VIRTUAL_ENV=/opt/venv \
    PATH=/opt/venv/bin:$PATH

RUN uv pip install --python /opt/venv/bin/python --no-index --find-links=/wheelhouse --no-deps \
    alembic==1.20.1 annotated-types==0.8.0 anyio==4.16.0 certifi==2026.11.20 \
    colorama==0.4.6 greenlet==3.5.6 h11==0.16.0 httpcore==1.0.9 httpx==0.28.1 \
    idna==3.22 iniconfig==2.3.1 lxml==5.4.0 mako==1.4.3 markupsafe==3.0.4 \
    packaging==26.4 pluggy==1.7.0 psycopg==3.3.10 psycopg-binary==3.3.10 \
    pydantic==2.14.4 pydantic-core==2.50.5 pygments==2.21.0 pypdf==6.21.4 \
    pytest==9.2.0 sqlalchemy==2.0.59 typing-extensions==4.16.0 \
    typing-inspection==0.4.5 tzdata==2026.6

RUN uv pip install --python /opt/venv/bin/python --no-index --find-links=/wheelhouse --no-deps \
    /local/noxh_poc_03_persistence-0.1.0-py3-none-any.whl \
    /local/noxh_poc_01_collection-0.1.0-py3-none-any.whl

RUN python -c "import importlib.metadata as m; e={'alembic':'1.20.1','annotated-types':'0.8.0','anyio':'4.16.0','certifi':'2026.11.20','colorama':'0.4.6','greenlet':'3.5.6','h11':'0.16.0','httpcore':'1.0.9','httpx':'0.28.1','idna':'3.22','iniconfig':'2.3.1','lxml':'5.4.0','mako':'1.4.3','markupsafe':'3.0.4','packaging':'26.4','pluggy':'1.7.0','psycopg':'3.3.10','psycopg-binary':'3.3.10','pydantic':'2.14.4','pydantic-core':'2.50.5','pygments':'2.21.0','pypdf':'6.21.4','pytest':'9.2.0','sqlalchemy':'2.0.59','typing-extensions':'4.16.0','typing-inspection':'0.4.5','tzdata':'2026.6','noxh-poc-03-persistence':'0.1.0','noxh-poc-01-collection':'0.1.0'}; a={k:m.version(k) for k in e}; assert a==e,(a,e)"

WORKDIR /workspace/experiments/poc-01-collection
COPY experiments/poc-03-persistence /workspace/experiments/poc-03-persistence
COPY experiments/poc-01-collection /workspace/experiments/poc-01-collection

ENV POC01_ALLOW_LIVE_SMOKE=0 \
    POC01_RAW_ROOT=/tmp/noxh-poc01-raw
ENTRYPOINT ["python", "-m", "pytest"]
