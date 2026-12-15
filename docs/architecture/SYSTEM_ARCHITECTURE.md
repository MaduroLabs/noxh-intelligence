# SYSTEM ARCHITECTURE — Kiến trúc hệ thống NOXH Intelligence

- Sản phẩm: NOXH Intelligence
- Căn cứ: PRD v0.2 Product Baseline, MVP v0.1, Research Baseline
- Trạng thái: Architecture Draft, chờ review
- Phạm vi địa lý đầu: Hà Nội, mở rộng toàn quốc
- Nguyên tắc triển khai: Modular Monolith + Background Workers
- Công nghệ/framework/database/AI provider: chưa chốt

## 1. Mục tiêu và phạm vi kiến trúc

Kiến trúc phải cho phép một developer xây dựng, vận hành và xử lý ngoại lệ với chi phí và độ phức tạp thấp, nhưng không khóa đường mở rộng toàn quốc. Thiết kế đích có đầy đủ module nghiệp vụ; từng phiên bản MVP chỉ bật các module cần thiết.

Các nguyên tắc bắt buộc:

1. Project là thực thể trung tâm; Source Item, Evidence và Event liên kết về Project.
2. Logical Module không mặc định là Microservice hoặc process riêng.
3. Tác vụ thu thập, OCR, AI, dedup và alert chạy nền; request người dùng không chờ công việc dài.
4. Facebook là P0 cho discovery nhưng không phải hard dependency của pipeline.
5. Raw Evidence bất biến tương đối; dữ liệu canonical chỉ được ghi qua validation, policy và provenance.
6. AI không được truy cập trực tiếp và ghi canonical data nếu thiếu validation, risk policy và audit.
7. Nội dung bên ngoài là untrusted data; không thực thi chỉ dẫn nhúng trong HTML, Facebook, PDF, ảnh hoặc video.
8. Mọi thao tác merge, unmerge, correction, verification và reprocessing phải audit được và không làm mất dữ liệu gốc.
9. Production độc lập với máy cá nhân; development hỗ trợ macOS ARM64 và Linux x86-64.
10. Không mặc định dùng Kubernetes, Kafka, microservices hoặc distributed infrastructure.
11. Durable stage transition/Transactional Outbox, at-least-once delivery, idempotent consumer và checkpoint ledger là bắt buộc trước khi advance collection checkpoint.
12. Lease phải có heartbeat, fencing/compare-and-set và stale execution protection; worker mất lease không được ghi checkpoint/canonical state.

## 2. Mô hình kiến trúc logic tổng thể

```mermaid
flowchart LR
    U[Người dùng / Developer / Reviewer] --> WEB[Web Application<br/>Tiếng Việt]
    WEB --> API[Application API]

    API --> AUTH[Authentication & Authorization]
    API --> PI[Project Intelligence]
    API --> EA[Event Aggregation]
    API --> LEGAL[Legal Intelligence]
    API --> DOC[Document Center]
    API --> ALERT[Monitoring & Notification]
    API --> ADMIN[Administration & Exception Review]

    subgraph MM[Modular Monolith - logical modules]
        SR[Source Registry]
        SM[Source Monitoring]
        SD[Source Discovery]
        CE[Collection Engine]
        SCH[Scheduler & Job Execution]
        RAW[Raw Evidence Storage Adapter]
        NORM[Normalization & Deduplication]
        AI[AI Intelligence Engine]
        VER[Verification & Conflict Resolution]
        PROV[Provenance / Processing Run]
    end

    API --> SR
    API --> ADMIN
    SR --> SM
    SR --> SD
    SM --> SCH
    SD --> SCH
    SCH --> CE
    CE --> RAW
    RAW --> NORM
    NORM --> AI
    AI --> VER
    VER --> PI
    VER --> EA
    VER --> LEGAL
    VER --> DOC
    PROV -.cross-cutting.-> CE
    PROV -.cross-cutting.-> AI
    PROV -.cross-cutting.-> VER
    PI --> EA
    PI --> LEGAL
    PI --> DOC
    PI --> ALERT
    EA --> ALERT
    LEGAL --> ALERT
    DOC --> ALERT
    ADMIN --> SR
    ADMIN --> VER

    SCH --> Q[(Task Queue / Durable Job State)]
    Q --> W[Background Worker Process]
    W --> CE
    W --> AI
    W --> VER

    CE --> EXT[Website / PDF / API / Facebook<br/>trong phạm vi được phép]
    SD --> SEARCH[Search Index / Link Discovery]
    SD --> EXT

    MM --> DATA[(Structured Storage)]
    RAW --> OBJ[(Raw Evidence / Object Storage)]
    MM --> OBS[Operational Logs / Metrics / Cost]
```

Sơ đồ trên mô tả boundary logic. Trong deployment tối giản, `MM`, `API`, `SCH` và `W` có thể chạy trong một hoặc vài process được kiểm soát; storage và queue là các dependency vận hành, không phải module nghiệp vụ.

## 3. Phân biệt logical module, process và deployment unit

### 3.1 Logical module

Logical module là boundary nghiệp vụ, sở hữu quy tắc và dữ liệu liên quan. Module giao tiếp qua command/query/interface nội bộ, không truy cập bảng hoặc storage của module khác một cách tùy tiện.

### 3.2 Process

Process là đơn vị chạy có thể restart/scale độc lập ở mức vận hành:

