# TECH STACK EVALUATION — NOXH Intelligence

**Phiên bản:** 0.1  
**Ngày đánh giá:** 2026-12-15  
**Trạng thái:** Đề xuất để review; chưa chốt công nghệ  
**Phạm vi:** Technology Evaluation trong giai đoạn Tech Stack Selection & PoC  
**Giấy phép repository:** MIT  

> Tài liệu này đánh giá lựa chọn công nghệ, không khởi tạo framework, không cài dependencies, không tạo source code, physical schema hay migration. Các phiên bản thư viện cụ thể chỉ được chốt sau PoC và sẽ được khóa trong CI khi bắt đầu Project Scaffolding.

## 1. Cơ sở và tiêu chí đánh giá

Đánh giá này kế thừa các ràng buộc đã có trong:

- [PRD Product Baseline](../product/PRD.md).
- [MVP roadmap](../product/MVP.md).
- [Research Baseline](../research/SOURCE_REGISTRY.md), [Facebook Feasibility](../research/FACEBOOK_FEASIBILITY.md) và [Collection Strategy](../research/COLLECTION_STRATEGY.md).
- [System Architecture](../architecture/SYSTEM_ARCHITECTURE.md), [Data Pipeline](../architecture/DATA_PIPELINE.md) và [Architecture Decisions](../architecture/ARCHITECTURE_DECISIONS.md).
- [Domain Model](../domain/DOMAIN_MODEL.md), [Database Design](../domain/DATABASE_DESIGN.md), [State Machines](../domain/STATE_MACHINES.md) và [Data Dictionary](../domain/DATA_DICTIONARY.md).

### 1.1. Các ràng buộc không được đổi bởi tài liệu này

1. Modular Monolith kết hợp Background Workers; logical module không tự động trở thành microservice.
2. Một developer xây dựng và vận hành; production chạy độc lập với máy cá nhân.
3. Development trên macOS ARM64 và Ubuntu Linux x86-64; production hỗ trợ Linux ARM64 và x86-64.
4. Production target ban đầu là một VPS riêng 2 vCPU, 4 GB RAM, 40–60 GB storage và phải benchmark trước khi cam kết.
5. Oracle Always Free là ứng viên; InstaBox chỉ là PoC/Staging tùy khả năng thực tế.
6. Facebook là nguồn P0 cho discovery nhưng không phải hard dependency; manual ingestion và adapter được cấp quyền phải dùng cùng domain model.
7. Raw Evidence, provenance, audit, idempotency, backup/restore và các security boundary liên quan là bắt buộc khi v0.1 dùng dữ liệu thật.
8. Nội dung từ website, Facebook, PDF và nguồn ngoài là untrusted data; không thực thi prompt hoặc chỉ dẫn nhúng trong nội dung nguồn.
9. Không mặc định dùng microservices, Kubernetes, Kafka, Redis, external broker, vector database riêng, GPU hoặc local LLM.
10. Giao diện, thông báo và tài liệu vận hành cho người dùng cuối sử dụng tiếng Việt.

### 1.2. Nhãn bằng chứng

| Nhãn | Ý nghĩa |
|---|---|
| **Đã kiểm chứng tài liệu** | Tính năng, giao diện hoặc hạn chế được mô tả trong tài liệu chính thức tại ngày kiểm tra. |
| **Đã kiểm chứng giấy phép** | Giấy phép được đọc từ repository/tài liệu chính thức; vẫn phải rà soát dependency transitive khi chốt lockfile. |
| **Suy luận kỹ thuật** | Đánh giá phù hợp với kiến trúc/domain của NOXH Intelligence, chưa phải benchmark thực tế của dự án. |
| **Chưa đo/PoC** | Resource, throughput, độ chính xác, độ ổn định, chi phí hoặc khả năng vận hành chưa được đo trong môi trường mục tiêu. |
| **Chưa chốt** | Không đưa thành dependency cam kết cho đến khi có kết quả PoC và phê duyệt. |

### 1.3. Rubric

