# TECH STACK PROPOSAL — NOXH Intelligence

**Phiên bản:** 0.1  
**Ngày:** 2026-12-15  
**Trạng thái:** Đề xuất để review; chưa phê duyệt và chưa triển khai  
**Cơ sở:** Technology Evaluation và các Product/Research/Architecture/Domain Baseline  

> Đây là một phương án stack nhất quán để đưa vào PoC và Project Scaffolding sau khi được phê duyệt. Không có nội dung nào trong tài liệu này cho phép cài dependencies, tạo schema hoặc provision hạ tầng.

## 1. Nguyên tắc đề xuất

1. Chọn ít thành phần đủ cho vertical slice v0.1; mỗi dependency phải có lý do vận hành.
2. Giữ domain/application layer độc lập khỏi framework, database driver, AI provider và storage vendor.
3. Dùng PostgreSQL làm structured system of record; không thêm broker/cache/vector DB khi chưa có số liệu chứng minh.
4. Dùng background worker cho pipeline dài; API chỉ nhận command/query ngắn.
5. Ghi domain mutation, audit và durable job/event intent trong cùng local transaction; giao at-least-once và idempotent consumer.
6. Raw Evidence đi qua abstraction, không được phục vụ trực tiếp; retention/deletion có audit.
7. AI chỉ tạo output có schema và evidence reference; policy gate mới được phát hành canonical command.
8. CI xây artifact/image cho Linux ARM64 và x86-64; production chỉ deploy artifact đã build.
9. Mọi giả định về Facebook, AI quota, OCR, parser isolation và resource phải có PoC hoặc trạng thái rõ ràng.

## 2. Stack chính đề xuất

| Layer | Lựa chọn chính | Phạm vi bắt đầu | Phân loại |
|---|---|---|---|
| Web UI | React + TypeScript + Vite | v0.1 có màn hình vận hành tối thiểu; mở rộng project/newsfeed từ v0.2 | Required v0.1 |
| UI routing | React Router | Khi có Web Application | Required v0.1 |
| Server state | TanStack Query | Query/mutation Application API, trạng thái pending/stale | Required v0.1 nếu có UI |
| Forms | React Hook Form + Zod | Source config/manual ingestion/admin forms | Required v0.1 nếu có form |
| UI kit | MUI | Bảng, form, dialog, state label tiếng Việt | Proposed v0.1; xác nhận bundle/a11y |
| Frontend test | Vitest + Testing Library; Playwright smoke khi có flow | Component/API contract; E2E critical path | Required quality gate; E2E tăng dần |
| Backend runtime | Python (target stable minor có wheel coverage cho ARM64/x86-64) | Một modular backend và worker runtime | Required v0.1 |
| HTTP API | FastAPI + OpenAPI | Application API, health/readiness | Required v0.1 |
| Schema/config | Pydantic v2 | API/config/AI typed output; không thay business policy | Required v0.1 |
| Persistence | SQLAlchemy 2 + psycopg 3 | Repository/transaction/locking | Required v0.1 |
| Migration | Alembic | Versioned schema từ scaffolding | Required v0.1 |
| Python dependencies | `uv` + `pyproject.toml` + lockfile | Local/CI/reproducible artifact | Proposed v0.1 |
| Structured DB | PostgreSQL supported major tại thời điểm scaffold | Source/job/raw metadata/audit v0.1; domain mở rộng theo MVP | Required v0.1 |
| Raw storage | Local filesystem qua `RawEvidenceStore` | Raw metadata + blob/file có quota và retention | Required v0.1 nếu lưu dữ liệu thật |
| Object storage | S3-compatible adapter | Chỉ khi local disk/backup/scale không đủ | Optional/deferred |
| Job state | Application-owned PostgreSQL tables | `LogicalJob`, `Execution`, `Lease`, `Outbox`, checkpoint, DLQ | Required v0.1 |
| Scheduler | Scheduler loop trong worker tạo durable intent | Monitoring schedule và retry | Required v0.1 |
| HTTP collection | HTTPX + Source Adapter contract | HTML/API/PDF entry points được phép | Required v0.1 |
| HTML | Parser đã qua fixture/security check, ưu tiên lxml-class parser | Static HTML trước | Required v0.1 |
| PDF | pypdf trước; parser bổ sung sau fixture | PDF text extraction | Required v0.1 nếu nguồn PDF được bật |
| OCR | Tesseract/Vietnamese data là adapter có điều kiện | Chỉ scan fixture sau POC-02 | Optional v0.1; required khi source scan thật |
| Dynamic web | Playwright adapter | Không bật mặc định; chỉ nguồn cần JS và được phép | Deferred/conditional |
| AI port | `AIProvider` capability interface | Không để domain gọi SDK trực tiếp | Required v0.2; port có thể tạo sớm |
| AI provider | OpenAI API + official Python SDK | Extraction/classification sau v0.1 | Preferred v0.2; chưa chốt model |
| AI format | Structured Outputs/JSON Schema + Pydantic | Typed `AIOutput` và evidence refs | Required v0.2 |
| AI backfill | OpenAI Batch API nếu policy/cost/quota phù hợp | Backfill classification/extraction | Optional v0.2 |
| Search | PostgreSQL FTS + `pg_trgm` + accent-insensitive projection | Source/project/search v0.1/v0.2 | Required v0.1 nền, mở rộng v0.2 |
| Embedding | Không dùng mặc định | Chỉ sau entity-resolution benchmark | Deferred |
| Reverse proxy | Caddy candidate | TLS/inbound routing one host | Proposed before production |
| Packaging | Docker image + Compose local/one-host | API/worker/scheduler/DB/raw volume | Required before staging/prod |
| CI/CD | GitHub Actions build/test/license/security/multi-arch artifact | Deploy artifact, không build production | Required before production |
| Secrets | Runtime env/file/secret mechanism ngoài image | Không có secrets trong repo | Required v0.1 |
| Observability | JSON log, health, run/source/job/cost metrics, audit | Không cần Prometheus riêng ban đầu | Required v0.1 |
| Backup | PostgreSQL backup + raw backup ngoài host + restore drill | Encryption/retention/policy theo phê duyệt | Required khi v0.1 có dữ liệu thật |

