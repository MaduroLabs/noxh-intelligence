# TECHNOLOGY STACK BASELINE — NOXH Intelligence

**Phiên bản:** 0.1
**Ngày hiệu lực tài liệu:** 2026-12-29
**Trạng thái:** Baseline công nghệ v0.1 để lập kế hoạch triển khai; Gate A **PASS có điều kiện / READY WITH NON-BLOCKING WARNINGS** trong phạm vi experimental
**Phạm vi:** Chốt hướng stack, policy và các điều kiện chuyển đổi; không phải production-readiness approval

> Tài liệu này là đầu ra của Task 8.3. Nó chỉ thay thế trạng thái “đề xuất” của `TECH_STACK_PROPOSAL.md` cho các lựa chọn được ghi rõ ở đây. Product/Research/Architecture/Domain Baseline vẫn là ràng buộc. Các mục ghi **owner decision unresolved** chưa được suy diễn thành phê duyệt.

> Task này chỉ thay đổi tài liệu. Không cài dependencies, không chạy Project Scaffolding, không chạy POC-02, không provision infrastructure, không đổi owner configuration và không đưa credentials, secrets, PII hoặc raw source nhạy cảm vào repository.

## 1. Quyết định baseline

### 1.1. Primary v0.1 stack

| Layer | Primary baseline | Rationale và boundary | Trạng thái pin/approval |
|---|---|---|---|
| Application shape | Modular monolith + API process + background worker/scheduler process | Giữ domain boundary, transaction local và vận hành phù hợp một developer; logical module không tự động là microservice | **Primary**; process topology cụ thể chờ scaffolding |
| Backend runtime | Python 3.12.x | Cùng runtime cho API, collection, PDF/processing và worker; POC đã chạy Python 3.12 | **Primary**; exact patch/base-image digest unresolved |
| HTTP API | FastAPI + OpenAPI | Typed contract, health/readiness và application API; handler không chứa domain policy trực tiếp | **Primary**; exact package pin unresolved |
| Schema/config | Pydantic v2 | Request/response/config/AI candidate schema; không thay thế business invariant hoặc policy gate | **Primary**; exact minor pin unresolved |
| Persistence | SQLAlchemy 2 + psycopg 3 + Alembic | Repository/transaction/locking tách khỏi domain; migration phải reviewable và versioned | **Primary**; exact package pins unresolved |
| Structured store | PostgreSQL; PostgreSQL 19 là Gate A validation target | Constraint, transaction, locking, FTS, `pg_trgm`, job state và outbox cùng một nơi | **Primary**; permanent supported-major/digest owner decision unresolved |
| Dependency management | `pyproject.toml` + `uv.lock`; `uv sync --locked`/`uv run --locked` trong image/CI | Reproducible resolution, hash verification và platform markers; không dùng floating install trong CI | **Policy accepted**; exact project lock tạo ở scaffolding |
| Durable execution | Application-owned PostgreSQL tables: `LogicalJob`, `Execution`, lease/fencing, checkpoint, outbox/receipt và DLQ state | Khớp Gate A invariants; at-least-once delivery, idempotent consumer, reconciliation; chưa thêm broker | **Primary**; one-host only until benchmark |
| Collection | HTTPX + Source Adapter contract; static HTML parser đã kiểm tra fixture + pypdf cho PDF text | Source capability/permission/provenance được giữ ở boundary; Facebook không phải hard dependency | **Primary**; parser package pin và POC-02 boundary unresolved |
| Raw evidence | Local filesystem qua `RawEvidenceStore` abstraction, metadata/hash trong PostgreSQL | Ít thành phần cho v0.1; phải có quota, retention, access control, hash, backup ngoài host và không serve trực tiếp | **Primary candidate**; production retention/backup approval unresolved |
| Search | PostgreSQL FTS + `pg_trgm` + accent-insensitive search projection | Đủ cho source/project search nền, không thêm search service trước benchmark | **Primary**; Vietnamese recall chưa đo đầy đủ |
| Web UI | React + TypeScript + Vite; React Router, TanStack Query, React Hook Form, Zod và MUI khi operator UI cần | SPA project-centric, không cần SSR cho baseline hiện tại; client validation không thay backend AuthZ | **Primary nếu UI nằm trong v0.1**; public-vs-operator scope unresolved |
| Test | pytest cho backend/domain/integration; Vitest + Testing Library khi có frontend; Playwright chỉ cho UI smoke | Test behavior/contract và critical flow; Playwright không mặc định là collection runtime | **Primary quality policy**; exact tool pins unresolved |
| Packaging | Docker image + Compose cho local/PoC; CI build artifact `linux/amd64` và `linux/arm64` | Production không build trên host; artifact phải được kiểm tra theo architecture và digest trước khi deploy | **Primary direction**; POC-09 chưa chạy |
| Observability | Structured JSON logs, health/readiness, source/run/job/cost metrics và audit | Đủ operational signal nền; log phải redact secrets/PII | **Primary policy**; metric schema chờ scaffolding |
| Secrets | Runtime environment/secret file hoặc mechanism ngoài image/repository | Không commit secret thật, không bake secret vào image, không log credential | **Primary policy**; mechanism/provider owner decision unresolved |