Mỗi lựa chọn được xem xét theo: functional fit, tương thích Architecture/Domain Model, độ phức tạp phát triển, resource runtime, chi phí vận hành, ecosystem/maintenance, security, license, cross-platform, testability, khả năng thay thế, vendor lock-in và mức phù hợp với một developer. Chấm định tính **Cao / Trung bình / Thấp / Chưa đo**, không dùng điểm số giả tạo khi chưa có benchmark.

## 2. Kết luận nhanh

| Nhóm | Hướng ưu tiên để PoC | Vì sao | Trạng thái |
|---|---|---|---|
| Frontend | React + TypeScript + Vite | SPA project-centric, deploy static đơn giản, không cần SSR ở v0.1 | Đề xuất |
| Frontend data/forms | React Router, TanStack Query, React Hook Form, Zod, MUI | Tách server state, form validation và UI; hệ sinh thái phổ biến | Đề xuất, cần kiểm tra bundle/UX |
| Backend | Python + FastAPI + Pydantic | Phù hợp collection, PDF/OCR, AI SDK và OpenAPI; module boundary vẫn đặt ở code/domain | Đề xuất |
| Structured storage | PostgreSQL | Constraint, transaction, locking, FTS, `pg_trgm`, outbox và job state cùng một nơi | Đề xuất, cần PoC trên target |
| Persistence | SQLAlchemy 2 + psycopg 3 + Alembic | Có ORM/Core, transaction rõ, migration riêng, thay adapter được | Đề xuất |
| Dependency management | `uv` + `pyproject.toml` + lockfile | Reproducible, hỗ trợ macOS/Linux và lockfile đa nền tảng | Đề xuất, chưa cài |
| Raw storage | Local filesystem qua `RawEvidenceStore` abstraction ở v0.1 | Ít dịch vụ, phù hợp 40–60 GB nếu có budget/retention/backup | Đề xuất |
| Background execution | Job/outbox tables trong PostgreSQL, worker claim bằng lease | Không cần Redis/broker; khớp durable execution model | Đề xuất, rủi ro cần POC-04/05 |
| Collection | HTTPX, HTML parser, pypdf; Playwright và Tesseract là adapter có điều kiện | Static/PDF trước; browser/OCR chỉ bật khi fixture chứng minh cần | Đề xuất |
| AI | OpenAI API qua `AIProvider` abstraction, Structured Outputs; Batch cho backfill phù hợp | Đáp ứng extraction có schema nhưng không bypass policy gate | Ưu tiên khảo sát |
| Search | PostgreSQL FTS + `pg_trgm` + `unaccent`/search projection | Đủ cho Hà Nội và không thêm search service | Đề xuất, cần POC tiếng Việt |
| Runtime | Docker/Compose, CI build multi-arch, Caddy reverse proxy | Artifact reproducible, prod độc lập máy dev, topology một host | Đề xuất |

Đây là stack thử nghiệm nhất quán để làm PoC, không phải quyết định đã phê duyệt. Các rủi ro lớn nhất cần bằng chứng là parser isolation/SSRF, PostgreSQL-backed execution, OCR tiếng Việt, OpenAI grounding/cost, backup/restore và resource trên 2 vCPU/4 GB.

## 3. Frontend

### 3.1. React + TypeScript + Vite so với Next.js

| Phương án | Fit với MVP | Độ phức tạp/resource | Security/maintenance | Quyết định đánh giá |
|---|---|---|---|---|
| React + TypeScript + Vite | Cao cho Web Application nội bộ/project-centric; build SPA và phục vụ artifact tĩnh | Thấp–trung bình; không cần server-rendering process riêng | MIT cho React/Vite; ít runtime coupling với backend | **Ưu tiên** |
| Next.js | Có thể đáp ứng React UI, routing và SSR/Server Components | Cao hơn vì thêm framework full-stack, rendering/cache/runtime policy; SSR chưa phải nhu cầu v0.1 | Ecosystem mạnh nhưng tăng số boundary cần vận hành; cần đánh giá deploy artifact | **Phương án thay thế khi SEO/SSR đã được phê duyệt** |