## 3. Cách stack hiện thực hóa kiến trúc

### 3.1. Modular Monolith

Một backend codebase chứa các package bounded context: Source Governance, Evidence & Collection, Intelligence & Verification, Project, Event, Legal, Document Center, Identity & Access, User & Notification và Durable Execution. FastAPI chỉ gọi application service; worker cũng gọi cùng command/service contract, không gọi trực tiếp handler HTTP.

Boundary enforcement đề xuất:

- public port/command/query cho từng context;
- repository private trong context;
- cross-context integration bằng internal domain event/outbox hoặc query contract;
- import graph test trong CI;
- logical module không bị ép thành container riêng.

### 3.2. Durable Pipeline và Outbox

PostgreSQL chứa durable job state và outbox. Một transaction local ở stage collection/processing ghi:

1. domain metadata/Observation/normalized result phù hợp;
2. `AuditLog`;
3. `StageTransition` và `OutboxIntent` với stable logical execution/idempotency key;
4. checkpoint ledger/disposition, nhưng không đánh dấu success nếu item chưa có disposition hợp lệ.

Dispatcher đọc intent, giao at-least-once. Consumer ghi receipt theo key và kiểm tra fencing token/current owner trong cùng transaction với protected mutation. Retry cùng logical job giữ key; lần quan sát mới là Observation Identity khác. Reconciliation xử lý orphan raw blob, metadata không có blob, intent chưa dispatch và downstream stage bị thiếu.

### 3.3. Lease/fencing

Worker claim job bằng row lock/CAS và lease. Lease renewal dùng heartbeat; fencing token tăng đơn điệu theo protected scope và không reset khi tạo Execution mới. Mọi mutation protected (checkpoint, canonical state, stage result) phải kiểm tra owner/token/version trong cùng transaction. Worker cũ sau khi mất lease chỉ được ghi stale diagnostic/reconciliation, không được revive execution hay commit protected state.

`SELECT FOR UPDATE SKIP LOCKED` chỉ là cơ chế lấy ứng viên; không thay thế token, receipt hoặc optimistic concurrency.

### 3.4. Raw Evidence và provenance

`RawEvidenceStore` là port. v0.1 dùng local filesystem có namespace theo source/run/item/hash, metadata trong PostgreSQL, hash SHA-256, size/MIME/retention/access classification và backup ngoài host. Khi cần S3-compatible, chỉ thay adapter; domain vẫn thấy Raw Evidence reference.

Ba lớp identity không đổi vì parser/model:

- Source Item Identity: native ID hoặc locator policy ổn định.
- Content Version Identity: Source Item + content hash; A→B→A dùng lại version A.
- Observation Identity: từng lần fetch/ingest/attempt.

Parser, normalizer, AI model và policy tạo derived representation/version riêng, không thay Content Version Identity. EvidenceSpan phải liên kết tới đúng raw artifact/content version/page/offset; raw purge chỉ giữ provenance tối thiểu theo retention policy, không giả tạo bằng chứng mới.

### 3.5. AI policy gate