- API process: xử lý request ngắn, query và command được phép.
- Scheduler/worker process: tạo và thực thi background job.
- Parser/AI sandbox process: boundary bắt buộc khi xử lý file/nội dung không đáng tin cậy; cơ chế isolation cụ thể chờ Tech Stack Selection. AI provider call cũng phải qua egress/policy boundary.
- Web static process: có thể cùng API hoặc tách riêng tùy cách phục vụ giao diện.

Không module nào được tách process riêng chỉ vì tên module. Quyết định tách phải dựa trên lỗi cô lập, tài nguyên, bảo mật, cadence hoặc scale thực tế.

### 3.3 Deployment unit

Deployment unit là đơn vị được triển khai và phát hành cùng nhau. Đề xuất ban đầu:

| Deployment unit | Thành phần | Mục tiêu |
|---|---|---|
| Application | Application API + logical modules nghiệp vụ | API, UI backend và thao tác ngắn |
| Worker | Scheduler, Job Execution và worker handlers | Thu thập, parsing, AI, dedup, alert |
| Web | Web Application hoặc static asset serving | Giao diện tiếng Việt; có thể gộp với Application |
| Data services | Structured Storage, Raw Evidence Storage, durable queue | Lưu trữ và điều phối; không chốt sản phẩm cụ thể |
| Observability | Logs, metrics, traces/cost records | Giám sát, audit kỹ thuật và vận hành |

Ở môi trường nhỏ, Application và Worker có thể chạy cùng host nhưng phải có lifecycle, health check và resource budget riêng. Production không chạy nhờ terminal hoặc máy cá nhân của developer.

## 4. Boundary và trách nhiệm của các module

| Module | Sở hữu/trách nhiệm | Interface chính | Không được làm |
|---|---|---|---|
| Source Registry | Source, owner, URL/entry point, source policy, quyền, ưu tiên thu thập, độ tin cậy, cadence, trạng thái kích hoạt | Register source, qualify source, activate/pause source, source policy query | Không tự fetch nội dung; không tự nâng trust chỉ vì source public |
| Source Monitoring | Lịch giám sát các source đã biết, checkpoint, last success/failure, change detection input | Schedule monitoring, create collection job, update source health | Không tự kích hoạt candidate source hoặc kết luận xóa khi chỉ fetch lỗi |
| Source Discovery | Phát hiện source/project/owner/Fanpage/website mới từ link/index/manual/AI | Create candidate source, discovery evidence, qualification request | Không biến indexed snippet thành Evidence chính thức; không activate source không qua policy |
| Collection Engine | Source adapter, fetch, access check, budget, rate limit, raw response | Probe access, backfill, incremental, manual ingest | Không ghi canonical Project/Claim trực tiếp; không bypass cơ chế nguồn |
| Scheduler & Job Execution | Tạo job, lease, retry/backoff, priority, checkpoint, DLQ, pause/resume | Submit job, claim job, retry, resume, cancel | Không chứa logic nghiệp vụ riêng của từng source |
| Raw Evidence Storage | Raw response/file/snapshot, hash, metadata, retention marker | Put immutable evidence, get evidence, version lookup | Không chuẩn hóa đè raw; không cho AI chỉnh sửa raw |
| Normalization & Deduplication | Unicode, dates, URL canonicalization, normalized fields, Source Item dedup | Normalize item, derive identities, detect duplicate candidates | Không hợp nhất Project/Event hoặc xóa dữ liệu gốc |
| AI Intelligence Engine | Classification, extraction, resolution suggestion, event suggestion, evidence matching, legal analysis, Vietnamese summary | AI run, structured output, prompt/policy guard, model/provider abstraction | Không ghi canonical trực tiếp, không tạo Evidence, không thực thi source instruction |
| Project Intelligence | Candidate Project, Canonical Project, entity resolution, project identity, status tracks | Create/update candidate, resolve, link Source Item, merge/unmerge | Không tự tuyên bố official nếu Verification chưa cho phép |
| Event Aggregation | Event identity, grouping, event version, source membership, undo | Suggest/group/merge/unmerge Event | Không làm mất Source Item hoặc che cập nhật mới |
| Verification & Conflict Resolution | Claim/Fact, Evidence support/conflict, risk policy, review decision, verification state | Validate AI output, accept/reject/escalate, resolve conflict | Không auto-overwrite competing claims; không dùng confidence tùy tiện |
| Legal Intelligence | Legal Document/Version/Clause, effective state, diff, impact links, v0.4 Document Requirement Reference | Ingest legal version, compare, impact analysis, publish versioned requirement reference | Không đưa ra tư vấn pháp lý ràng buộc hoặc thay văn bản gốc; không gọi ngược Document Center |
| Document Center | Foundation documents, project/round requirements, forms, instructions, personal checklist; v0.5 consumer của Requirement Reference | Materialize requirement set, form/instruction version và checklist notes | Không trộn checklist cá nhân với hồ sơ nộp chính thức; không lưu scan mặc định MVP |
| Monitoring & Notification | Source/job/system metrics, change signal, alert rule, delivery history | Create/dedup/send/pause notification | Không tự phát hành claim mới chỉ vì alert |
| Authentication & Authorization | Identity, role, permission, data scope, secret boundary | Authenticate, authorize command/query, audit actor | Không lưu token nguồn trong raw hoặc log công khai |
| Application API | Stable application interface, validation, pagination, DTO/view model | REST/HTTP or equivalent logical contract, command/query | Không chứa scraper/parser trực tiếp hoặc bypass domain policy |
| Web Application | Project-centric UI, newsfeed, search, review/admin views | API client, localized presentation | Không gọi external source trực tiếp từ browser để bypass backend policy |
| Administration & Exception Review | Source activation, review queue, merge/unmerge, correction, run inspection | Review task, decision, audit, reprocess | Không xóa Evidence/Raw để dọn hàng đợi |

