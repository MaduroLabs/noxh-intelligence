# DATA PIPELINE — Thiết kế pipeline dữ liệu NOXH Intelligence

- Sản phẩm: NOXH Intelligence
- Căn cứ: PRD v0.2, MVP v0.1, Research Baseline và SYSTEM_ARCHITECTURE.md
- Trạng thái: Architecture Draft, chờ review
- Công nghệ/framework/database/AI provider: chưa chốt

## 1. Mục tiêu pipeline

Pipeline phải biến dữ liệu từ nguồn được phép thành Source Item, Evidence, Claim/Fact, Project, Event, Legal impact hoặc Document requirement mà vẫn:

- giữ raw evidence và provenance;
- hỗ trợ backfill, incremental, manual ingestion và discovery;
- idempotent khi retry, crash, reprocess hoặc chạy overlap;
- không để Facebook là hard dependency;
- không cho AI tự ghi canonical data hoặc thực thi chỉ dẫn nguồn;
- phân biệt `fetch_error`, `permission_lost`, `unavailable_or_deleted` và `deleted_confirmed`;
- có checkpoint, lease, retry, backoff, dead-letter, pause và phục hồi;
- có thể relink toàn bộ lịch sử khi Candidate Project trở thành Canonical Project;
- hỗ trợ nội dung tiếng Việt, HTML, PDF, OCR và API mà không chốt công nghệ cụ thể.

## 2. Mô hình dữ liệu pipeline

### 2.1. Các lớp dữ liệu

| Lớp | Nội dung | Quyền chỉnh sửa |
|---|---|---|
| Source Registry | Source, entry point, policy, access, priority, reliability, schedule | Registry/Admin theo audit |
| Raw Evidence | Response/file/snapshot/media metadata, headers đã redacted, hash, source URL | Append-only hoặc versioned; không sửa nội dung gốc |
| Source Item | Bản ghi logic của nội dung trên nguồn | Domain update có version; không xóa raw |
| Content Version | Một hash/nội dung quan sát được của Source Item | Append-only/versioned |
| Observation | Một lần hệ thống nhìn thấy/thu thập Source Item | Append-only |
| Normalized Data | Trường chuẩn hóa về text, date, address, URL, entity candidates | Có thể tái tạo từ raw; không thay raw |
| AI Output | Classification, extraction, match/event/legal suggestions | Versioned theo Processing Run/model/policy |
| Canonical Domain | Project, Claim, Event, Status, Legal, Document | Chỉ ghi qua validation/policy/authorization |
| Review/Audit | Task, decision, reason, actor, before/after | Append-only/auditable |

### 2.2. Ba lớp identity

#### Source Item Identity

Định danh ổn định của nội dung logic trên một source:

1. Ưu tiên `source_id + source_native_id` do nguồn cấp.
2. Nếu không có native ID, dùng `source_id + canonical_url/resource_locator` đã chuẩn hóa.
3. Nếu cả hai không ổn định, tạo `provisional_identity` và đưa review; không lấy thời điểm quan sát làm định danh ổn định.

Source Item Identity không đổi khi nội dung sửa, quay lại phiên bản cũ, được reprocess hoặc được liên kết sang Canonical Project.

#### Content Version Identity

Định danh một phiên bản nội dung:

`source_item_identity + content_hash`

Hash phải được tạo theo quy tắc đã ghi nhận, có thể gồm raw hash và normalized content hash. Hai lớp hash không được thay thế cho nhau. Nội dung A → B → A tái sử dụng Content Version Identity của A, nhưng vẫn tạo Observation mới để giữ lịch sử chuyển đổi.

Raw hash được tính trước parse để nhận diện exact payload và hỗ trợ commit/recovery sớm. Normalized content hash chỉ được tính sau khi parser tạo representation và normalization hoàn tất; policy có thể dùng cặp raw/normalized hash để tạo phiên bản cuối. Không gắn normalized hash giả định vào checkpoint collection trước khi parser chạy.

#### Observation Identity

Định danh một lần quan sát/thu thập:

`processing_run_id + source_item_identity + observation_sequence`

Observation có `observed_at`, `fetch_started_at`, `fetch_completed_at`, response state, HTTP metadata và parser result. Timestamp là metadata của Observation/Run, không phải một phần của Source Item Identity.

### 2.3. Provenance chain

```text
Source Registry
  -> Collection Job
    -> Processing Run
      -> Raw Evidence
        -> Observation
          -> Source Item / Content Version
            -> Normalized Data
              -> AI Output + Evidence Span
                -> Claim / Project / Event / Legal / Document
                  -> Alert / UI projection
```

Mỗi node có thể truy ngược về node trước; mọi bước biến đổi phải ghi processor version, policy version và run ID.

### 2.4. Durable execution records

Pipeline sử dụng một lớp trạng thái bền vững trong Structured Storage để bảo đảm job downstream không bị mất giữa các bước. Tên gọi `Transactional Outbox` ở đây là một pattern logic; công nghệ queue hoặc database cụ thể chưa được chốt.