AI Provider adapter nhận input đã parse và provenance IDs; nội dung nguồn được đóng khung là dữ liệu, không phải instruction. Output phải có schema, provider/model/prompt version, token/latency/cost metadata, evidence span refs và validation result. Pipeline:

`AIOutput → schema validation → evidence/provenance validation → conflict/risk policy → auto command hoặc ReviewTask → canonical projection`.

AI không tạo Evidence, không tự đổi `official_verification_state`, không gọi tool theo chỉ dẫn trong source và không ghi trực tiếp canonical table.

### 3.6. Search

PostgreSQL giữ các search projection có version. FTS phục vụ text; `pg_trgm` phục vụ near-match tên/địa chỉ; accent-insensitive field phục vụ truy vấn không dấu. Search result luôn quay về Project/Source/Claim/Event với provenance. No vector database ở v0.1.

### 3.7. CI/CD và production

```mermaid
flowchart LR
    DEV[macOS ARM64 / Ubuntu x86-64] --> PR[Pull request]
    PR --> CI[GitHub Actions<br/>lint + type + test + security/license scan]
    CI --> IMG[Build immutable multi-arch image<br/>linux/amd64 + linux/arm64]
    IMG --> REG[Artifact registry<br/>provider chưa chốt]
    REG --> DEPLOY[Deploy exact digest<br/>không build trên host]
    DEPLOY --> CADDY[Caddy / TLS / inbound]
    CADDY --> API[API + Web artifact]
    DEPLOY --> WORKER[Worker + Scheduler]
    API --> PG[(PostgreSQL)]
    WORKER --> PG
    WORKER --> RAW[Raw filesystem volume]
    API --> OAI[OpenAI API<br/>outbound theo policy]
    WORKER --> EXT[Official sources / permitted adapters]
    PG --> BACKUP[Encrypted backup ngoài host]
    RAW --> BACKUP
```

Topology ban đầu là một host production riêng, nhưng PostgreSQL/raw/worker/API phải có resource limits, log rotation, disk budget, health check và backup ngoài host. Không mặc định Oracle Always Free, InstaBox hay `dochub-vps`; đó là lựa chọn hạ tầng cần phê duyệt sau benchmark.

## 4. Phân loại quyết định theo MVP

### 4.1. Required từ v0.1

- Python/FastAPI/OpenAPI, Pydantic, PostgreSQL, SQLAlchemy/psycopg, Alembic.
- `LogicalJob`/`Execution`/`Lease`/`StageTransition`/`OutboxIntent`/`CheckpointLedger`/DLQ với at-least-once, idempotency, fencing và reconciliation.
- HTTPX + Source Adapter contract; HTML/PDF path được phép; manual ingestion fallback.
- Raw Evidence abstraction, local storage candidate, hash/identity/provenance metadata, retention/access policy.
- Unicode normalization, raw/content/normalized hash và deterministic dedup.
- Source policy/permission gate, SSRF/DNS rebinding/redirect validation, egress, parser isolation, file/size/time limits, redaction và prompt-injection boundary.
- Audit atomic, authentication/authorization tối thiểu, source health, logs/metrics/health, backup/restore drill.
- Docker/CI artifact path, cross-platform smoke và no secrets/PII thật trong repository.
- Frontend chỉ ở mức cần cho vận hành/manual ingestion; React/Vite là đề xuất, có thể bắt đầu API/ops slice nếu project scope chưa cần public UI.

### 4.2. Required ở phiên bản sau

- v0.2: AIProvider/OpenAI adapter, Structured Outputs, evidence grounding, entity resolution, event/project projections, merge/unmerge và search UX mở rộng.
- v0.3: Source Discovery, change detector, Watchlist, Alert/Notification delivery.
- v0.4: Legal Intelligence, version/clause diff, impact và Document Requirement Reference.
- v0.5: Document Center, forms/instructions/checklist cá nhân; không lưu scan mặc định.
- v1.0: production hardening, accessibility, SLO/RTO/RPO theo phê duyệt, export/share policy.

### 4.3. Optional

- Playwright cho nguồn HTML động được phép.
- Tesseract OCR cho scan sau POC và khi nguồn thực sự cần.
- OpenAI Batch cho backfill không yêu cầu phản hồi tức thời.
- Caddy nếu topology one-host dùng reverse proxy; Nginx là alternative.
- OTel/Prometheus/Sentry hoặc backup tool như restic khi operational volume chứng minh cần.

### 4.4. Deferred