## 5. Dependency rules

### 5.1 Code/module dependency diagram

Sơ đồ này chỉ thể hiện dependency một chiều giữa logical module/port; nó không mô tả thứ tự record chạy trong pipeline và không phải deployment topology. Các mũi tên không được hiểu là module gọi trực tiếp implementation của nhau.

```mermaid
flowchart TB
    WEB[Web Application] --> API[Application API]
    API --> AUTH[Authentication & Authorization]
    API --> DOM[Domain Modules]

    DOM --> SR[Source Registry]
    DOM --> PI[Project Intelligence]
    DOM --> EVT[Event Aggregation]
    DOM --> VER[Verification & Conflict Resolution]
    DOM --> LEG[Legal Intelligence]
    DOM --> DOC[Document Center]
    DOM --> MON[Monitoring & Notification]

    SR --> SM[Source Monitoring]
    SR --> SD[Source Discovery]
    SM --> JOB[Scheduler & Job Execution]
    SD --> JOB
    JOB --> COL[Collection Engine]
    COL --> RAW[Raw Evidence Storage]
    RAW --> NOR[Normalization & Deduplication]
    NOR --> AI[AI Intelligence Engine]
    AI --> VER
    VER --> PI
    VER --> EVT
    VER --> LEG
    VER --> DOC
    JOB --> MON
    PI --> MON
    EVT --> MON
    LEG --> MON
    DOC --> MON
    ALL[All write paths] --> PROV[Provenance / Processing Run / Audit]
    PROV --> STORE[(Structured + Raw Storage)]
```

### 5.2 Runtime orchestration diagram

Đây là luồng điều phối runtime, tách khỏi code dependency. Scheduler/Worker có thể enqueue stage tiếp theo qua durable intent; nó không tạo dependency ngược từ Collection về Project Intelligence.

```mermaid
flowchart LR
    REG[Source Registry policy] --> SCH[Scheduler]
    SCH --> JOB[Durable Job / Outbox Intent]
    JOB --> W[Worker + Lease/Fencing]
    W --> COL[Collection Adapter]
    COL --> RAW[Raw + Observation commit]
    RAW --> STAGE[Stage Transition / Checkpoint Ledger]
    STAGE --> PARSE[Parse/Normalize/Dedup]
    STAGE -->|independent downstream intent| AI[AI/Domain stages]
    PARSE --> AI
    AI --> REVIEW[Validation / Review / Canonical command]
    REVIEW --> PROJ[Project/Event/Legal/Document projections]
    PROJ --> OUT[Alert / Search / Newsfeed]
    STAGE --> RECON[Reconciliation / Retry / DLQ]
```

### 5.3 Dependency constraints

- UI chỉ gọi Application API; UI không gọi source hoặc AI provider trực tiếp.
- Collection Engine chỉ tạo Raw Evidence, Source Item và Processing Run; canonical writes đi qua domain command và Verification policy.
- AI Intelligence Engine chỉ trả structured suggestion/output có provenance; Project/Event/Legal/Document module quyết định có chấp nhận hay không.
- Project Intelligence không gọi trực tiếp Facebook/website; mọi source input đi qua Collection/Raw/Normalization.
- Event Aggregation không sở hữu Source Item; chỉ sở hữu group/version/link của Event.
- Legal Intelligence không thay đổi Document Center nếu chưa qua impact policy hoặc review cần thiết; ở v0.4 chỉ xuất `Document Requirement Reference`/`LegalImpact` contract versioned.
- Document Center v0.5 consume Requirement Reference, không phải dependency ngược bắt buộc của Legal Intelligence.
- Monitoring/Notification nhận domain change signal; không đọc raw source để tự suy luận.
- Module chỉ truy cập storage abstraction/interface của module khác; không truy cập storage implementation xuyên boundary.

## 6. Interface và contract logic

### 6.1 Source Adapter Interface

Mỗi adapter phải hỗ trợ tối thiểu các capability sau, capability nào không hỗ trợ phải trả trạng thái rõ:

| Operation | Mục đích | Kết quả bắt buộc |
|---|---|---|
| `probe_access` | Kiểm tra URL/token/permission/terms precondition | access state, limitations, next check, evidence |
| `discover` | Tìm detail/attachment/child source từ seed/listing | candidate links, pagination, budget usage |
| `backfill` | Lấy lịch sử trong scope giới hạn | items, cursor/checkpoint, coverage, failures |
| `incremental` | Lấy item mới/thay đổi từ checkpoint | items, cursor, change hints, no-data state |
| `fetch_item` | Lấy lại một item để reprocess/correction | raw evidence hoặc unavailable state |
| `manual_ingest` | Nhận URL/file/text được cung cấp hợp lệ | manual provenance, source item candidate |
| `classify_failure` | Phân loại lỗi fetch/access/parse/delete | typed failure; không suy đoán xóa |

### 6.2 Domain command và event

Command có side effect phải đi qua Application API hoặc Worker handler, validation, authorization, risk policy và audit. Domain event nội bộ nên có schema version, aggregate ID, source Processing Run và provenance pointer.

Đề xuất các signal logic:

- `SourceQualified`, `SourcePaused`, `SourceAccessChanged`;
- `CollectionRunStarted`, `RawEvidenceStored`, `SourceItemObserved`, `SourceItemChanged`;
- `CandidateProjectCreated`, `ProjectResolutionSuggested`, `ProjectVerified`;
- `ClaimCreated`, `ClaimConflictDetected`, `ReviewRequested`, `ReviewDecided`;
- `EventSuggested`, `EventMerged`, `EventUnmerged`;
- `LegalVersionDetected`, `LegalImpactDetected`;
- `AlertCreated`, `AlertDeduplicated`, `NotificationSent`.

Signal là thông báo nghiệp vụ, không phải cam kết dùng external event broker.

### 6.3 Durable stage transition contract

Mọi handler chuyển stage phải có contract tương đương sau:

| Trường | Yêu cầu |
|---|---|
| `logical_job_id` | Ổn định cho cùng yêu cầu nghiệp vụ; retry không đổi |
| `execution_key` | Deterministic theo job, stage, Source Item/Content Version và policy |
| `source_item_identity` / `content_version_identity` | Phân biệt item logic và phiên bản nội dung |
| `observation_id` | Chỉ đổi khi có lần quan sát/collection mới, không đổi vì retry |
| `stage_transition_id` | Định danh transition; consumer phải upsert/idempotent |
| `outbox_intent_id` | Định danh durable event/job intent; delivery at-least-once |
| `expected_version` | CAS/optimistic version cho aggregate hoặc checkpoint |
| `fencing_token` | Ngăn stale worker ghi state sau khi mất lease |
| `provenance_pointer` | Processing Run và Evidence/Raw reference |

Mutation nghiệp vụ, audit và Outbox Intent phải commit atomic trong Structured Storage transaction khi cùng boundary. Dispatcher/consumer có thể giao lại; duplicate delivery không được tạo duplicate canonical state.

## 7. Deployment topology đề xuất

```mermaid
flowchart TB
    USER[User / Reviewer] -->|HTTPS inbound| EDGE[HTTPS / Reverse Proxy / Access Boundary]

    subgraph PROD[Production environment độc lập - một host ban đầu]
        WEB[Web Application]
        APP[Application API<br/>Modular Monolith]
        WORKER[Background Worker<br/>Scheduler + Job Execution]
        SANDBOX[Mandatory Parser/OCR isolation<br/>egress và quyền tối thiểu]
        QUEUE[(Durable Job State / Outbox)]
        STRUCT[(Structured Storage)]
        RAW[(Raw Evidence/Object Storage)]
        SECRET[Runtime Secrets / Configuration]
        OBS[Logs / Metrics / Audit / Cost]

        EDGE --> WEB
        EDGE --> APP
        APP --> STRUCT
        APP --> RAW
        APP --> SECRET
        WORKER --> QUEUE
        WORKER --> STRUCT
        WORKER --> RAW
        WORKER --> SECRET
        WORKER --> SANDBOX
        WORKER --> OBS
        APP --> OBS
    end

    WORKER -->|HTTPS outbound, allowlist/rate/budget| EXT[External sources<br/>Website / API / PDF / Facebook]
    WORKER -->|HTTPS outbound, approved endpoint| AIAPI[External AI API<br/>OpenAI API ưu tiên khảo sát]
    RAW -->|encrypted/controlled outbound| BACKUP[External backup target]
    STRUCT -->|encrypted/controlled outbound| BACKUP
    DEV[Developer workstation<br/>macOS ARM64 / Ubuntu Linux x86-64] -.source/config.-> CI[CI build and artifact registry]
    CI -.immutable image/artifact.-> PROD
```

Định hướng deployment/resource hiện tại là preference, chưa chốt nhà cung cấp hay tech stack:

- Development hỗ trợ macOS ARM64 và Ubuntu Linux x86-64; production hỗ trợ Linux ARM64 và x86-64.
- InstaBox chỉ là môi trường PoC/Staging tùy khả năng thực tế, không phải cam kết production 24/7.
- Oracle Always Free là ứng viên production nếu được cấp đủ tài nguyên và đáp ứng backup, network, storage, security và availability; chưa được coi là quyết định nhà cung cấp.
- VPS riêng 2 vCPU, 4 GB RAM, 40–60 GB storage là resource target ban đầu để benchmark. Không sử dụng chung `dochub-vps` theo mặc định.
- Container-based deployment được ưu tiên; CI build artifact/image và production deploy artifact đã build, không build phụ thuộc máy cá nhân trên host production.
- OpenAI API là provider ưu tiên khảo sát qua AI Provider Abstraction; không yêu cầu GPU hoặc local LLM inference trên VPS.
- Một host production ban đầu có thể chạy API, Worker/Scheduler và storage dependency theo process/resource limit riêng. Không mặc định cần Redis, external message broker, vector database riêng hoặc managed service riêng.
- Backup phải ở ngoài máy chủ; có resource limit, storage budget, log rotation, retention/deletion audit và cost monitoring.
- Inbound user traffic chỉ đi qua access boundary. Collection và AI là outbound traffic từ Worker qua egress policy; backup là outbound flow riêng. Production không chạy nhờ terminal hoặc máy cá nhân của developer.

### 7.1 Security boundary bắt buộc