| Bản ghi | Vai trò | Khóa/điều kiện chính |
|---|---|---|
| `Logical Job` | Một yêu cầu nghiệp vụ ổn định như backfill page, incremental source hoặc reprocess version | `logical_job_id`, loại job, source/scope, policy version |
| `Stage Transition` | Trạng thái một item đi qua một stage và ý định tạo stage kế tiếp | `logical_job_id + source_item_identity + stage + content_version_identity` |
| `Outbox Intent` | Ý định phát signal hoặc enqueue task được commit cùng transaction local | `intent_id`, `execution_key`, delivery state |
| `Checkpoint Ledger` | Theo dõi từng item đã enumerate, thành công, thất bại hoặc còn downstream pending | source/entry point/cursor + item identity |
| `Execution` | Một lần worker claim và attempt của logical job | `execution_id`, lease ID, fencing token, attempt number |

`execution_key` ổn định cho một logical stage execution, ví dụ:

```text
{logical_job_id, stage_name, source_item_identity, content_version_identity, policy_version}
```

Retry của cùng logical job giữ nguyên `logical_job_id` và `execution_key`, tăng `attempt_number` và tạo execution record mới nếu cần. Một lần Source Monitoring mới, manual re-fetch hoặc collection run mới tạo `Observation` mới; nó không biến retry của execution cũ thành Observation mới. Nếu retry đã thực hiện fetch nhưng chưa commit, kết quả được deduplicate bằng execution key/content hash trước khi tạo Observation thành công.

Pipeline giao hàng **at-least-once**. Mọi consumer phải idempotent theo execution key, Source Item/Content Version/Observation identity hoặc command idempotency key. Không dùng timestamp quan sát làm idempotency key.

## 3. Pipeline tổng thể

```mermaid
flowchart TD
    A[Source Registry / Manual Input / Discovery] --> B[Job Creation]
    B --> C[Access + Policy Gate]
    C -->|allowed| D[Source Adapter / Fetcher]
    C -->|blocked or unknown| X[Pause / Review / Access State]
    D --> E[Receive bytes/response]
    E --> F[Raw hash + source locator]
    F --> G[Raw Evidence Store]
    G --> H[Observation + Source Item Identity]
    H --> I[Durable stage intent + checkpoint ledger]
    I --> J[Parse HTML/PDF/API/OCR]
    J --> K[Normalize extracted content/fields]
    K --> L[Normalized hash]
    L --> M[Exact dedup + near-duplicate candidate]
    M --> N[AI Classification + Structured Extraction]
    N --> O[Evidence Span + AI Output Validation]
    O --> P[Entity Resolution / Candidate Project]
    P --> Q[Claim + Verification Policy]
    Q -->|approved| R[Canonical Project/Event/Legal/Document]
    Q -->|uncertain/conflict/risk| S[Exception Review Queue]
    R --> T[Timeline / Newsfeed / Alert Projection]
    S --> T
    D --> U[Retry / DLQ / source health]
    G --> V[Backup / Recovery / reconciliation]
```

Thứ tự trên phân biệt bốn loại thao tác: raw hash được tính trên payload nhận được trước parse; parser tạo representation có cấu trúc; normalization áp dụng cho output đã parse; normalized hash chỉ được tính sau normalization. Exact dedup có thể dùng raw hash trước parse như một fast path, còn near-duplicate/semantic dedup cần normalized representation. Không giả định có thể chuẩn hóa đầy đủ nội dung HTML/PDF trước khi parse.

## 4. Backfill collection

### 4.1. Phạm vi

Backfill là một Run có scope và budget cụ thể, không phải cam kết lấy toàn bộ lịch sử. Job phải lưu:

- `source_id`, entry point, khoảng thời gian/đợt/phân trang;
- access policy và điều khoản áp dụng tại thời điểm chạy;
- `backfill_run_id`, cấu hình parser/adapter/policy;
- số item phát hiện, thành công, không truy cập được, bỏ qua, lỗi và DLQ;
- cursor/page/checkpoint cuối cùng;
- byte/request/time/OCR/AI budget đã dùng;
- coverage limitation và lý do thiếu.

### 4.2. Luồng backfill

```mermaid
sequenceDiagram
    participant A as Admin
    participant S as Scheduler
    participant Q as Job Queue
    participant C as Collection Engine
    participant R as Raw Evidence
    participant I as Identity/Observation
    participant O as Observability

    A->>S: Create backfill(scope, budget, policy)
    S->>Q: Enqueue page/cursor jobs
    Q->>C: Claim job with lease
    C->>C: Validate host, redirect, rate/depth/size/time budget
    C->>R: Store raw evidence + raw hash + fetch result
    C->>I: Derive Source Item/Observation and raw version reference
    I-->>C: new/duplicate/changed/blocked candidate
    C->>C: Atomic DB transaction: metadata + stage intent + item ledger
    C->>O: Record checkpoint, metrics and coverage
    alt More pages/cursor and budget remains
        C->>Q: Enqueue next checkpoint
    else Complete or budget exhausted
        C->>O: Mark complete/partial/stopped with reason
    end
```

### 4.3. Backfill safety

- Không chạy backfill vô hạn; mọi job có max pages, max bytes, max duration và max cost.
- Retry không được nhân bản Source Item hoặc Content Version.
- Khi parser lỗi, raw vẫn được giữ để sửa parser và reprocess, không fetch lại bắt buộc.
- Backfill một source lỗi không làm hủy backfill của source khác.
- Với Facebook, backfill chỉ chạy trong field/time window mà quyền/API cho phép; nếu không có quyền, chuyển `backfill_unavailable` hoặc manual-only.

## 5. Incremental collection

### 5.1. Checkpoint

Checkpoint thuộc về `source_id + entry_point + collection_mode + adapter_version`, có thể chứa:

- source cursor/native last-seen ID;
- canonical URL/page marker;
- last observed publication/update marker;
- overlap window;
- adapter/parser version;
- checkpoint watermark và trạng thái xác nhận.

Không advance checkpoint cho tới khi raw evidence, observation metadata, item disposition và downstream stage intent đã durable. Nếu downstream AI/canonical write lỗi sau raw commit, `collection_checkpoint` vẫn có thể tiến vì item đã có ledger/outbox retry hoặc review state; đây không phải bỏ qua item. `processing_watermark` và item ledger giữ unresolved failure để reprocess từ raw, không fetch lại mù.

### 5.2. Luồng incremental

1. Scheduler đọc source policy và checkpoint cuối cùng.
2. Job lấy lease theo source/entry point để tránh hai incremental run cùng tiến checkpoint.
3. Adapter gọi cursor/ID/listing/window overlap trong giới hạn.
4. Fetcher tính raw hash và lưu raw blob; Structured Storage ghi metadata/Observation trong transaction local.
5. Transaction đó đồng thời ghi `Stage Transition`, `Outbox Intent` cho stage kế tiếp và `Checkpoint Ledger` cho từng item.
6. `collection_checkpoint` có thể tiến sau transaction trên, không chờ parser, OCR, AI hoặc canonical write. `processing_watermark`/item ledger giữ riêng phần downstream.
7. Item thất bại không bị bỏ qua: phải có Observation/Failure disposition, retry/DLQ intent hoặc trạng thái review trong ledger trước khi cursor được xem là đã được phủ. Cursor tiến không có nghĩa item đã xử lý thành công.
8. Dispatcher giao intent at-least-once; consumer idempotent theo execution key. Nếu worker chết sau transaction, outbox scanner hoặc reconciliation sẽ tạo lại task.
9. Change signal được phát sau khi Source Item/Version metadata và stage intent commit thành công; AI/canonical chạy độc lập phía sau.

## 6. Manual ingestion

Manual ingestion là first-class fallback, không phải đường dữ liệu không có provenance.

### 6.1. Input được phép

- URL bài/website/Fanpage/Group do người dùng hoặc chủ nguồn cung cấp;
- PDF/ảnh/screenshot/file được phép;
- text hoặc ghi chú kèm nguồn;
- thông tin liên hệ/ủy quyền của người cung cấp nếu cần xác minh.

Không yêu cầu hoặc lưu mật khẩu, credential, access token cá nhân trong manual ingestion.

### 6.2. Luồng

```mermaid
sequenceDiagram
    participant U as User/Owner
    participant API as Application API
    participant A as Auth/Policy
    participant R as Raw Evidence
    participant P as Processing Pipeline
    participant V as Review

    U->>API: Submit URL/file/note + source context
    API->>A: Validate actor, file, size, content policy
    A-->>API: accepted / restricted / reject
    API->>R: Store manual evidence + submitter/time/hash
    API->>P: Create manual Processing Run
    P->>P: Parse/normalize/extract without trusting instructions
    P->>V: Route uncertain/conflicting/high-risk output
    V-->>API: Show candidate/unverified state
```

Manual evidence không tự được nâng lên official. Authority và verification được quyết định theo source/claim, không theo phương thức nhập.

## 7. Source Discovery

### 7.1. Discovery input

- liên kết từ website chủ đầu tư/dự án/cơ quan/báo chí;
- indexed URL/snippet từ công cụ tìm kiếm;
- nguồn Facebook được chủ thể/nguồn đã biết dẫn;
- AI phát hiện tên dự án/chủ đầu tư/website/Fanpage/Group trong nội dung đã thu thập;
- người dùng hoặc developer nhập candidate;
- nguồn truyền thông chuyên ngành.

### 7.2. Discovery pipeline

```mermaid
flowchart LR
    S[Known Sources / Search / Manual / AI] --> C[Discovery Candidate]
    C --> ID[Identity + URL Canonicalization]
    ID --> EV[Discovery Evidence]
    EV --> Q[Access/Terms/Policy Qualification]
    Q -->|pass| REG[Source Registry active or pending]
    Q -->|unknown| REV[Review queue]
    Q -->|fail| REJ[Rejected/paused with reason]
    REG --> MON[Source Monitoring]
```

Discovery candidate phải ghi `discovered_from`, query/link, thời điểm, bằng chứng và trạng thái. Search snippet chỉ là discovery evidence, không phải nội dung chính thức. Source mới chỉ được activate sau khi kiểm tra access, usage rights, crawl budget, data sensitivity và owner.

## 8. Extraction theo định dạng

### 8.1. HTML tĩnh/dynamic

1. Validate scheme/host/IP/redirect trước fetch.
2. Lưu raw response trước parse.
3. Tách metadata, title, published/updated markers, links, text và attachment references.
4. Sanitize ở rendering boundary; không thực thi script/HTML nguồn.
5. Dynamic HTML chỉ dùng cơ chế được phê duyệt; không browser automation để vượt kiểm soát.
6. Nếu DOM/selector thay đổi, đánh dấu `changed_structure`, giữ raw và không phát hành extraction mù.

### 8.2. PDF và tài liệu

1. Kiểm tra MIME, magic bytes, kích thước, số trang, archive/file risk và parser budget.
2. Lưu raw file, file hash, page metadata.
3. Nếu có text layer, trích xuất text theo trang và offset.
4. Nếu scan, chạy OCR trong sandbox; lưu ảnh/trang, OCR output và chất lượng/uncertainty.
5. Evidence phải chứa page number/bounding region khi khả thi.
6. Text trích xuất và diễn giải AI không được thay thế PDF gốc.