### 1.2. Không nằm trong v0.1 primary runtime

- `AIProvider` port có thể được tạo để giữ boundary, nhưng OpenAI SDK/model, Structured Outputs, Batch và AI policy gate là phạm vi v0.2/POC-07; không đưa provider/model vào v0.1 chỉ vì có trong target dài hạn.
- Playwright là adapter conditional cho nguồn được phép và thật sự cần JavaScript; không bật mặc định và không dùng để vượt access control.
- Tesseract và Vietnamese trained data là conditional sau POC-02; PDF scan không được coi là capability đã sẵn sàng.
- Caddy là candidate reverse proxy/TLS trước staging hoặc production, chưa phải local application dependency. Nginx/managed TLS chỉ được chọn theo owner/hosting decision.
- Backup PostgreSQL + raw/off-host copy + restore drill là điều kiện trước khi dùng dữ liệu thật ở staging/production; tool, encryption, retention và provider chưa được chốt.

## 2. Rationale và các invariant không đổi

Baseline này chọn ít runtime và ít stateful service để giảm operational surface, nhưng không giản lược các invariant đã được Gate A kiểm chứng:

1. Domain/application layer không gọi trực tiếp framework, driver, storage vendor hoặc AI SDK; dùng port/adapter.
2. Raw evidence, structured metadata, provenance, audit và canonical state có boundary riêng; raw không được serve như canonical.
3. Domain mutation, audit, stage transition và durable intent ghi cùng local transaction khi thuộc cùng boundary. External source, filesystem, database và provider không được giả định có distributed transaction.
4. Dispatch at-least-once; consumer phải idempotent. Lease/fencing, ownership/version check và receipt bảo vệ protected mutation.
5. Checkpoint collection và processing watermark độc lập; unresolved item không được bị bỏ qua để tạo `covered` giả.
6. Nội dung ngoài hệ thống là untrusted data, không phải instruction. SSRF/DNS rebinding, redirect, file/resource limit, parser isolation, prompt-injection boundary, redaction và AuthZ là policy/deployment controls bắt buộc.
7. Facebook là capability/permission-gated source; manual ingestion và official-source lane phải tiếp tục được khi Facebook unavailable.
8. Không có tuyên bố production readiness, exactly-once transport, HA, measured VPS sizing, RTO/RPO, 24/7 operation hoặc full multi-architecture acceptance trong tài liệu này.

## 3. Platform compatibility baseline

| Platform | Baseline use | Evidence hiện có | Giới hạn cần giữ |
|---|---|---|---|
| macOS ARM64 | Development, Docker-native PoC validation | Gate A integrated source chạy trong cached `linux/arm64` images với PostgreSQL 19; POC-01 63, POC-03 19, POC-04 28, POC-05 26 tests PASS; POC-05 critical race/crash/bridge subset 8 tests × 3 runs PASS | Fresh Docker rebuild bị BLOCKED ở Docker Desktop digest/credential resolution; cached validation không phải fresh-build PASS |
| Linux x86-64 | Recovery/CI candidate và development compatibility | POC-01 Ubuntu recovery/remediation và POC-04 historical independent review có kết quả PASS theo report | Current canonical POC-05 queue chưa chạy trên Ubuntu x86-64; không suy diễn thành Gate A full cross-arch acceptance |
| Linux ARM64 | Target artifact và one-host candidate | ARM64 Docker validation của Gate A đã chạy trên PostgreSQL 19 bằng cached images | POC-09 multi-arch artifact, manifest/digest, browser/native package và resource benchmark chưa chạy |
| Linux x86-64 artifact | Target artifact và CI candidate | Có historical Linux x86-64 container/recovery evidence cho một số POC | Chưa có fresh current multi-arch build/smoke acceptance cho toàn bộ stack |