Suy luận: các màn hình v0.1–v0.2 chủ yếu gọi Application API, cần tiếng Việt, provenance drill-down, bảng trạng thái, hàng đợi và form. Chưa có yêu cầu SEO, SSR hoặc public content indexing đủ mạnh để biện minh cho Next.js. Nếu sản phẩm xác định landing page public cần SEO, Next.js là một PoC riêng, không thay đổi domain model.

### 3.2. Routing, server state, form và UI

| Nhu cầu | Đề xuất | Phương án khác | Nhận xét |
|---|---|---|---|
| Routing | React Router | Router tích hợp của Next.js | Phù hợp SPA, route guard theo AuthZ; không để router chứa business policy |
| Server state/cache | TanStack Query | Tự viết fetch/cache hoặc Redux Toolkit Query | Query key phải phản ánh version/projection; mutation hiển thị trạng thái eventual consistency |
| Local UI state | React state/context trước; chưa thêm global store | Zustand/Redux | Không tạo store chung chỉ để bọc mọi dữ liệu; domain state nằm ở backend |
| Form | React Hook Form + Zod schema | Formik + Yup hoặc native form | Schema form phải tách validation nghiệp vụ phía backend; không tin client validation |
| Component/UI | MUI | Radix/shadcn, Tailwind, CSS Modules | MUI giảm công sức cho bảng, form, dialog và accessibility; cần kiểm tra bundle/UX tiếng Việt |
| Test component | Vitest + Testing Library | Jest | Vitest phù hợp toolchain Vite; test behavior, không khóa vào implementation |
| E2E | Playwright cho smoke/critical flow | Cypress | Chỉ bật khi có UI; không làm dependency collection ở v0.1 |

### 3.3. Đánh giá cross-platform và license

- React, Vite, React Router, TanStack Query, React Hook Form, Zod, MUI, Vitest và Testing Library là các lựa chọn mã nguồn mở phổ biến; license cụ thể của từng package và transitive dependency phải được xác nhận trong lockfile trước khi phát hành MIT.
- Vite documentation hiện yêu cầu Node.js phiên bản tương thích mới; bản Node cụ thể sẽ được chọn tại scaffolding, cùng matrix macOS ARM64/Linux x86-64.
- Không giả định Playwright browser binary có cùng footprint trên mọi kiến trúc. Playwright là dependency có điều kiện, cần fixture/CI test trên Linux ARM64 và x86-64 trước khi dùng trong collection.

## 4. Backend và API

### 4.1. Python + FastAPI so với TypeScript + NestJS

| Tiêu chí | Python + FastAPI | TypeScript + NestJS |
|---|---|---|
| Functional fit | Cao: collection, PDF/OCR, Unicode và OpenAI Python SDK cùng hệ sinh thái | Cao cho API; collection/AI vẫn cần kiểm chứng package và native tool |
| Domain compatibility | Cao nếu module package/import rules được kiểm soát; Pydantic phù hợp typed contract | Cao với DI/module decorator, nhưng dễ tạo framework coupling |
| Development một developer | Cao khi pipeline và API dùng cùng ngôn ngữ | Cao nếu ưu tiên TypeScript end-to-end; thấp hơn khi phải ghép Python worker |
| Runtime/resource | Chưa đo; có thể chạy đơn giản với một API/worker process | Chưa đo; Node runtime và worker model cần benchmark |
| Testability/OpenAPI | Cao; FastAPI sinh OpenAPI từ type/schema | Cao; NestJS hỗ trợ OpenAPI nhưng cần decorator/config |
| Migration/lock-in | Tách domain ports khỏi FastAPI; có thể thay web adapter | Tách domain ports khỏi NestJS; decorator/DI có thể lan vào code |
| License/cross-platform | FastAPI MIT; Python và package native cần matrix test | NestJS MIT; Node version và package native cần matrix test |

**Đề xuất:** Python + FastAPI là backend chính để PoC vì giảm số runtime cho collection/processing/AI. NestJS không bị loại khỏi mọi tương lai, nhưng không chọn làm primary khi chưa có lý do nghiệp vụ cần TypeScript backend.

### 4.2. Bộ backend đề xuất