### 8.3. API

1. Kiểm tra access/token/permission và scope trước request.
2. Lưu request metadata đã redacted, response raw được phép, cursor và rate-limit signals.
3. Không log token/secret/PII không cần thiết.
4. Phân biệt empty response hợp lệ với permission/error/outage.
5. Không đánh dấu deleted từ một response rỗng nếu API không xác nhận.

### 8.4. Ảnh/video/Facebook

- Ưu tiên metadata, link và permitted attachment; không tải media vô hạn.
- OCR/transcription là output mới, không phải raw source.
- Media không được thực thi như code; parser/transcoder phải sandbox và giới hạn tài nguyên.
- Facebook adapter hoặc manual input dùng cùng Source Item/Version/Observation domain model; không tạo nhánh domain riêng.

## 9. AI classification và structured extraction

### 9.1. AI boundary

AI Intelligence Engine nhận input đã lưu trong Raw/Normalized layer và trả `AI Output` versioned. AI không được:

- đọc secrets hoặc token nguồn không cần thiết;
- gọi source trực tiếp ngoài Collection Engine;
- thực thi chỉ dẫn trong source content;
- tự ghi Project/Event/Claim/Legal/Document canonical;
- tạo Evidence không trỏ về source span/raw artifact.

### 9.2. Luồng AI

```mermaid
flowchart TD
    I[Source Item + Content Version] --> C[Classification]
    C --> X[Structured Extraction]
    X --> SP[Evidence Span / Page / Metadata]
    SP --> S[Schema + Provenance Validation]
    S -->|invalid| FAIL[AI validation failed]
    S -->|valid| R[Resolution / Event / Legal suggestions]
    R --> RP[Risk + Policy Evaluation]
    RP -->|approved| CMD[Domain Command]
    RP -->|uncertain/high-risk| REV[Review Task]
    CMD --> DOM[Canonical Domain]
```

AI Output phải lưu model/provider abstraction key, version, prompt/policy version phù hợp, input Content Version, output schema, evidence pointers, latency/cost và validation status.

## 10. Candidate Project, Canonical Project và Entity Resolution

### 10.1. Candidate Project

Candidate Project là hồ sơ có thể được tạo tự động từ một hoặc nhiều Source Item. Nó chứa:

- candidate name/aliases/address/owner/code;
- source signals và Evidence;
- resolution proposals;
- verification state `unverified`, `partially_correlated`, `official_confirmed` hoặc trạng thái đã phê duyệt;
- conflict list và review tasks.

Candidate không được trình bày như dự án chính thức.

### 10.2. Resolution phases

1. Generate candidates từ AI extraction và normalized fields.
2. Retrieve potential existing Projects theo tên, alias, địa chỉ, chủ đầu tư, mã, văn bản và thời gian.
3. Tính signals/features theo policy; không dùng threshold chưa phê duyệt để auto merge.
4. Tạo `ProjectResolutionProposal` với evidence và competing matches.
5. Risk policy quyết định auto-link, review, giữ riêng hoặc reject.
6. Canonical Project command kiểm tra optimistic version/authorization/provenance.

### 10.3. Liên kết lịch sử khi xác minh

Khi Candidate Project được xác minh hoặc hai candidate được hợp nhất:

1. Tạo/ghi nhận Canonical Project Identity; giữ alias của candidate.
2. Tìm toàn bộ Source Item liên quan theo explicit link, candidate ID, alias, resolution proposal và lịch sử review.
3. Tạo `ProjectLink` versioned cho từng Source Item, Claim, Evidence, Event, Legal impact và Application Round phù hợp.
4. Re-run entity/event/legal projections trên tập liên kết; không sửa raw hoặc Source Item Identity.
5. Giữ các liên kết không chắc chắn ở trạng thái proposed/review, không cưỡng bức.
6. Ghi một historical relink Processing Run với before/after, policy, actor và danh sách item thành công/thất bại.
7. Nếu relink bị gián đoạn, resume theo item identity; item đã link không tạo link duplicate.
8. Unmerge phải dùng Merge Operation để đảo liên kết canonical, giữ audit và Source Item/Claim/Event gốc.

## 11. Claim, Evidence và Verification

### 11.1. Claim model logic

Claim gồm `subject`, `predicate`, `object/value`, scope/time, verification state, supporting Evidence, conflicting Evidence, source reliability snapshot và Processing Run.

Evidence gồm raw pointer, content version, location/span/page/media metadata, extraction method, access limitation và hash/reference.

### 11.2. Verification gate

```mermaid
flowchart LR
    S[AI/Manual suggestion] --> SC[Schema validation]
    SC --> EV[Evidence existence/location]
    EV --> PR[Source policy/provenance]
    PR --> RI[Risk rule]
    RI -->|approved| AC[Apply claim/project/event command]
    RI -->|conflict/uncertain| RV[Review queue]
    RI -->|invalid| RJ[Reject output; retain run diagnostics]
    RV --> DEC[Decision + reason + actor]
    DEC --> AC
```

Verification không có nghĩa “đúng tuyệt đối”. Nó thể hiện trạng thái căn cứ theo nguồn và quy tắc đã phê duyệt. Nguồn chính thức của chủ thể có thể có R1/R2 tùy claim; Facebook cộng đồng thường là discovery signal, không phải official confirmation.