Platform rule: mọi native dependency, browser binary, OCR engine/trained data và base image phải được kiểm tra trên từng architecture cần hỗ trợ. macOS ARM64 là dev platform; production không phụ thuộc máy cá nhân.

## 4. Version và dependency pinning policy

### 4.1. Baseline version decisions

| Item | Baseline policy | Current evidence/status |
|---|---|---|
| Python | Pin minor line `>=3.12,<3.13` trong project; pin exact patch và image digest khi scaffolding | POC images dùng Python 3.12.x; exact patch chưa là project baseline |
| PostgreSQL | Pin one supported major and immutable image reference per environment; migrations target that major | Gate A đã validate trên `postgres:19`; chọn major/digest lâu dài là owner decision unresolved |
| `uv` | Pin CLI version in build image/CI and require lockfile-consistent `--locked` commands | POC lock evidence dùng `uv` 0.9.17; chưa phải final project pin |
| Direct dependencies | Exact versions in `pyproject.toml`; transitive versions/hashes in committed `uv.lock`; frontend exact versions in committed package lock | POC lock versions are evidence only, not automatic v0.1 release pins |
| Native/system dependencies | Pin base image digest, OS package repository/snapshot where practical, architecture markers and build inputs | Not finalized before Project Scaffolding/POC-02/POC-09 |
| Updates | Security/bug fixes are reviewed as lockfile changes with test, license and security output; no unreviewed floating upgrade | Policy accepted; owner/reviewer workflow unresolved |
| Rollback | Retain prior lockfile and immutable image/artifact digest; rollback by artifact/config selection, never by editing a populated migration history in place | Required policy; no production artifact exists |

### 4.2. Measured versions are not release pins

The following versions appear in Gate A/PoC lock evidence and help reproduce historical validation: SQLAlchemy 2.0.59, psycopg 3.3.10, Alembic 1.20.1, Pydantic 2.14.4, HTTPX 0.28.1, lxml 5.4.0, pypdf 6.21.4, pytest 9.2.0 and `uv` 0.9.17. They must not be copied into a production claim or treated as approved release pins without a new lockfile, license graph, security review and cross-platform verification.

### 4.3. Dependency change gates

A dependency may enter the primary v0.1 implementation only when its lockfile entry, license/source notice, supported architectures, security posture, test coverage, rollback path and owner decision are recorded. A dependency that is only useful for a conditional capability stays out of the default image and lock group until its gate is met.

## 5. License, security và secret-handling policy

### 5.1. License and supply chain

- Repository license remains MIT. Default dependency posture is permissive: MIT, BSD, Apache-2.0 or PostgreSQL License, subject to review of the complete transitive graph.
- Native packages, browser binaries, OCR engines and trained data are separate license/supply-chain items; a license on the Python/Node wrapper is not enough.
- Scaffolding must produce a dependency inventory/SBOM or equivalent, license report, required notices and vulnerability scan before an artifact is considered releasable. Unknown, incompatible or unreviewed licenses are blocked by default.
- `openai` SDK/API, managed services and hosted providers introduce vendor, data-policy and cost dependencies even when their code license is permissive. They remain behind adapters and require owner approval.

### 5.2. Security boundary

- Validate scheme, source allowlist, DNS/IP and every redirect hop; block loopback, link-local, private, metadata and disallowed destinations, including DNS rebinding cases.
- Apply timeout, memory/disk/page/archive/decompression, crawl-depth, concurrency, rate and egress budgets to fetchers, parsers, Playwright and OCR.
- Validate file magic/MIME/size/page limits; parser/AI processes do not read secrets or canonical DB credentials and source content is data, not executable instruction.
- Enforce AuthZ/classification for raw evidence; render escaped/sanitized output; redact credentials, tokens, PII and sensitive source content from logs.
- Do not claim these controls are provided automatically by HTTPX, a parser, Docker or an AI provider; they require tests and deployment configuration.