- **API:** FastAPI, với OpenAPI là contract công khai của Application API.
- **Validation/config:** Pydantic v2 cho request/response/config; business invariants vẫn do domain policy kiểm tra, không coi schema validation là verification.
- **Persistence:** SQLAlchemy 2 Core/ORM với `psycopg` 3; module chỉ truy cập repository/port của boundary được phép.
- **Migration:** Alembic; migration phải versioned, reviewable và test trên PostgreSQL target. Chưa tạo migration ở bước này.
- **Dependency management:** `uv` và lockfile trong repo ở bước scaffolding; exact Python minor/version, package pins và native package policy chưa chốt.
- **Logging:** standard logging/structured JSON qua một adapter nội bộ; không đưa token, raw PII hoặc source content nhạy cảm vào log.
- **Testing:** pytest cho domain/application/integration; contract tests cho Source Adapter và AI Provider; test architecture để ngăn import vòng.

### 4.3. Module boundary enforcement

Framework không tự đảm bảo Modular Monolith. Khi triển khai, cần các nguyên tắc:

1. Mỗi bounded context có package/application service và public port rõ ràng.
2. Repository/mapper của context không được import trực tiếp bởi context khác.
3. Cross-context mutation đi qua command/contract; read projection có thể dùng query contract đã công bố.
4. Internal domain event/outbox không được biến thành external broker trước khi có nhu cầu.
5. Kiểm tra import graph ở CI; công cụ cụ thể (lint rule hoặc test architecture) chờ scaffolding.

## 5. Structured storage và raw storage

### 5.1. PostgreSQL so với phương án thay thế

| Phương án | Fit domain/durable pipeline | Điểm mạnh | Hạn chế/quyết định |
|---|---|---|---|
| PostgreSQL | **Cao** | FK/unique/check constraint, transaction, row lock, `SKIP LOCKED`, FTS, `pg_trgm`, `unaccent`, JSON có kiểm soát | Một instance là điểm lỗi tập trung; cần backup/restore và resource benchmark |
| SQLite | Thấp cho production | Rất đơn giản, tốt cho unit/fixture nhỏ | Không chọn làm production queue/concurrency; khác biệt locking/extension làm giảm độ tin cậy PoC |
| MySQL/MariaDB | Trung bình | Mature, phổ biến | Không có lý do đủ mạnh để bỏ PostgreSQL; FTS/Vietnamese/locking/extension cần thiết kế lại |
| Document database | Thấp | Linh hoạt với raw/AI output | Không phù hợp FK, link integrity, claims/conflicts, audit và transaction boundary |
| Managed/distributed PostgreSQL | Có thể | Backup/HA/scale có sẵn | Chi phí/vendor/network dependency; deferred cho đến khi một VPS không đủ |

**Đề xuất:** PostgreSQL là structured storage chính cho v0.1–v1.0 target. Exact major version phải là một bản PostgreSQL được hỗ trợ tại thời điểm scaffolding; tài liệu PostgreSQL hiện liệt kê nhiều major được hỗ trợ, do đó không ghi hard pin trong baseline này.

### 5.2. ORM, transaction và concurrency

- SQLAlchemy 2 cho Core/ORM, nhưng transaction boundary phải được biểu diễn ở application/domain service; không để lazy loading làm phát sinh side effect ngoài ý muốn.
- Alembic quản lý migration; không dùng ORM auto-create schema trong production.
- PostgreSQL `Read Committed` là ứng viên mặc định cho transaction ngắn; merge/unmerge, checkpoint và lease phải dùng version predicate/row lock/fencing phù hợp. Isolation cụ thể chưa được chốt trước POC-03/04/05.
- `SELECT ... FOR UPDATE SKIP LOCKED` là một primitive ứng viên cho job claim, không thay thế fencing token và ownership validation.
- Transactional Outbox nằm trong structured storage: domain mutation + audit + durable intent/stage transition ghi cùng local transaction. Dispatcher và consumer đều at-least-once/idempotent.
- Không giả định transaction xuyên raw filesystem/object storage, PostgreSQL, OpenAI API hoặc notification provider.

### 5.3. Raw Evidence Storage