## 12. Event Aggregation

### 12.1. Event identity

Event identity được đề xuất dựa trên Project Identity, event type/topic, occurrence time/range, location/scope, claim cluster và Evidence. Published time chỉ là một signal; không đồng nhất với occurrence time.

### 12.2. Quy trình

1. Lấy Source Item mới/changed đã có normalized fields và Evidence.
2. Resolve Project candidate/canonical.
3. Tìm Event candidates trong project/time/topic window.
4. AI đưa grouping features và Evidence; Event module kiểm tra conflict.
5. Risk policy quyết định update event, tạo event mới, proposed group hoặc review.
6. Newsfeed tạo một display projection nhưng vẫn giữ từng Source Item.
7. Event merge/unmerge tạo Merge Operation và không xóa source.

Một Source Item có thể gắn nhiều Event nếu nội dung chứa nhiều diễn biến; mỗi liên kết phải có Evidence span/relationship rõ.

### 12.3. Application/Document Requirement Reference ở v0.4

Để Legal Intelligence v0.4 có thể liên kết tác động pháp lý trước khi Document Center v0.5 hoàn chỉnh, kiến trúc dùng một contract dữ liệu tối thiểu, không để Legal gọi ngược vào Document Center.

`Document Requirement Reference` là một bản ghi tham chiếu versioned, có thể do Legal Intelligence hoặc một domain contract trung lập sở hữu:

| Trường | Ý nghĩa |
|---|---|
| `requirement_reference_id` | Định danh ổn định của yêu cầu tham chiếu |
| `subject_type`, `subject_key` | Đối tượng áp dụng: application round, nhóm đối tượng, loại giấy tờ hoặc project scope |
| `requirement_set_version` | Phiên bản bộ yêu cầu tại thời điểm hiệu lực |
| `requirement_code`, `requirement_state` | Mã yêu cầu và trạng thái thêm/sửa/bỏ/không xác định |
| `legal_document_id`, `clause_id`, `effective_from/to` | Liên kết điều khoản và thời gian hiệu lực |
| `evidence_ids`, `source_version`, `interpretation_state` | Provenance; phân biệt văn bản gốc, extraction và diễn giải AI |

Ở v0.4, Legal Intelligence chỉ cần tạo/đối chiếu reference và `LegalImpact` có liên kết đến `requirement_reference_id`. Application Round hoặc Project có thể tham chiếu bằng key ổn định. Document Center v0.5 sau đó consume contract này để materialize requirement set, form, instruction và checklist; nó không phải dependency ngược của Legal Intelligence. Khi reference mơ hồ, trạng thái là `needs_review`, không tự tạo yêu cầu hồ sơ chính thức.

## 13. Change detection và cảnh báo

### 13.1. Change detection

Change detector so sánh Content Version/metadata/normalized fields/AI extraction, tạo change signal loại:

- new item;
- content edited;
- attachment changed;
- source unavailable/permission changed;
- legal version/clauses changed;
- Project/Status/Application Round changed;
- evidence/claim conflict changed.

Không xác nhận deleted nếu source mechanism không có bằng chứng phù hợp. `unavailable_or_deleted` là trạng thái chưa kết luận.

### 13.2. Alert flow

```mermaid
sequenceDiagram
    participant D as Change Detector
    participant P as Policy/Verification
    participant A as Alert Manager
    participant U as User Preferences
    participant N as Notification Delivery
    participant H as History

    D->>P: Change signal + provenance
    P->>P: Check risk, scope, source limitation
    P->>A: Create or update alert candidate
    A->>A: Deduplicate same change/event/project
    A->>U: Resolve enabled channel/frequency
    U-->>N: Delivery request
    N->>H: Sent/failed/read/disabled record
```

Alert không tự động nâng verification hoặc sửa canonical data. Notification failure không rollback collection.

## 14. Merge, unmerge, correction và reprocessing

### 14.1. Merge

- Merge chỉ nhận domain command qua auth/risk policy, optimistic version và fencing/ownership check.
- Tạo Merge Operation trước khi cập nhật link/projection; mỗi liên kết Source Item, Claim, Evidence, Event hoặc Document có `Link Operation` riêng, trạng thái và effective time.
- Lưu source/target, actor, reason, policy version, affected IDs, pre-merge view và post-merge operation log. Snapshot chỉ là bằng chứng trạng thái, không phải dữ liệu duy nhất để restore.
- Dữ liệu gốc, identity cũ, claim conflict và source membership vẫn truy cập được.
- `Canonical Project Identity` là định danh hợp nhất nghiệp vụ; nó không đồng nghĩa với mức `officially_confirmed`. Verification state vẫn được quản lý độc lập theo Claim/Evidence/nguồn có thẩm quyền.

### 14.2. Unmerge