- Crawler/fetcher kiểm tra DNS resolution và IP thực tế của socket trước kết nối và sau redirect/reconnect; chặn private, link-local, loopback và metadata endpoint để chống SSRF/DNS rebinding.
- Network egress của crawler, parser/OCR và AI adapter mặc định deny; chỉ mở host/scheme/port/endpoint cần thiết theo Source/Provider Policy.
- Parser isolation là bắt buộc với HTML/PDF/ảnh/video/file không tin cậy. Parser không được đọc secrets, credential, canonical database hoặc filesystem/network không nằm trong capability; cơ chế container/sandbox/VM cụ thể chờ Tech Stack Selection.
- Raw Evidence và attachment phải qua AuthN/AuthZ, classification và audit. Download dùng access ngắn hạn hoặc cơ chế tương đương; không expose raw storage credential.
- Raw immutable là bất biến nội dung đã ghi, không phải lưu vĩnh viễn. Retention class, deletion/purge, legal hold và hạn chế truy cập phải có policy, audit và không được phá provenance tối thiểu.
- Source content là data plane; không được thực thi prompt/instruction nhúng trong HTML, Facebook, PDF, ảnh hoặc kết quả OCR.

## 8. Sequence diagrams cho luồng nghiệp vụ chính

### 8.1 Incremental collection

```mermaid
sequenceDiagram
    participant S as Scheduler
    participant J as Job Executor
    participant R as Source Registry
    participant A as Source Adapter
    participant C as Collection Engine
    participant RAW as Raw Evidence
    participant D as Durable State<br/>Outbox + Ledger
    participant PARSE as Parser/OCR
    participant N as Normalization/Dedup
    participant AI as AI Engine
    participant V as Verification Policy
    participant P as Project/Event Domain

    S->>R: Read active source + schedule/checkpoint
    S->>J: Enqueue incremental job
    J->>R: Lock/read source policy and budget
    J->>D: Claim job lease + fencing token
    J->>A: probe_access / incremental(checkpoint)
    A->>C: Fetch within rate/depth/size/timeout policy
    C->>RAW: Store raw bytes + raw hash
    C->>D: Atomic metadata + Observation + Source Item ref
    C->>D: Stage intent + item failure/retry ledger + collection checkpoint
    D-->>C: Commit acknowledged
    C-->>J: items + cursor + typed failures
    J->>S: Emit collection health; checkpoint does not wait for AI
    par Downstream delivery is independent and at-least-once
        J->>D: Dispatch next-stage intent
        D->>PARSE: Claim with lease/fencing
        PARSE->>N: Parse representation then normalize fields
        N-->>D: normalized hash + dedup candidate
        D->>AI: Claim AI stage
        AI-->>V: Structured suggestions + evidence spans + Processing Run
        V->>V: Validate policy/risk/provenance
        alt Approved automatic rule
            V->>P: Apply domain command + audit + outbox atomically
        else Exception or conflict
            V->>D: Create review intent; keep unverified
        end
    end
```

### 8.2 Candidate Project thành Canonical Project

```mermaid
sequenceDiagram
    participant AI as AI Intelligence Engine
    participant PI as Project Intelligence
    participant V as Verification
    participant R as Review Queue
    participant L as Historical Linker
    participant E as Event/Legal/Document
    participant A as Audit/Provenance

    AI->>PI: Candidate signals + Source Item/Evidence
    PI->>PI: Compare name/address/owner/code/time aliases
    PI-->>V: Resolution proposal + competing matches
    V->>V: Apply approved risk rule
    alt Sufficient approved rule
        V->>PI: Create/upgrade Canonical Project
        PI->>L: Relink historical Source Items, Claims, Events
        L->>E: Recalculate links/timeline/impact references
        L->>A: Record linkage run and before/after
    else Uncertain/high risk
        V->>R: Create manual review task
        R-->>V: Accept/reject/correct with reason
    end
```

### 8.3 Event aggregation

```mermaid
sequenceDiagram
    participant I as Source Item
    participant AI as AI Engine
    participant E as Event Aggregation
    participant V as Verification
    participant P as Project Intelligence
    participant N as Newsfeed

    I->>AI: New/changed Source Item + Evidence
    AI->>E: Event features: project, topic, occurrence time, claims
    E->>P: Resolve project candidate/canonical
    E->>E: Find event candidates and detect same/new/conflict
    E->>V: Proposed group/version + evidence
    alt Rule approved
        V->>E: Create/update Event membership
        E->>N: Emit one display update + source list
    else Uncertain
        V->>E: Keep separate/proposed group
        E->>N: Display with unverified/needs review label
    end
```

## 9. Failure scenarios và recovery strategy