| Lựa chọn | v0.1 | Đánh giá |
|---|---|---|
| Local filesystem qua abstraction | **Ưu tiên** | Ít thành phần, phù hợp một VPS; phải có path isolation, quota, hash, retention, backup ngoài máy chủ và không serve file trực tiếp |
| S3-compatible object storage | Adapter sau khi cần | Tách storage khỏi host và tiện scale; thêm credentials/network/cost/provider policy; cần PoC nếu chọn làm production |
| MinIO tự host | Không mặc định | Tạo thêm process/storage overhead trên VPS nhỏ; chỉ xem xét khi có use case S3 compatibility thực tế |

Raw immutable là bất biến ở mức logic, không phải lưu vĩnh viễn. Retention/purge/deletion/legal hold cần policy, audit, quyền và metadata provenance tối thiểu không làm lộ dữ liệu đã xóa.

## 6. Collection và processing

| Năng lực | Ứng viên chính | Đánh giá và giới hạn |
|---|---|---|
| HTTP | HTTPX | API sync/async và timeout rõ; mọi request vẫn phải qua URL/DNS/IP/redirect/egress policy nội bộ |
| HTML static | `lxml` hoặc parser HTML đã được kiểm tra | Parse DOM/text trong sandbox; không execute script; chọn package cuối sau fixture/licensing check |
| API adapter | HTTPX + Source Adapter contract | Không hard-code Facebook; adapter phải khai báo capability/quyền và trả về provenance cùng lỗi |
| HTML dynamic | Playwright adapter có điều kiện | Browser automation chỉ khi được phép và PoC chứng minh cần; giới hạn page/time/network/budget; không dùng để vượt access control |
| PDF text | pypdf trước | Lưu file gốc, page/offset; PDF có cấu trúc phức tạp có thể cần parser khác sau PoC |
| OCR tiếng Việt | Tesseract + Vietnamese trained data là ứng viên | Mã nguồn Apache-2.0 nhưng binary/trained data/native package cần kiểm tra; OCR là derived output, không phải văn bản gốc |
| Unicode | `unicodedata` + normalizer domain | Tách raw hash, content hash và normalized hash; không xóa dấu khỏi dữ liệu hiển thị |
| Hash | SHA-256/cryptographic hash trong standard library | Source Item Identity không phụ thuộc observation time; Content Version A→B→A tái sử dụng version A nhưng vẫn tạo Observation mới |
| File validation | MIME/header/magic bytes, extension policy, size/page/archive limits | Không tin `Content-Type` hoặc tên file; parser không đọc secrets/canonical DB |
| Parser isolation | Process/container sandbox với egress mặc định deny | Cơ chế cụ thể cần POC-02; isolation là requirement bắt buộc, không phải một package tùy chọn |

### 6.1. Security không được giao cho thư viện

Crawler/fetcher phải thực hiện DNS resolution và kiểm tra IP thực tế trước/sau redirect để chống DNS rebinding; chặn loopback, link-local, private, metadata và địa chỉ không được phép. Parser/Playwright/OCR có timeout, memory/disk/page/archive/decompression limit, crawl depth, rate limit, budget và network egress policy. Raw download có AuthZ/classification; HTML render phải escape/sanitize; log phải redact secrets/PII. Đây là policy và deployment control cần test, không phải khả năng mặc định của HTTP client.

## 7. Background execution

### 7.1. So sánh lựa chọn

| Lựa chọn | Ưu điểm | Nhược điểm | Đánh giá |
|---|---|---|---|
| PostgreSQL-backed job tables | Cùng transaction store, row lock, durable state, không thêm broker | Tự xây claim/lease/retry/metrics/reconciliation; cần POC | **Ưu tiên v0.1** |
| Cron/systemd timer | Có sẵn, dễ backup/wake worker | Không phải durable queue; khó retry/concurrency/checkpoint | Chỉ làm trigger/backup, không thay queue |
| APScheduler hoặc scheduler tương tự | Lịch cron/interval tiện | Scheduler state và job delivery vẫn cần durable DB; thêm dependency | Có thể dùng adapter sau POC, không là source of truth |
| Celery/RQ/Dramatiq/Huey | Có ecosystem queue | Thường kéo theo broker/backend hoặc topology thêm; có thể lệch durable model | Không mặc định; chỉ PoC nếu custom queue không đủ |
| Redis/external broker | Throughput/fan-out tốt | Thêm service, backup, security, cost và failure mode | **Deferred/rejected cho v0.1** |
| Durable execution engine managed/self-hosted | Workflow/retry mạnh | Vận hành và learning curve lớn; chưa cần cho vertical slice | Deferred, đánh giá lại khi workflow vượt khả năng DB queue |