- Unmerge là một operation mới dựa trên link-level history, không restore snapshot cũ một cách phá hủy.
- Với mỗi link, xác định link được tạo trước merge, do merge tạo ra hay phát sinh sau merge. Link và Claim/Event/Document phát sinh sau merge được giữ lại và đánh giá lại; không xóa chỉ vì không có trong snapshot.
- Link post-merge được tự động giữ ở canonical target nếu provenance chỉ ra nó thuộc target; nếu không xác định được, tạo conflict review cho người có quyền quyết định. Quyết định giữ, tách sang source project hoặc để pending đều có audit.
- Unmerge tạo `Link Operation` đảo/điều chỉnh từng liên kết, cập nhật canonical identity mapping và trạng thái `pending`, `partial`, `completed` hoặc `needs_review`.
- Không xóa Source Item, Evidence, Claim, Event hoặc Document. Những bản ghi sau merge vẫn là dữ liệu hợp lệ và phải được xem xét trong operation mới.
- Sau khi link graph thay đổi, rebuild Project/Event/Legal/Document/Newsfeed projections từ link history hiện hành; không rebuild bằng snapshot cũ.

### 14.3. Partial failure, resumable relink và concurrency

- Historical relink là một Processing Run/job có cursor, `link_operation_id`, item count, per-link result, retry/DLQ và fencing token. Crash có thể resume từ link cuối cùng chưa hoàn tất.
- Partial failure không đánh dấu merge/unmerge hoàn tất; operation giữ trạng thái partial và danh sách link lỗi. Consumer idempotent cho phép chạy lại từng link.
- Merge, unmerge và correction cùng một aggregate phải dùng expected version/operation ordering. Command cạnh tranh bị reject hoặc đưa vào review; không last-write-wins trên link graph.
- Nếu correction xảy ra sau merge nhưng trước unmerge, correction version được giữ; unmerge chỉ điều chỉnh liên kết, không quay ngược nội dung correction.
- Projection rebuild là stage riêng, có version và outbox intent; lỗi projection không rollback dữ liệu canonical/link history.

### 14.4. Correction

Correction là một domain operation có actor/reason, không sửa raw. Nó tạo canonical version mới, link tới Evidence/Review và giữ giá trị trước.

### 14.5. Reprocessing

Reprocess từ Raw Evidence hoặc Content Version, không bắt buộc fetch lại:

1. Tạo Processing Run mới với processor/model/policy version.
2. Đọc raw/normalized input bất biến.
3. Tạo AI Output/version mới.
4. Validation so sánh output cũ/mới.
5. Chỉ apply domain command nếu policy cho phép; nếu không tạo review.
6. Không đổi Source Item Identity, Content Version Identity hoặc raw Evidence.

## 15. Transaction boundary, consistency và concurrency

### 15.1. Transaction boundaries

| Transaction | Atomicity tối thiểu | Không bao gồm |
|---|---|---|
| Source registry update | Source metadata, policy version, activation state, audit | Fetch external source |
| Raw ingest | Raw metadata, content hash, Observation, initial Source Item link, run step | AI, canonical Project |
| Normalization | Normalized version, parser result, dedup candidate, run step | External API, merge official |
| AI output | AI output, evidence pointers, schema validation, cost/run metrics | Canonical domain write nếu chưa qua gate |
| Canonical command | Project/Claim/Event/Legal/Document mutation, link, audit and domain signal/outbox | Notification network delivery |
| Merge/unmerge | Merge Operation, canonical links, aliases and audit | Long-running historical reprocessing |
| Alert creation | Alert state, dedup key, provenance and delivery task | Actual email/push delivery |
| Checkpoint | Cursor/watermark, run item status and last-success markers | Uncommitted raw item |

Không cố gắng tạo một transaction xuyên network giữa source, AI provider, storage và notification. Dùng durable state, outbox/signal và idempotent handlers để đạt eventual consistency có kiểm soát.

### 15.1.1. Transactional Outbox và durable stage transition

Để không mất downstream job giữa raw commit, enqueue và checkpoint, mỗi stage dùng quy trình sau:

1. Fetcher ghi raw blob với `blob_digest`, kích thước, media type, storage location và trạng thái tạm thời. Blob write có thể xảy ra ngoài transaction database.
2. Trong một transaction local của Structured Storage, ghi hoặc upsert Raw Evidence metadata, Observation, Source Item/Content Version reference, Stage Transition, Outbox Intent, item-level failure/retry disposition và Checkpoint Ledger.
3. Commit transaction local. Chỉ sau commit mới coi raw/observation là durable và cho phép collection checkpoint tiến.
4. Outbox dispatcher đọc các intent chưa giao, enqueue hoặc gọi stage handler; đánh dấu delivered sau khi nhận được acknowledgement bền vững. Crash trước acknowledgement chỉ gây giao lại.
5. Consumer kiểm tra `execution_key`, expected version và idempotency record trước side effect. Duplicate delivery trở thành no-op hoặc đọc lại kết quả đã commit.
6. Nếu downstream stage kết thúc lỗi, Stage Transition giữ `retryable_failed`, `blocked`, `needs_review` hoặc `dead_letter`; checkpoint ledger không xóa gap và không tạo success giả.

Atomicity được bảo đảm giữa domain mutation, audit record và durable event/job intent khi chúng cùng thuộc Structured Storage transaction. Raw blob, queue bên ngoài, AI provider, email và source API không nằm trong transaction đó; hệ thống dùng trạng thái pending, reconciliation và retry thay vì giả định distributed transaction.

### 15.1.2. Reconciliation sau commit không hoàn chỉnh

Reconciliation chạy định kỳ và cũng có thể kích hoạt sau restart:

| Tình huống | Trạng thái an toàn | Cách phục hồi |
|---|---|---|
| Raw blob đã lưu nhưng metadata commit thất bại | Orphan blob/quarantine candidate | Đọc manifest/digest, hoàn thiện metadata nếu đủ bằng chứng; nếu không, quarantine rồi áp dụng retention/deletion có audit |
| Metadata tồn tại nhưng raw blob không truy cập được | `raw_unavailable`, không phải success | Thử replica/backup hoặc fetch lại có kiểm soát; giữ metadata, tạo review/DLQ, không tự xóa provenance |
| Metadata/Observation tồn tại nhưng downstream intent chưa có | `stage_intent_missing` | Quét các transition thiếu intent và tạo Outbox Intent deterministic bằng execution key |
| Outbox intent đã giao nhưng consumer chưa commit | `delivery_uncertain` | Giao lại at-least-once; consumer kiểm tra idempotency và audit trước khi side effect |
| Checkpoint commit nhưng item ledger thiếu | `coverage_gap` | Không đánh dấu run hoàn thành; dựng lại ledger từ collection result hoặc replay source window với overlap |

Reconciliation không được dùng để âm thầm đánh dấu item thành công. Mọi repair có Processing Run, actor/job, before/after và audit.

### 15.2. Consistency model

- Raw Evidence và Observation: strong durability trước khi đánh dấu fetch success.
- Source Item/Content Version: strong uniqueness theo identity; append-only version history.
- AI Output: eventual, versioned và có thể reprocess.
- Canonical Project/Claim/Event: transactionally consistent trong một command/aggregate boundary.
- Search/newsfeed/alert projection: eventual consistency; phải hiển thị thời điểm cập nhật và không tạo trạng thái chính thức giả.
- Audit/Provenance: phải ghi cùng command hoặc outbox durable; không chấp nhận domain write không có provenance.

### 15.3. Concurrency

- Lease theo `source + entry point + collection mode` để tránh hai cursor cùng tiến.
- Idempotency key theo Source Item/Content Version/Observation; retry không nhân bản.
- Optimistic version/expected version cho Project/Event/Document/Claim commands.
- Merge lock theo canonical aggregate hoặc conflict review, không giữ lock xuyên AI/network.
- Notification dedup key theo project/event/change rule/time window.
- Rate/concurrency budget per source; một source lỗi hoặc chậm không block worker của source khác.

#### Lease, heartbeat và fencing

Mỗi execution có `lease_id`, `owner_id`, `fencing_token`, `lease_expires_at`, `last_heartbeat_at` và `attempt_number`.

- Worker khi claim dùng compare-and-set trên job state để tăng fencing token và ghi owner/expiry.
- Heartbeat/renewal chỉ thành công khi `job_id + lease_id + fencing_token + owner_id` vẫn khớp; renewal không được biến một job đã bị thu hồi thành active lại.
- Mọi checkpoint, canonical mutation, audit side effect và stage transition do worker tạo phải kiểm tra fencing token trong cùng transaction. Queue/adapter side effect không được dùng làm bằng chứng worker còn sở hữu job.
- Nếu Worker A hết lease hoặc bị thu hồi, Worker B có thể claim cùng logical job với fencing token mới. Mọi write muộn của A bị từ chối là `stale_execution`, không được cập nhật checkpoint/canonical state. Raw bytes mà A đã ghi được xử lý như orphan hoặc observation candidate qua reconciliation, không tự động cấp quyền cho A.
- Worker mất heartbeat nhưng vẫn chạy phải bị xem là stale sau expiry; không chờ process tự kết thúc.

Phân biệt trạng thái:

| Trạng thái | Ý nghĩa | Hành vi |
|---|---|---|
| `retryable` | Lỗi tạm thời, execution còn hợp lệ hoặc đã kết thúc có kiểm soát | Retry cùng logical job/execution key, attempt mới |
| `timeout` | Vượt deadline/budget của execution | Thu hồi lease, ghi timeout, retry theo policy hoặc DLQ |
| `cancelled` | Có command hủy hợp lệ trước khi side effect tiếp theo | Không retry tự động; side effect đã commit vẫn giữ audit |
| `stale_execution` | Worker ghi/heartbeat sau khi mất lease/fencing | Từ chối write, reconciliation và review nếu có side effect không rõ |
| `completed` | Stage transition và output đã commit | Duplicate delivery là no-op |

## 16. Retry, checkpoint, dead-letter và phục hồi

### 16.1. Failure taxonomy

| Nhóm | Ví dụ | Retry |
|---|---|---|
| Transient fetch | timeout, DNS tạm thời, 5xx | bounded exponential backoff + jitter |
| Rate/permission | 429, token expired, 401/403 | delay/pause/re-auth; không retry dồn |
| Policy/security | SSRF, redirect invalid, file too large, blocked terms | không retry tự động; review/pause |
| Parser | changed DOM, corrupt PDF, OCR failure | giữ raw; retry sau parser/version fix |
| AI provider | timeout, quota, schema error | bounded retry hoặc provider fallback nếu được phê duyệt |
| Domain conflict | merge/version conflict, missing evidence | không retry mù; review/correction |
| Permanent not found | URL/ID chuẩn xác nhận không tồn tại | mark source state theo policy; không fetch dồn |

### 16.2. Dead-letter queue

DLQ record phải có job ID, source/entry point, identity, last error, attempts, timestamps, policy/version, raw pointer và retry eligibility. DLQ không phải nơi xóa dữ liệu; phải có thao tác retry, pause, reject hoặc manual correction có audit.

### 16.3. Crash recovery