- `pgvector`/vector database, external search engine.
- Redis, Kafka, RabbitMQ, managed queue, Temporal hoặc durable execution engine riêng.
- Kubernetes, service mesh, microservices, multi-host HA.
- Local LLM/GPU.
- S3-compatible raw store/managed database nếu local store và backup chưa chứng minh không đủ.
- Next.js SSR nếu chưa có SEO/public rendering requirement.
- Provider-specific identity platform, backup provider và VPS provider.

### 4.5. Rejected ở thời điểm hiện tại

- Ghi canonical trực tiếp từ AI SDK.
- Dùng cron làm queue hoặc dùng observation timestamp làm idempotency key.
- Browser scraping để vượt access control, Facebook scraping không được phép hoặc thu thập dữ liệu ngoài capability.
- Lưu mọi domain data trong generic JSON/EAV.
- Build dependencies/source trực tiếp trên production host.
- Đưa secrets, credentials, dữ liệu cá nhân thật hoặc raw source nhạy cảm vào public repository.

## 5. Phương án thay thế cho quyết định rủi ro

| Quyết định | Primary | Alternative | Trigger chuyển hướng |
|---|---|---|---|
| Backend | Python/FastAPI | TypeScript/NestJS | Team/skill hoặc integration constraint chứng minh TypeScript giảm rủi ro hơn; benchmark worker/API đạt yêu cầu |
| Frontend | React/Vite | Next.js | SEO/SSR/public rendering là requirement được phê duyệt |
| Raw storage | Local filesystem | S3-compatible | Disk/backup/retention hoặc multi-host vượt target; có PoC quyền/cost/restore |
| Queue | PostgreSQL tables | Lightweight queue/external broker | DB claim contention, throughput hoặc operational recovery vượt ngưỡng được phê duyệt |
| OCR | Tesseract | OCR provider/engine khác | Accuracy/ARM64/resource không đạt trên Vietnamese fixture và có policy/chi phí phù hợp |
| AI | OpenAI adapter | Provider adapter khác/rule/manual | Privacy, quota, cost, availability hoặc quality không đạt; domain không đổi |
| Reverse proxy | Caddy | Nginx/managed TLS | Team ops hoặc hosting constraint chứng minh alternative an toàn/dễ bảo trì hơn |

## 6. Dependency cần thiết cho v0.1 (không phải lệnh cài đặt)

Danh sách dưới đây là nhóm dependency dự kiến để review, chưa phải lockfile:

1. Python runtime + FastAPI + Pydantic.
2. SQLAlchemy + psycopg + Alembic.
3. HTTPX.
4. HTML parser và pypdf cho fixture nguồn được phép.
5. Unicode/hash/standard library; OCR/Playwright chỉ bật theo capability.
6. pytest và công cụ lint/type/format được chốt tại scaffolding.
7. React/TypeScript/Vite và nhóm UI/form/query nếu v0.1 có Web Application vận hành.
8. Docker/Compose và GitHub Actions không phải runtime Python dependency nhưng là build/deploy prerequisite.

Không đưa OpenAI SDK, OCR engine, Playwright browser, MUI toàn bộ hoặc AI orchestration framework vào v0.1 chỉ vì chúng có trong target v1.0; chỉ thêm khi vertical slice v0.1 thật sự cần.

## 7. Quyết định chưa thể chốt và cần chủ dự án phê duyệt

- Backend/frontend primary stack sau POC-01/02/03/04/05 và khả năng một developer duy trì.
- PostgreSQL major/version, Python/Node version và exact dependency pins.
- Cơ chế queue/scheduler custom hay library; ngưỡng chuyển sang broker.
- Local raw filesystem hay S3-compatible trong production; retention, backup provider, encryption và ngân sách.
- OpenAI model/capability, data policy, quota, Batch use, token budget và chi phí chấp nhận.
- OCR engine/trained data và nguồn scan được phép.
- Authentication provider/protocol, public/private scope và secret management.
- VPS provider, Oracle Always Free eligibility, InstaBox staging feasibility, storage budget và RTO/RPO.
- Có đưa UI public vào v0.1 hay chỉ xây operator/API slice trước.

## 8. Tiêu chí để chốt proposal

Proposal chỉ chuyển thành Tech Stack Baseline khi:

1. POC bắt buộc trước scaffolding có artifact và kết luận rõ.
2. Không còn blocker về parser isolation/SSRF, raw/provenance, outbox/lease/checkpoint và backup/restore cho dữ liệu thật.
3. Primary stack build/test trên macOS ARM64, Linux x86-64 và image target Linux ARM64/x86-64.
4. Có quyết định owner, ngày hiệu lực, version policy, license inventory và rollback/alternative cho rủi ro chính.
5. Chủ dự án phê duyệt các lựa chọn có chi phí, provider, dữ liệu bên ngoài hoặc thay đổi vận hành đáng kể.