### 7.2. Hướng xử lý đề xuất

Scheduler tạo `LogicalJob`/`OutboxIntent`; worker claim bằng lease, heartbeat và fencing token. `StageTransition` có logical idempotency key, `ConsumerReceipt` chống xử lý lặp, `CheckpointLedger` giữ item lỗi và gap unresolved. Retry cùng logical execution giữ stable key; observation mới là một identity khác. Timeout, cancellation và stale execution là trạng thái riêng. Dispatcher không được giả định exactly-once.

## 8. AI Intelligence Engine

### 8.1. OpenAI API

OpenAI API là provider ưu tiên khảo sát. Python SDK chính thức và tài liệu Structured Outputs cho thấy có thể ràng buộc output theo JSON Schema/Pydantic; tài liệu cũng nhấn mạnh ứng dụng vẫn phải xử lý refusal, incomplete response, API error và business validation. Batch API có cơ chế xử lý bất đồng bộ phù hợp với backfill nhưng window, quota và chi phí thực tế phải được kiểm tra tại thời điểm sử dụng.

Hướng thử nghiệm:

1. `AIProvider` port nhận capability, schema version, evidence IDs, policy/prompt version và budget context.
2. Provider adapter chỉ trả `AIOutput`; không ghi trực tiếp Claim/Project canonical.
3. Schema validation → evidence span validation → policy/risk gate → command domain; thiếu căn cứ thì review hoặc reject.
4. Model name, token budget, retry, rate limit, data retention và quota là cấu hình runtime/decision mở.
5. Backfill có thể dùng Batch nếu dữ liệu và policy cho phép; incremental/risk cao dùng synchronous path có timeout/uncertain delivery.

### 8.2. Phương án bị hoãn

- LangChain/LlamaIndex/AI orchestration framework: không cần cho v0.1; có thể che giấu retry/prompt/tool behavior và tăng dependency.
- Local LLM/GPU inference: không phù hợp resource target ban đầu; chỉ mở lại nếu provider policy/cost/latency chứng minh cần.
- Embedding/vector database: không cần cho Source Monitoring/Data Foundation; POC entity resolution trước bằng field/rule/`pg_trgm`, chỉ thử embedding khi có tập lỗi được đo.

## 9. Search và Entity Resolution

### 9.1. PostgreSQL search

**Đề xuất:** PostgreSQL Full-Text Search cho nội dung đã chuẩn hóa, `pg_trgm` cho tên/địa chỉ near-match và `unaccent` hoặc search projection cho accent-insensitive matching. Dữ liệu hiển thị vẫn giữ Unicode tiếng Việt gốc. Search projection phải có `source_version`/`projection_version` để reindex khi normalizer thay đổi.

Giới hạn cần PoC:

- FTS mặc định không phải Vietnamese semantic search hoàn chỉnh; cần fixture tên dự án, địa danh, viết tắt, dấu/không dấu và lỗi gõ.
- `pg_trgm` hỗ trợ similarity/index nhưng không tự quyết định hai dự án là một; Entity Resolution vẫn cần field, location, developer, temporal và evidence policy.
- `pgvector` chỉ cân nhắc sau khi đo recall của cách không embedding và có use case cụ thể; không đưa vào v0.1.

### 9.2. Search access pattern

- project-centric search ưu tiên `ProjectRecord`/alias/location projection;
- source drill-down lọc `SourceItem`/`ProjectSourceLink`/Observation và provenance;
- newsfeed dedup ở projection layer, không xóa Source Item hoặc update mới;
- legal/document search mở rộng ở v0.4/v0.5, không kéo module sớm vào v0.1.