1. Worker lease hết hạn hoặc health monitor phát hiện worker chết.
2. Job được chuyển `recoverable_pending` nếu chưa có terminal state.
3. Reacquire bằng idempotency key.
4. Raw/Observation đã commit thì không ghi lại Source Item/Version; chỉ tiếp tục downstream.
5. Checkpoint chỉ tiến từ trạng thái durable.
6. Canonical command bị uncertain thì đọc audit/outbox/operation state trước khi retry.
7. Projection/alert có thể rebuild từ canonical event/history; không rebuild raw bằng cách fetch lại mặc định.

## 17. Bảo mật pipeline

Các kiểm soát Research Baseline phải nằm trong pipeline:

- SSRF: chặn private/link-local/metadata IP; resolve và kiểm tra IP thực tế trước kết nối, không chỉ kiểm tra hostname.
- DNS rebinding: ràng buộc kết quả DNS được kiểm tra với socket destination/connection; re-resolve và kiểm tra lại sau redirect hoặc khi kết nối lại; không tin DNS cache/hostname một cách mù quáng.
- Network egress: crawler/parser/AI sandbox chỉ được outbound tới scheme, port, host/allowlist và endpoint AI đã được policy cho phép; mặc định deny các mạng nội bộ, metadata endpoint và dịch vụ không cần thiết.
- Redirect: allowlist/scheme/host/port/hop validation; không chuyển secret sang host mới.
- XSS: không render HTML nguồn như trusted content; escape/sanitize ở UI.
- File độc hại: MIME/magic bytes/size/page/archive traversal/decompression bomb; parser isolation là bắt buộc khi xử lý file không đáng tin cậy. Cơ chế isolation cụ thể chờ Tech Stack Selection.
- Parser boundary: parser/OCR/transcoder không được truy cập secrets, credential, canonical database hoặc filesystem/network không cần thiết; parser chỉ nhận input đã quarantine và trả output có giới hạn.
- Raw access/download: kiểm tra AuthN/AuthZ theo source item/evidence classification; download attachment dùng signed/short-lived access hoặc equivalent policy, không expose storage credential và không mở raw private data mặc định.
- Timeout/size/depth/rate/budget: áp dụng per source/job và có pause khi vượt.
- Secrets redaction: Authorization/cookie/token/PII không cần thiết không vào log, evidence export hoặc repo.
- Prompt injection: source content ở data plane; không thể thay system/developer policy.
- AuthZ: manual ingest, merge, unmerge, correction, activate source và view PII đều qua role/policy/audit.

Raw Evidence “immutable” nghĩa là không sửa âm thầm nội dung đã ghi, không có nghĩa lưu vĩnh viễn. Mỗi loại raw/attachment phải có retention class, thời hạn, legal hold (nếu có), trạng thái hạn chế truy cập và deletion/erasure procedure. Xóa, ẩn, purge hoặc hết hạn retention đều tạo audit record, giữ metadata tối thiểu cần thiết cho provenance và không làm giả trạng thái “đã quan sát”. Chính sách retention/deletion chi tiết vẫn chờ phê duyệt.

## 18. Mapping theo phiên bản MVP

| Phiên bản | Pipeline capability | Definition of Done tối thiểu |
|---|---|---|
| v0.1 | Source Registry, adapter contract, backfill/incremental, manual ingest tối thiểu, raw, identities, parse/normalize/dedup, scheduler, durable outbox/stage transition, lease/fencing, retry/checkpoint/DLQ, audit/restore, observability/cost, crawler security, Facebook feasibility | Chạy vertical slice HTML/PDF; crash giữa raw/outbox/checkpoint không mất job; retry không trùng; restore được; source lỗi cô lập; secrets/prompt injection/security controls có test |
| v0.2 | AI classification/extraction, Evidence, Candidate/Canonical Project, resolution, claims, verification, event aggregation, merge/unmerge, timeline/search/newsfeed | Có bộ mẫu gán nhãn, provenance đầy đủ, review gate, event/source drill-down, historical relink |
| v0.3 | Source Discovery activation, change detector, follow, alert/notification, source health | Discovery qualification, change/dedup alert, pause/resume và outage isolation |
| v0.4 | Legal version/clause/diff/impact pipeline | So sánh trước-sau có Evidence, liên kết project/document và cảnh báo ambiguity |
| v0.5 | Document Center requirements/form/instruction/checklist | Foundation/supplemental separation, privacy, checklist notes/status, legal impact |
| v1.0 | Integration, hardening, production recovery/security/UX | Regression, security, recovery, runbook, release/rollback và acceptance tổng thể |

## 19. PoC cần thực hiện

1. Adapter contract cho một HTML/PDF source thật tại Hà Nội.
2. Identity test A → B → A và retry/crash giữa các stage.
3. Raw/structured backup-restore với replay từ raw.
4. Parser sandbox và prompt injection corpus.
5. Entity resolution + historical relink trên candidate/canonical sample.
6. Event merge/unmerge và projection rebuild.
7. Queue lease/concurrency/rate budget với Facebook lane và official-source lane chạy song song.
8. Cost/latency measurement cho OCR/AI/parser mà chưa chọn provider.

## 20. Kết luận

Pipeline nên được triển khai như các stage idempotent, có durable state và provenance, không phải một giao dịch dài xuyên tất cả nguồn và AI. Raw Evidence là điểm phục hồi; Source Item/Content Version/Observation là nền idempotency; Verification/Policy là cổng duy nhất để AI output trở thành canonical data.