| Failure scenario | Expected state | Recovery |
|---|---|---|
| Source timeout/DNS/5xx | `fetch_error`; run incomplete, source not falsely successful | Retry with bounded backoff; preserve checkpoint before/after; DLQ after policy; alert if threshold exceeded |
| 401/403/token expired | `permission_lost` or `access_limited` | Pause source; redact token from logs; request re-authorization; resume from last safe checkpoint |
| Redirect to untrusted/private host | `security_blocked` | Do not follow; record sanitized reason; review source policy; no bypass |
| HTML/PDF structure changed | `changed_structure` | Store raw; stop canonical extraction; parser review/PoC; replay from raw after fix |
| Oversized/malicious file | `security_blocked` or `parse_failed` | Reject/quarantine in sandbox; preserve metadata only; no execution; alert if repeated |
| AI provider unavailable | `ai_deferred` | Keep Source Item/Raw; retry or route to manual/alternate approved provider; no canonical write |
| AI output invalid schema/provenance | `validation_failed` | Reject output; store run diagnostics; reprocess after rule/model fix |
| Worker crash giữa raw commit, outbox và checkpoint | execution mất lease; stage intent/checkpoint có thể ở trạng thái pending | Metadata, item ledger, outbox intent và checkpoint commit cùng transaction; dispatcher/reconciliation giao lại at-least-once; không bỏ item thất bại |
| Worker A hết lease nhưng vẫn chạy; Worker B claim job | A trở thành `stale_execution` | Fencing token/CAS từ chối heartbeat, checkpoint và canonical write muộn của A; B chạy với token mới; reconciliation xử lý raw side effect chưa rõ |
| Merge/unmerge fails halfway | Merge Operation `partial`/`needs_review`, không restore snapshot phá hủy | Link-level operation log, per-link cursor, resumable relink, idempotent retry và projection rebuild |
| Storage unavailable | run blocked, no success marker | Retry với backoff; chỉ advance checkpoint sau raw/metadata/outbox durable; reconciliation blob/metadata |
| Queue outage | scheduled job remains pending | Scheduler records durable intent; resume after queue health; do not create parallel duplicate jobs |
| Notification outage | alert created, delivery pending/failed | Keep alert and delivery history; retry independently; collection continues |
| Facebook unavailable | Facebook source degraded | Isolate adapter/queue; official sources continue; expose coverage limitation, not “no update” |

## 10. Mapping kiến trúc với FR/NFR và MVP

### 10.1 Mapping từng FR

Bảng dưới đây đối chiếu từng FR với đúng phiên bản mục tiêu trong `MVP.md`, đồng thời chỉ ra boundary kiến trúc chịu trách nhiệm. Không gộp mã để tránh bỏ sót sai lệch phiên bản.

| FR | MVP.md | Boundary kiến trúc và realization |
|---|---|---|
| FR-001 | v0.2 | Project Intelligence + API/Web: Project canonical là aggregate trung tâm |
| FR-002 | v0.2 | Project Intelligence: identity, alias, code, địa bàn |
| FR-003 | v0.2 | Candidate Project + provenance trước official confirmation |
| FR-004 | v0.2 | Verification state tách khỏi canonical identity |
| FR-005 | v0.1 | Source Adapter/Manual Ingestion theo quyền Facebook; không hard dependency |
| FR-006 | v0.1 | Source Registry + adapters cho nguồn được phép |
| FR-007 | v0.1 | Source Registry metadata/access/collection method |
| FR-008 | v0.1 | Source priority và reliability độc lập trong Registry |
| FR-009 | v0.2 | Durable job/review queue, risk policy và Administration |
| FR-010 | v0.2 | Entity Resolution candidate/duplicate suggestion |
| FR-011 | v0.2 | Merge command, auth, audit và link operation |
| FR-012 | v0.2 | Raw/provenance/link history bảo toàn dữ liệu và alias |
| FR-013 | v0.2 | Resumable unmerge, link-level operation và projection rebuild |
| FR-014 | v0.2 | Claim/Evidence/Conflict model |
| FR-015 | v0.1 → v0.2 | Raw Evidence/provenance ở v0.1; Evidence span dùng ở v0.2 |
| FR-016 | v0.1 → v0.2 | Exact/near dedup ở nền; display dedup theo Project/Event |
| FR-017 | v0.2 | Event Aggregation gắn Project |
| FR-018 | v0.2 | Event grouping nhiều Source Item |
| FR-019 | v0.2 | Event source membership/drill-down |
| FR-020 | v0.2 | Event unmerge không xóa source, rebuild projection |
| FR-021 | v0.2 | Project construction status aggregate độc lập |
| FR-022 | v0.2 | Project legal status và history |
| FR-023 | v0.2 | Application Round status độc lập |
| FR-024 | v0.2 | Status history + Evidence/provenance |
| FR-025 | v0.4 | Legal Document/Version/effective state |
| FR-026 | v0.2 → v0.4 | Source/extraction/summary layers; Legal full model ở v0.4 |
| FR-027 | v0.4 | Legal links tới Project/Claim/Event/Requirement Reference |
| FR-028 | v0.5 | Document Center requirements theo round |
| FR-029 | v0.5 | Form/version/instruction và provenance |
| FR-030 | v0.5 | Private personal checklist |
| FR-031 | v0.5 | Checklist boundary, không scan mặc định |
| FR-032 | v0.3 | Follow/watch rules |
| FR-033 | v0.3 | Change detector + alert |
| FR-034 | v0.3 | Alert dedup key/projection |
| FR-035 | v0.3 | Notification preference/policy |
| FR-036 | v0.3 | Delivery history và failure state |
| FR-037 | v0.1 → v0.2 | Provenance/Raw drill-down ở nền và theo Project |
| FR-038 | v0.2 | Conflict preserved/displayed, không last-write-wins |
| FR-039 | v0.2 | Review queue, decision và temporary conclusion |
| FR-040 | v0.1 | Audit atomic với mutation/outbox cho dữ liệu thật |
| FR-041 | v0.2 | Project-centric search/query |
| FR-042 | v0.2 | Newsfeed display dedup nhưng giữ update mới |
| FR-043 | v0.2 | Source membership và evidence drill-down |
| FR-044 | v0.1 → v1.0 | AuthZ tối thiểu v0.1, hardening v1.0 |
| FR-045 | v0.1 | Access state, edit/delete distinction, Source Health |
| FR-046 | v1.0 | Export/share qua policy, deferred/conditional |
| FR-047 | v0.1 | Web/API/UI localization tiếng Việt |
| FR-048 | v0.1 | Hà Nội config/partition, mở rộng không đổi domain core |
| FR-049 | v0.2 | AI classification/extraction/identity/event |
| FR-050 | v0.2 | Evidence matching + conflict detection |
| FR-051 | v0.4 | Legal change/impact analysis |
| FR-052 | v0.2 | Vietnamese summary có source/evidence |
| FR-053 | v0.2 | AI policy gate, không tạo evidence/sự thật/chính thức |
| FR-054 | v0.1 | Source Monitoring scheduler/checkpoint |
| FR-055 | v0.3 | Source Discovery activation sau qualification |
| FR-056 | v0.1 → v0.3 | Qualification/access policy v0.1, discovery activation v0.3 |
| FR-057 | v0.2 | Risk-based automation/review policy |
| FR-058 | v0.2 | Approved rules, không confidence threshold tùy tiện |
| FR-059 | v0.4 | Version/clause diff + Requirement Reference |
| FR-060 | v0.4 → v0.5 | Legal impact alert v0.4; Document Center display v0.5 |
| FR-061 | v0.5 | Document Center độc lập |
| FR-062 | v0.5 | Checklist status/notes, không scan mặc định |
| FR-063 | v0.1 | Scheduler, outbox, retry/backoff/idempotency |
| FR-064 | v0.1 | Source health, last success, change/access state, pause |
| FR-065 | v0.1 | Observability lỗi/queue/cost từ đầu |
| FR-066 | v0.1 → v0.2 | Processing Run collection ở v0.1, AI/resolution ở v0.2 |