### 5.3. Secrets and data

- Repository may contain only synthetic fixtures, non-secret examples and `.env.example`-style names. No real API key, password, token, private key, credential, PII or sensitive raw source.
- Secrets enter at runtime through an owner-approved external mechanism and are not baked into source, lockfiles, images, logs, fixtures or crash reports.
- Provider tokens, database credentials and backup keys require least privilege, rotation/revocation and access audit. Exact mechanism is unresolved; do not change owner configuration in this task.

## 6. Decision register: primary, deferred, conditional and rejected

### 6.1. Primary decisions and switching triggers

| Decision | Primary | Alternative | Switch trigger | Rollback/safety path |
|---|---|---|---|---|
| Backend | Python + FastAPI | TypeScript + NestJS | Approved team/skill or integration evidence shows TypeScript materially reduces risk, and API/worker benchmark passes | Keep domain/application ports stable; replace web/worker adapters behind contract tests |
| Structured DB | PostgreSQL | MySQL/MariaDB or managed PostgreSQL | Required extension/locking/FTS or measured resource/ops constraint cannot be met, with migration/provenance review | Export/restore through versioned repositories; no in-place engine switch on live data |
| Durable queue | PostgreSQL job/outbox tables | External broker or durable execution engine | Measured claim contention, throughput, recovery or ownership requirement exceeds approved one-host target | Keep `LogicalJob`/`Execution`/receipt contract; dual-write is not implicit, migration must be designed and tested |
| Raw storage | Local filesystem adapter | S3-compatible object storage | Disk, backup, retention, multi-host or restore evidence exceeds target and policy/cost are approved | Preserve `RawEvidenceStore` references and hashes; migrate with verify-before-delete and reconciliation |
| Frontend | React + TypeScript + Vite | Next.js | Approved SEO/SSR/public-rendering requirement or measured delivery constraint | Keep Application API and route contracts; static operator UI remains fallback |
| HTML/PDF path | HTTPX + static parser + pypdf | Playwright or another parser | Permitted source needs JS, or fixture/security/accuracy evidence shows current parser insufficient | Keep Source Adapter and raw/provenance contract; conditional adapter can be disabled per source |
| OCR | No default OCR; Tesseract conditional | Other OCR/provider | POC-02 shows Vietnamese scan need, accuracy, ARM64/resource and license/data conditions pass | OCR output remains derived/untrusted; disable lane and retain raw if gate fails |
| AI | No provider runtime in v0.1; `AIProvider` boundary | OpenAI or another provider in v0.2 | POC-07 and owner approval satisfy grounding, privacy, quota, cost and quality gates | Fake/manual/rule path remains valid; provider adapter can be replaced without canonical rewrite |
| Reverse proxy | Caddy candidate | Nginx/managed TLS | Hosting/operations evidence makes another option safer or supportable | Keep API/auth/TLS policy outside frontend; switch at deployment boundary |

### 6.2. Deferred alternatives

The following are intentionally not default v0.1 dependencies or deployment units: Redis, Kafka, RabbitMQ, Celery/RQ/Dramatiq as a broker-dependent queue, Temporal or another external durable execution engine, `pgvector`/vector DB, external search engine, Kubernetes, service mesh, microservices, multi-host HA, local LLM/GPU, S3-compatible storage before the local-store trigger, managed database before one-host evidence, Next.js without SSR/SEO need, LangChain/LlamaIndex, OpenAI Batch before v0.2 cost/policy approval, and Prometheus/OpenTelemetry/Sentry before measured operational need.

### 6.3. Conditional alternatives

Playwright, Tesseract, OpenAI API/SDK, Batch, Caddy, S3-compatible storage, managed PostgreSQL, a public UI, and any provider-specific identity or backup service may be introduced only after their trigger, fixture/security/license/resource evidence and owner decision are recorded. “Conditional” is not an approval to install or provision them now.

### 6.4. Rejected for v0.1