## 10. Infrastructure và Developer Experience

| Hạng mục | Đề xuất | Alternative/ghi chú |
|---|---|---|
| Local/prod packaging | Docker image; Docker Compose cho local/PoC và one-host production nếu phù hợp | Native process chỉ dùng debugging; prod không build tại host |
| CI | GitHub Actions chạy lint/test/build và build multi-arch artifact | CI provider khác chưa cần; repository public nên kiểm soát secret/permissions |
| Multi-architecture | Build `linux/amd64` và `linux/arm64` từ CI, test smoke từng artifact | QEMU có thể chậm; dùng native runner nếu benchmark chứng minh cần |
| Reverse proxy/TLS | Caddy là ứng viên | Nginx là alternative; không để TLS/auth policy trong frontend |
| Authentication | OIDC/OAuth2-compatible integration hoặc cơ chế app-owned sau phê duyệt; AuthZ domain `User/Role/Permission` | Không chọn Keycloak mặc định vì resource/ops; provider cụ thể còn mở |
| Secrets | Runtime environment/secret file ngoài image; không commit `.env` thật | Secret manager managed/self-hosted chỉ khi threat model/budget yêu cầu |
| Observability | JSON logs, health/readiness, collection/job/source/cost metrics và audit trong app | OpenTelemetry/Prometheus/Sentry deferred cho đến khi có nhu cầu đo |
| Backup | PostgreSQL logical backup + raw/filesystem backup + encrypted off-host copy + restore drill | `restic`/object storage là candidates, provider chưa chốt |
| Quality gate | Ruff/format/type checking/pytest; frontend lint/type/Vitest; security/license scan khi scaffold | Exact tools/version chưa chốt |

Một host production tạo blast radius tập trung. Backup ngoài máy chủ, resource limit, log rotation, storage budget, cost monitoring và runbook là điều kiện bắt buộc; không dùng chung `dochub-vps` theo mặc định.

## 11. License, vendor lock-in và portability

- Mục tiêu là dependency permissive: MIT, BSD, Apache-2.0 hoặc PostgreSQL License sau khi kiểm tra toàn bộ license graph.
- `openai` Python SDK là Apache-2.0; việc sử dụng OpenAI API vẫn tạo vendor/data-policy/cost dependency, do đó mọi call đi qua `AIProvider` abstraction và có fixture provider giả lập cho test.
- Tesseract là Apache-2.0; trained data, Leptonica và system package phải kiểm tra riêng.
- PostgreSQL, React, Vite, FastAPI, SQLAlchemy, Playwright và các thư viện đề xuất cần lưu notice/license trong artifact theo chính sách public MIT.
- Không đưa provider-specific object vào domain: Source Adapter, RawEvidenceStore, AIProvider, Notification và Backup đều là port/adapter.
- Exact dependency list, version, lockfile và license report là deliverable của Project Scaffolding/PoC, không phải đầu ra của evaluation này.

## 12. Nguồn tham chiếu và ngày kiểm tra

Các URL dưới đây được kiểm tra ngày **2026-12-15**. “Đã kiểm chứng” ở đây chỉ áp dụng cho nội dung tài liệu/trang hoặc license được nêu; không phải kết quả PoC của NOXH Intelligence.