### 10.2 Mapping từng NFR

| NFR | MVP.md | Boundary/kiểm soát kiến trúc |
|---|---|---|
| NFR-001 | v0.1 → v1.0 | Web/API/UI localization tiếng Việt |
| NFR-002 | v0.1 | Container/artifact production độc lập máy cá nhân |
| NFR-003 | v0.1 → v1.0 | Cross-platform contract/test cho macOS ARM64, Linux ARM64/x86-64 |
| NFR-004 | v0.1 | Source/địa bàn partition và domain model mở rộng |
| NFR-005 | v0.1 | Audit atomic với domain mutation/outbox |
| NFR-006 | v0.1 → v1.0 | Evidence/provenance/verification labels và access control |
| NFR-007 | v0.1 | Raw backup/restore, reconciliation và recovery drill |
| NFR-008 | v0.2 | Link-level unmerge, resumable relink, projection rebuild |
| NFR-009 | v0.1 → v0.2 | Claim conflict và raw/version preservation |
| NFR-010 | v0.1 | Least-privilege AuthN/AuthZ và secret boundary |
| NFR-011 | v0.1 → v0.5 | Data classification; Document Center isolation sâu ở v0.5 |
| NFR-012 | v0.1 → v0.5 | Encryption/access/redaction cho dữ liệu nhạy cảm |
| NFR-013 | v1.0 | Retention/deletion policy chi tiết; tạm thời có audit và access restriction |
| NFR-014 | v0.1 | Source policy, permission, terms và adapter gate |
| NFR-015 | v0.1 | Access-limited state, không vòng tránh cơ chế nguồn |
| NFR-016 | v0.1 | Failure state, outbox/checkpoint không success giả |
| NFR-017 | v0.1 | Stable execution key, at-least-once, idempotent consumer |
| NFR-018 | v0.1 | Timestamp/timezone theo Observation/occurrence/publish/verify |
| NFR-019 | v0.1 | Unicode/normalization stages cho tiếng Việt |
| NFR-020 | v0.2 | Confirmation/reason/review cho merge/correction rủi ro |
| NFR-021 | v0.2 | UI verification labels, AI inference không official |
| NFR-022 | v1.0 | SLO/SLA/RTO/RPO/performance sau khi chốt vận hành |
| NFR-023 | v0.1 | Logs, metrics, queue/source health và collection/notification error alert từ đầu |
| NFR-024 | v0.1 → v1.0 | Runbook, backup/restore và deploy/monitor không phụ thuộc máy cá nhân; hoàn thiện production ở v1.0 |
| NFR-025 | v1.0 | Accessibility detail gate |
| NFR-026 | v1.0 | Audit/evidence export theo AuthZ; audit nội bộ đã có từ v0.1 |
| NFR-027 | v0.2 | Human review/edit/reject/unmerge path |
| NFR-028 | v0.1 | Source lane isolation, Facebook không hard dependency |
| NFR-029 | v0.1 → v0.3 | Monitoring tự động v0.1; Discovery automation mở rộng v0.3 |
| NFR-030 | v0.1 | Scheduler/checkpoint/last success-failure |
| NFR-031 | v0.1 | Bounded retry/backoff, DLQ/pause |
| NFR-032 | v0.1 → v0.3 | Access/change/delete evidence v0.1; discovery/change coverage mở rộng v0.3 |
| NFR-033 | v0.1 | Error/time/queue/cost metrics và budget |
| NFR-034 | v0.1 → v0.2 | Processing Run/provenance collection rồi AI |
| NFR-035 | v0.1 → v0.2 | Security/prompt-injection boundary v0.1; AI risk policy v0.2 |
| NFR-036 | v0.5 | Document Center data minimization/no scan mặc định |
| NFR-037 | v0.1 → v0.2 | Raw replay/reprocess/outbox không phá provenance |