- AI SDK writing canonical state directly, or treating AI confidence as official verification.
- Cron/systemd timer used as the durable queue, or observation time used as idempotency identity.
- Browser scraping to bypass access control, Facebook scraping without permitted capability, or source instructions executed as commands.
- Generic JSON/EAV as the sole store for domain data, or silent schema/migration rewrites on populated data.
- Building dependencies or production images directly on the production host.
- Committing secrets, credentials, real PII or sensitive raw source to the repository.

## 7. Gate A evidence reconciliation

| Evidence | Reconciled result | What it supports | Non-blocking limitation preserved |
|---|---|---|---|
| POC-01 | 63 tests PASS in current integrated Gate A ARM64 regression; historical Ubuntu recovery/remediation also documented | HTTP/security boundary, raw store integrity, HTML/PDF fixture path, identity/provenance direction | Live official-source collection remains opt-in/blocked by permission policy; recovery fixtures are not claimed byte-identical to all original Mac fixtures; POC-02 parser sandbox/OCR is not complete |
| POC-03 | 19 tests PASS on PostgreSQL 19; identity A→B→A/provenance/constraints are experimental evidence | PostgreSQL + SQLAlchemy/psycopg + repository/identity direction | PoC migration uses metadata-based draft paths; raw blob adapter, backup/restore, throughput and production migration policy are not complete |
| POC-04 | 28 tests PASS, including retained watermark/association integrity regressions; historical crash matrix A–J 10/10 PASS | Transactional outbox, at-least-once handoff, idempotent consumer and reconciliation direction | No production scheduler/broker/distributed ownership; POC-04 migration technical debt remains; fresh x86-64 Docker image acceptance is not established |
| POC-05 | 26 tests PASS on canonical Mac ARM64; critical race/crash/bridge subset 8 tests × 3 runs PASS; fresh empty migration roundtrip PASS; populated destructive downgrade refuses clearly | PostgreSQL-backed job state, stable logical identity, lease/fencing, protected mutation, receipt, checkpoint/watermark and bridge semantics | No Ubuntu x86-64 current queue run, production scheduler/renewal service, distributed fencing, automatic orphan cleanup, VPS/resource benchmark or production migration chain |
| Build/reproducibility | Cached ARM64 images with integrated source were validated | Current Gate A experimental reproducibility path | Fresh Docker rebuild is BLOCKED at Docker Desktop digest/credential resolution after base digest resolution; it remains a warning, not a build PASS |

**Gate A conclusion:** The evidence is sufficient to document the primary v0.1 technology direction and proceed to the next separately authorized phase, Project Scaffolding. It is not sufficient to claim production readiness, complete cross-architecture acceptance, backup/restore readiness, parser/OCR readiness, measured resource fit, live-source permission, provider approval or immutable production migrations.

## 8. Exact verification commands

Commands in this section are the canonical verification references. The documentation checks below were run for Task 8.3. PoC rerun commands are recorded for the next authorized phase and were **not** run by this documentation-only task; they may build images, sync dependencies or use dedicated PoC volumes.

### 8.1. Documentation integrity (run for this task)

```bash
git diff --check
git status --short
git diff --name-only -- docs/engineering/TECH_STACK_BASELINE.md docs/engineering/PROGRESS.md
```

Expected scope after this task: only `docs/engineering/TECH_STACK_BASELINE.md` and `docs/engineering/PROGRESS.md` are changed. `git diff --check` must produce no output and exit 0.

### 8.2. Gate A PoC reference reruns (not run in Task 8.3)

```bash
cd experiments/poc-01-collection
docker compose build test
docker compose up -d postgres
docker compose run --rm test uv run --locked pytest
```

```bash
cd experiments/poc-03-persistence
docker compose build test
docker compose up -d postgres
docker compose run --rm test uv run --locked pytest
```

```bash
cd experiments/poc-04-outbox-recovery
docker compose build test
docker compose up -d postgres
docker compose run --rm test uv run --locked pytest -q
docker compose run --rm test uv run --locked alembic upgrade head
```