| Nhóm | Nguồn chính thức | Phiên bản/edition khảo sát | Nội dung dùng để đánh giá | Trạng thái |
|---|---|---|---|---|
| React | [React Learn](https://react.dev/learn) | Current documentation; package pin chưa chốt | Mô hình component/UI | Đã kiểm chứng tài liệu |
| Vite | [Vite Guide](https://vite.dev/guide/) | Current documentation; guide nêu Node.js 20.19+ hoặc 22.12+; package pin chưa chốt | Build/dev server và yêu cầu Node hiện hành | Đã kiểm chứng tài liệu; version exact chưa chốt |
| Next.js | [Next.js Docs](https://nextjs.org/docs) | Current documentation; package pin chưa chốt | Full-stack React, App/Pages Router | Đã kiểm chứng tài liệu |
| FastAPI | [FastAPI](https://fastapi.tiangolo.com/) và [license](https://github.com/fastapi/fastapi/blob/master/LICENSE) | Current main/docs; exact package pin chưa chốt | Typed API/OpenAPI, MIT | Đã kiểm chứng tài liệu/license |
| Pydantic | [Pydantic Docs](https://docs.pydantic.dev/latest/) | Latest docs; dòng v2 là target, exact minor chưa chốt | Validation/schema | Đã kiểm chứng tài liệu; exact version chưa chốt |
| SQLAlchemy | [SQLAlchemy 2.0](https://docs.sqlalchemy.org/en/20/) | Documentation series 2.0; exact minor chưa chốt | ORM/Core, transaction và dialect | Đã kiểm chứng tài liệu |
| PostgreSQL | [Full-Text Search](https://www.postgresql.org/docs/current/textsearch.html), [pg_trgm](https://www.postgresql.org/docs/current/pgtrgm.html), [transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html), [SELECT locking](https://www.postgresql.org/docs/current/sql-select.html) | Current documentation: PostgreSQL 19; supported-major selection chưa chốt | FTS, similarity, isolation, row locks | Đã kiểm chứng tài liệu; benchmark chưa đo |
| psycopg | [Psycopg 3 Docs](https://www.psycopg.org/psycopg3/docs/) | Documentation series 3; exact minor chưa chốt | PostgreSQL adapter, async/pool/static typing | Đã kiểm chứng tài liệu |
| uv | [uv projects/lock](https://docs.astral.sh/uv/concepts/projects/sync/) | Current documentation; CLI version chưa chốt | Lockfile và sync reproducible | Đã kiểm chứng tài liệu; chưa cài |
| Playwright | [Playwright Python](https://playwright.dev/python/docs/intro) | Current Python docs; browser/package pin chưa chốt | Browser automation, Linux/macOS, test isolation | Đã kiểm chứng tài liệu; production collection chưa PoC |
| OpenAI | [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs), [Batch API](https://developers.openai.com/api/docs/guides/batch), [Python SDK](https://github.com/openai/openai-python) | SDK release/docs current at check date; model và SDK pin chưa chốt | Schema output, batch, SDK và error/retry behavior | Đã kiểm chứng tài liệu; quyền/quota/chi phí của project chưa kiểm chứng |
| Docker | [Compose](https://docs.docker.com/compose/), [multi-platform builds](https://docs.docker.com/build/building/multi-platform/) | Current Docker docs; Engine/Compose pin chưa chốt | Local topology, build artifact multi-arch | Đã kiểm chứng tài liệu; build của project chưa PoC |
| Caddy | [Automatic HTTPS](https://caddyserver.com/docs/automatic-https), [reverse proxy](https://caddyserver.com/docs/quick-starts/reverse-proxy) | Current docs; binary pin chưa chốt | TLS/reverse proxy candidate | Đã kiểm chứng tài liệu; production config chưa chốt |
| OCR | [Tesseract repository/license](https://github.com/tesseract-ocr/tesseract) | Main repository/current docs; engine/trained-data pin chưa chốt | OCR engine và Apache-2.0 | Đã kiểm chứng repository/license; Vietnamese accuracy/ARM64 chưa đo |
| Test | [pytest](https://docs.pytest.org/en/stable/contents.html), [Vitest](https://vitest.dev/guide/), [Testing Library](https://testing-library.com/docs/) | Current docs; runner pins chưa chốt | Test runner và behavior testing | Đã kiểm chứng tài liệu |

## 13. Các điểm chưa thể kết luận ở bước evaluation

Chưa thể kết luận về throughput, RAM, disk growth, OCR accuracy, Vietnamese search recall, OpenAI cost/latency, Facebook coverage, multi-architecture browser support, restore time, RTO/RPO hoặc khả năng chạy production 24/7. Tất cả được chuyển sang [POC_PLAN.md](./POC_PLAN.md). Không được dùng các con số chưa đo làm cam kết sản phẩm.