Đối chiếu với `MVP.md`: bảng trên có đủ 66/66 FR và 37/37 NFR, mỗi mã có phiên bản mục tiêu và realization kiến trúc tương ứng. Đặc biệt observability, security, audit, backup/restore, idempotency và vận hành không bị trì hoãn khỏi v0.1 nếu v0.1 đã dùng dữ liệu thật; NFR-023 là v0.1 và NFR-024 bắt đầu từ v0.1, hoàn thiện ở v1.0.

### 10.3 Mapping theo phiên bản

| Phiên bản | Thành phần kiến trúc bật | Giới hạn chủ động |
|---|---|---|
| v0.1 Data Foundation | Source Registry, Monitoring giới hạn, Collection, Scheduler/Worker, Raw, Normalization/Dedup, Processing Run, durable outbox/checkpoint/lease, audit, backup/restore, observability, crawler security, Facebook feasibility lane | Chưa phát hành full Project/AI/Event; Source Discovery chỉ qualification/candidate |
| v0.2 Project Intelligence | AI Engine, Project Intelligence, Entity Resolution, Verification, Event Aggregation, timeline, search/newsfeed, merge/unmerge | Không tự xác nhận chính thức; AI canonical write qua policy |
| v0.3 Monitoring & Alerts | Source Discovery activation, change detector, follow, Alert/Notification, pause/resume dashboards | Không biến alert thành sự thật mới |
| v0.4 Legal Intelligence | Legal Document/Version/Clause, diff, impact analysis, legal provenance, Application/Document Requirement Reference contract | Không thay tư vấn pháp lý; không phụ thuộc Document Center v0.5 |
| v0.5 Document Center | Foundation/supplemental requirements, forms, instructions, checklist, legal impact warning | Chưa lưu scan nhạy cảm mặc định |
| v1.0 MVP Release | Tích hợp, hardening, security/recovery, production runbook, UX/accessibility theo phê duyệt | Vẫn giữ nguyên các giới hạn quyền nguồn |

## 11. Quy mô và khả năng mở rộng toàn quốc

Kiến trúc mở rộng theo chiều ngang ở các điểm có tính độc lập tự nhiên:

- source adapter/worker có thể partition theo source hoặc địa bàn;
- job priority và budget tách theo P0/P1/P2, không để một source chiếm toàn bộ queue;
- Project/Event/Legal query có thể tối ưu/index riêng mà không đổi domain model;
- Raw Evidence storage có thể mở rộng dung lượng và retention độc lập Structured Storage;
- thông báo có delivery queue độc lập với collection;
- source policy hỗ trợ tỉnh/thành, cơ quan, ngôn ngữ, timezone và cadence khác nhau.

Chưa tách microservice. Chỉ tách khi có bằng chứng từ tải, lỗi cô lập, yêu cầu bảo mật, team ownership hoặc cadence khác biệt đủ lớn.

## 12. PoC và quyết định còn mở

### PoC ưu tiên

1. Một vertical slice HTML/PDF từ nguồn Hà Nội: fetch, raw evidence, parse, normalize, raw/normalized hash, Source Item Identity, checkpoint, retry và restore.
2. Adapter Facebook có quyền hoặc manual ingestion, kiểm tra access state, field coverage, backfill/incremental và rate limit; không scraping.
3. Parser sandbox với HTML/PDF/OCR mẫu, file độc hại, prompt injection và giới hạn tài nguyên.
4. Project resolution trên dữ liệu tên/địa chỉ/chủ đầu tư biến thể, có review queue và historical relink.
5. Event aggregation và unmerge trên nhiều Source Item cùng/khác sự kiện.
6. Transaction/outbox/replay test cho crash giữa raw store, metadata, stage enqueue, checkpoint, AI output và canonical write.
7. Lease heartbeat/fencing test cho Worker A stale và Worker B claim, gồm timeout/cancel/retry.
8. Backup/restore và cost budget trên macOS ARM64, Ubuntu Linux x86-64, production Linux ARM64/x86-64 giả lập hoặc môi trường được phê duyệt.
9. Legal clause diff và Application/Document Requirement Reference trước khi triển khai v0.4.

### Quyết định còn mở

- Structured Storage và Raw Evidence Storage dùng cùng hay khác loại storage.
- Durable queue/scheduler cụ thể và cơ chế lease/lock.
- Parser/OCR sandbox chạy cùng Worker hay process riêng.
- AI provider abstraction hỗ trợ local, hosted hoặc cả hai ở mốc nào.
- Chính sách retention, mã hóa, backup, RTO/RPO và chi phí.
- Kết quả benchmark resource target VPS riêng 2 vCPU/4 GB/40–60 GB, khả năng Oracle Always Free và vai trò InstaBox PoC/Staging.
- Search index là module trong Structured Storage hay deployment unit riêng.
- Mức scale khiến việc tách worker/parser/source adapter thành process riêng trở nên cần thiết.
- Quy tắc tự động hóa và reviewer/approval cho từng loại risk.

## 13. Kết luận

Kiến trúc đề xuất là Modular Monolith có boundary nghiệp vụ rõ, Background Workers cho tác vụ dài, raw/structured storage tách biệt, Transactional Outbox/durable stage transition, lease fencing và adapter interface cho nguồn. Đây là nền tảng đủ đơn giản cho một developer nhưng vẫn giữ đường mở rộng toàn quốc. Mọi chi tiết framework, database, ngôn ngữ, model AI, cloud và nhà cung cấp được để mở cho bước Tech Stack Selection sau review kiến trúc.