```bash
cd experiments/poc-05-job-queue
docker compose build test
docker compose up -d postgres
docker compose run --rm test uv run --locked pytest
docker compose run --rm test uv run --locked alembic upgrade head
docker compose run --rm test uv run --locked alembic downgrade base
docker compose run --rm test uv run --locked alembic upgrade head
```

### 8.3. Platform and lock checks (scaffolding/CI gate)

```bash
uname -m
docker version --format 'client={{.Client.Version}} server={{.Server.Version}} arch={{.Server.Arch}}'
docker buildx imagetools inspect IMAGE_REF@sha256:DIGEST
```

Inside each locked build/test environment:

```bash
uv lock --check
python -m compileall -q src tests
```

After Project Scaffolding defines the project paths and tools, CI must run the exact locked equivalents of:

```bash
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy <typed-source-path>
uv run --locked pytest
```

The frontend must add its exact package-manager lock commands only when the frontend exists; no frontend toolchain is currently installed or assumed by this baseline.

### 8.4. Required pre-release gates (not satisfied by Task 8.3)

CI must verify both Linux artifacts, dependency/license inventory, secret scan, security scan, migration behavior on a clean database, health smoke, raw/DB backup restore, and resource behavior on the approved target. A command or a passing fixture does not waive the owner decisions and limitations in sections 7 and 9.

## 9. Explicit unresolved owner decisions

| Decision | Owner action required | Blocking point |
|---|---|---|
| Python exact patch, base image digest and PostgreSQL supported major/image digest | Approve exact runtime/image pins after scaffolding matrix | Before project lockfile/artifact baseline |
| Frontend scope | Decide operator/API slice only versus public UI in v0.1; approve any SEO/SSR requirement | Before frontend scaffolding |
| Authentication and authorization integration | Choose protocol/provider or app-owned mechanism, public/private scope and secret delivery mechanism | Before non-local application access |
| Source permission and Facebook lane | Approve source URLs, retention/automated-access terms and whether Facebook is authorized or manual-only | Before live collection or source credentials |
| Raw retention and data classification | Approve retention, purge/legal hold, access roles and treatment of source PII/sensitive documents | Before real raw data |
| Backup and recovery | Choose backup provider/tool, encryption/key ownership, off-host location, retention and measured RTO/RPO | Before staging/production data |
| Parser isolation/OCR | Approve POC-02 scope, sandbox boundary, Tesseract/trained-data policy and supported architectures | Before scan/OCR capability or real untrusted files |
| AI provider and budget | Approve provider/model, data policy, quota, token/cost budget, Batch use and review policy | Before POC-07 or AI calls |
| CI/artifact/hosting | Choose CI runners, registry, signing/attestation, VPS/provider and whether ARM64 production is required | Before POC-09/staging |
| License and security release gate | Approve exact allowlist, notice/SBOM format, vulnerability response and exception process | Before distributing an artifact |
| Queue/resource switch thresholds | Approve measurable contention/latency/resource thresholds for broker, storage or topology changes | Before replacing PostgreSQL-backed execution or committing to VPS sizing |

No owner name, credential, private endpoint or PII is recorded here. An unresolved decision remains unresolved until an owner records an explicit approval in the appropriate project decision artifact.

## 10. Scope handoff

Task 8.3 is complete when this baseline and the progress update are present and documentation integrity checks pass. The next step is Project Scaffolding under its own authorization. POC-02, POC-07/08/09/10, live collection, infrastructure provisioning, dependency installation, owner configuration changes and production-readiness decisions remain outside this task.

## 11. Source documents

- [Technology Stack Proposal](./TECH_STACK_PROPOSAL.md) — historical proposal reconciled by this baseline.
- [Technology Stack Evaluation](./TECH_STACK_EVALUATION.md) — evaluation criteria and alternatives.
- [Engineering Progress](./PROGRESS.md) — Gate A evidence and current blockers.
- [POC Plan](./POC_PLAN.md) — gates, follow-on evidence and owner approvals.
- [POC-01 report](../../experiments/poc-01-collection/POC_REPORT.md), [POC-03 report](../../experiments/poc-03-persistence/POC_REPORT.md), [POC-04 report](../../experiments/poc-04-outbox-recovery/POC_REPORT.md), [POC-05 report](../../experiments/poc-05-job-queue/POC_REPORT.md).
