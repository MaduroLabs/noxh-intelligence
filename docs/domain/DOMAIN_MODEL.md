# DOMAIN MODEL — NOXH Intelligence

**Phiên bản:** 0.2
**Trạng thái:** Domain Baseline — Reviewed & Accepted
**Căn cứ:** Product Baseline, Research Baseline, Architecture Baseline
**Phạm vi:** Mô hình nghiệp vụ đích và phần cần triển khai theo MVP; chưa chốt database engine, ORM, framework hoặc ngôn ngữ.

## 1. Mục tiêu và nguyên tắc mô hình hóa

Mô hình domain phải giữ được lịch sử, provenance, trạng thái độc lập và khả năng tự động xử lý an toàn trong một Modular Monolith có Background Workers. Mô hình đích bao quát v1.0 nhưng không yêu cầu tạo toàn bộ physical schema ở v0.1.

Các nguyên tắc:

1. `ProjectRecord` là identity nghiệp vụ trung tâm; Source Item, Claim, Event, Legal Impact và Application Round liên kết về ProjectRecord bằng foreign key hoặc link có version.
2. Candidate và Canonical là lifecycle/role của cùng một ProjectRecord ổn định khi có thể; chuyển candidate thành canonical không cần đổi primary key.
3. Canonical identity không đồng nghĩa với `officially_confirmed`; mức xác minh được lưu độc lập bởi Verification/Claim.
4. Source Item, Content Version và Observation là ba lớp identity khác nhau.
5. Raw Evidence không bị sửa âm thầm; normalized, AI output, claim, status và projection đều versioned hoặc audit được.
6. Domain mutation, audit và durable intent phải atomic trong một transaction boundary phù hợp.
7. Nội dung nguồn và kết quả AI là untrusted input/data; chỉ policy/verification được phê duyệt mới có thể cập nhật canonical state.
8. Quan hệ nghiệp vụ dùng bảng liên kết có foreign key rõ; không dùng một bảng polymorphic generic để thay thế mọi quan hệ.
9. Các chiều trạng thái xây dựng, pháp lý, đợt tiếp nhận, truy cập nguồn và xác minh vận hành độc lập.
10. Dữ liệu cá nhân trong Personal Application Tracker tách khỏi dữ liệu dùng chung; MVP không mặc định lưu scan nhạy cảm.

## 2. Bounded Context

### 2.1. Sơ đồ context

```mermaid
flowchart LR
    SG[Source Governance]
    EC[Evidence & Collection]
    INT[Intelligence & Verification]
    PI[Project Intelligence]
    EI[Event Intelligence]
    LI[Legal Intelligence]
    DC[Document Center]
    UN[User & Notification]
    OP[Durable Execution & Operations]
    ID[Identity & Access]

    SG --> EC
    EC --> INT
    INT --> PI
    INT --> EI
    INT --> LI
    LI -->|Requirement Reference contract| DC
    PI --> EI
    PI --> LI
    PI --> DC
    ID --> SG
    ID --> PI
    ID --> DC
    ID --> UN
    OP --> EC
    OP --> INT
    OP --> UN
    PI --> UN
    EI --> UN
    LI --> UN
    DC --> UN
```

Sơ đồ thể hiện hướng dependency nghiệp vụ, không phải process/deployment topology. Các context có thể chạy trong cùng Modular Monolith; giao tiếp qua command, query, domain event và contract versioned.

### 2.2. Catalog bounded context

| Bounded Context | Trách nhiệm | Aggregate chính | Dữ liệu không sở hữu | MVP đầu tiên |
|---|---|---|---|---|
| Source Governance | Registry, entry point, policy, qualification, priority/reliability, activation | `Source` | Raw content, canonical project | v0.1 |
| Evidence & Collection | Fetch/manual ingest, raw artifact, Source Item, Version, Observation, normalized input | `SourceItem`, `CollectionRun` | Project identity, canonical claim | v0.1 |
| Intelligence & Verification | AI output, Evidence Span, Claim, Evidence relation, Verification, conflict/risk policy | `Claim`, `ProcessingRun` | Raw content, final Project merge | v0.2 |
| Project Intelligence | Candidate/Canonical ProjectRecord, Source Item links, aliases, parties, locations, resolution, project links, status tracks, round, read projections | `ProjectRecord`, `ApplicationRound` | Source fetch, legal text | v0.2 |
| Event Intelligence | Event identity, event version, membership, event merge/unmerge | `Event` | Source Item ownership, Project identity | v0.2 |
| Legal Intelligence | Legal document/version/clause, effectiveness, comparison, impact, requirement reference | `LegalDocument`, `DocumentRequirementReference` | Full checklist/personal data | v0.4 |
| Document Center | Requirement set/item, form, instruction, shared project/round requirements, personal tracker | `RequirementSet`, `PersonalApplicationTracker` | Legal source text, official verification | v0.5 |
| User & Notification | User preference, watchlist, alert, notification delivery | `Watchlist`, `Alert` | Source raw content, canonical business truth | v0.3 |
| Identity & Access | User, role, permission, scope and authorization decision | `User` | Business content ownership | v0.1 |
| Durable Execution & Operations | Job, execution, lease, stage, outbox, checkpoint, DLQ, reconciliation, review, audit | `LogicalJob`, `ProcessingRun`, `ReviewTask` | Domain truth of other contexts | v0.1 |

## 3. Aggregate và ownership

### 3.1. Aggregate catalog

| Aggregate root | Context sở hữu | Entity/value object bên trong | Transaction boundary chính | Invariant cốt lõi |
|---|---|---|---|---|
| `Source` | Source Governance | SourceEntryPoint, SourcePolicyVersion, SourceQualification | Activate/pause source + audit + outbox | Chỉ source đã qualification/policy mới active |
| `SourceItem` | Evidence & Collection | ContentVersion, Observation reference, NormalizedData versions | Source Item/Version/Observation upsert | Native identity/locator ổn định; không dùng observation time |
| `CollectionRun` | Evidence & Collection | CollectionRunItem, checkpoint reference, coverage | Run state + item ledger + stage intents | Không success nếu còn coverage gap không được disposition |
| `ProcessingRun` | Durable Execution & Operations | ProcessingStage, AI metadata reference, output links | Stage result + provenance + audit/outbox | Mỗi output truy được input/policy/version |
| `Claim` | Intelligence & Verification | ClaimVersion, ClaimEvidence, Verification | Claim mutation + evidence relation + audit | Không tự nâng mức xác minh khi thiếu evidence/policy |
| `ProjectRecord` | Project Intelligence | ProjectAlias, ProjectLocation, ProjectParty, ProjectLink view, ConstructionStatusHistory, ProjectLegalMilestone, ProjectLegalApprovalState, status histories | Project identity/link/status command | Không self-merge, không cycle redirect, không xóa record cũ |
| `ProjectSourceLink` | Project Intelligence | Project–SourceItem mention link, role, evidence, resolution | SourceItem link command + audit | Không phụ thuộc Event/Claim; không che Source Item mới |
| `ProjectResolutionProposal` | Project Intelligence | Candidate matches, feature evidence, decision | Proposal + review task + audit | Proposal không tự đổi canonical nếu policy chưa cho phép |
| `ApplicationRound` | Project Intelligence | Round status history, requirement reference links | Round lifecycle + audit | Round tách khỏi construction/legal status |
| `Event` | Event Intelligence | EventVersion, EventMembership | Event membership/version command | Gộp display không làm mất Source Item/update mới |
| `LegalDocument` | Legal Intelligence | LegalVersion, LegalClause, LegalRelation | Version/clause/effectiveness + audit | Văn bản gốc khác extraction/AI interpretation |
| `LegalImpact` | Legal Intelligence | Requirement Reference links, impact assessment | Impact + evidence + outbox | Không tạo yêu cầu hồ sơ chính thức từ diễn giải chưa review |
| `DocumentRequirementReference` | Legal Intelligence | Requirement scope/version/effective interval/evidence | Reference contract + impact + audit | Tồn tại độc lập trước Document Center; không chứa checklist cá nhân |
| `RequirementSet` | Document Center | RequirementItem, Form, Instruction reference | Requirement version + item change | Requirement source/effective state phải truy xuất được |
| `PersonalApplicationTracker` | Document Center | PersonalChecklistItem, note/status | Private tracker item update + audit | Không lộ dữ liệu cá nhân sang shared domain |
| `User` | Identity & Access | Role, Permission, UserRole | Account/authorization change + audit | Không lưu credential trong domain; identity lifecycle do context sở hữu |
| `Watchlist` | User & Notification | WatchlistTarget, AlertRule | Watch/unwatch + alert rule | Target type được giới hạn bằng bảng liên kết rõ |
| `Alert` | User & Notification | AlertOccurrence, NotificationDelivery | Alert dedup + delivery intent | Alert không tự tạo claim/canonical truth |
| `LogicalJob` | Durable Execution | Execution, Lease, stage intent reference | Claim/cancel/retry + audit/outbox | Retry cùng logical job giữ execution key |
| `CheckpointLedger` | Durable Execution | Item disposition, watermark | Cursor/watermark + item result | Không advance qua item thiếu disposition |
| `MergeOperation` | Operations / owning context | LinkOperation, relink task, operation decision | Operation state + per-link operation | Unmerge không restore snapshot phá dữ liệu mới |
| `ReviewTask` | Operations | ReviewDecision, evidence/subject references | Claim/assign/decide + audit/outbox | Trường hợp risk/uncertain không tự đóng |

### 3.2. Ownership rules

- Source Governance là nơi duy nhất thay đổi activation, policy, priority và qualification của Source.
- Evidence & Collection là nơi duy nhất tạo Observation và Raw Evidence metadata; không ghi trực tiếp canonical Project/Claim.
- Intelligence & Verification sở hữu Claim, Evidence relation và Verification; AI output chỉ là input cho policy gate.
- Project Intelligence sở hữu ProjectRecord và ProjectLink; Event/Legal/Document chỉ giữ liên kết explicit đến project/round.
- Event Intelligence sở hữu EventMembership nhưng không sở hữu Source Item hoặc Project identity.
- Legal Intelligence sở hữu văn bản, điều khoản, hiệu lực và `DocumentRequirementReference` v0.4.
- Document Center v0.5 consume Requirement Reference để tạo RequirementSet/Form/Instruction; không được là dependency bắt buộc của Legal v0.4.
- Durable Execution sở hữu trạng thái thực thi; không quyết định sự thật nghiệp vụ. `ProcessingRun` thuộc context này về execution/provenance, còn output nghiệp vụ thuộc context chuyên môn.
- Identity & Access sở hữu `User`, role và permission; context khác chỉ tham chiếu `user_id`.
- Audit Log là append-only cross-cutting record; actor/job/policy bắt buộc cho mutation quan trọng.

## 4. Mô hình domain theo bounded context

### 4.1. Source Governance

**Source** là aggregate root đại diện cho một chủ thể/kênh nguồn, ví dụ website Sở Xây dựng, Fanpage được cấp quyền hoặc kênh manual. `SourceEntryPoint` là child entity vì một source có homepage, listing, detail pattern, attachment pattern hoặc API endpoint khác nhau.

- `SourcePolicyVersion` chứa access method, permission state, allowed host/scheme/field, rate/depth/size/budget, retention class, priority và reliability assessment.
- `SourceQualification` là một lần đánh giá source/discovery candidate, có evidence, access check, terms check, actor/job và decision.
- Priority và reliability là hai value độc lập; reliability phụ thuộc issuer/authority/formality/evidence, không chỉ nền tảng.
- Qualification `approved` không đồng nghĩa nội dung source là chính thức cho mọi claim.

**Invariant:** source chỉ active khi có policy version đang hiệu lực và qualification decision phù hợp; pause không xóa source item/history.

### 4.2. Evidence & Collection

`RawEvidence` là metadata/bằng chứng của payload hoặc file đã nhận; blob có thể hết retention nhưng metadata provenance vẫn giữ. `SourceItem` là bản ghi logic của nội dung trên source. `ContentVersion` là phiên bản nội dung theo hash. `Observation` là lần hệ thống quan sát/thu thập, có thể không tạo ContentVersion.

- Native ID được ưu tiên cho Source Item Identity; fallback là canonical locator theo source policy.
- Observation có thể ở trạng thái `fetch_failed`, `permission_lost`, `unavailable_or_deleted`, `security_blocked` mà không có Source Item hoặc Content Version.
- CollectionRun giữ coverage, checkpoint và item disposition; ProcessingRun xử lý downstream độc lập.
- `NormalizedData` là projection versioned từ parsed representation, không ghi đè RawEvidence.

### 4.3. Intelligence & Verification

`AIOutput` là output có schema, provider/model/policy metadata, prompt-injection guard result và input references. `EvidenceSpan` trỏ đến RawEvidence/ContentVersion/NormalizedData với location cụ thể: byte/character offset, HTML selector, PDF page/bounding box hoặc media timestamp khi có.

`Claim` là phát biểu có subject/predicate/value type rõ. Không lưu claim dưới dạng một JSON không schema. `ClaimEvidence` là quan hệ explicit mang loại `supporting`, `conflicting`, `contextual` hoặc `insufficient`; `Verification` lưu state, rule, actor/job, reason và thời điểm.

**Invariant:** AIOutput không tự tạo Evidence, Claim official hoặc Project canonical; Claim chỉ đổi verification state qua Verification policy/authorized decision.

### 4.4. Project Intelligence

#### Quyết định Candidate/Canonical

Chọn **một aggregate root `ProjectRecord` ổn định** thay vì hai identity aggregate độc lập. `ProjectRecord.identity_state` biểu diễn `candidate`, `pending_resolution`, `canonical`, `redirected`, `archived`; lifecycle và official verification là các chiều khác. Candidate trở thành Canonical bằng state transition giữ nguyên `project_record_id`, giúp toàn bộ Source Item/Claim/Event/Legal/Document link không phải đổi khóa.

Khi merge A vào B:

- A vẫn tồn tại với state `redirected` và link versioned `A --merged_into--> B`.
- B không được mặc định là official; `Verification` của các claim/project vẫn độc lập.
- B merge vào C tạo link B→C; resolver phải đi theo canonical root cuối cùng và phát hiện cycle.
- Nếu unmerge, link graph được tính lại theo LinkOperation; không xóa A/B/C hoặc khôi phục snapshot một cách phá hủy.

`ProjectAlias`, `ProjectLocation` và `ProjectParty` là child entities versioned để biểu diễn nhiều tên, địa chỉ lịch sử, chủ đầu tư, nhà phát triển, cơ quan hoặc bên liên quan.

#### ProjectSourceLink

`ProjectSourceLink` là quan hệ explicit, many-to-many và versioned giữa `SourceItem` và `ProjectRecord`. Đây là quan hệ project-centric độc lập với Event và Claim:

- một SourceItem có thể đề cập nhiều ProjectRecord;
- một ProjectRecord có thể có nhiều SourceItem từ nhiều nguồn;
- mỗi link có `mention_role` (primary, secondary, context, quoted, conflicting, unknown), `link_state`, `evidence_span_id?`, `verification_id?`, `resolution_proposal_id?`, valid interval và display policy;
- link được tạo/sửa/đảo bằng `ProjectSourceLinkOperation`, không dùng `ProjectLink` giữa hai ProjectRecord;
- historical relink khi candidate được canonical hóa hoặc sau merge chỉ thay đổi link version/projection, không đổi SourceItem Identity;
- newsfeed suppression chỉ áp dụng ở display projection; SourceItem và link history vẫn drill-down được.

`ProjectLink` chỉ dành cho quan hệ giữa hai ProjectRecord như `merged_into`, `part_of`, `phase_of`, `building_of` hoặc `related_to`. Hai loại link có aggregate, invariant và operation history khác nhau.

Typed link operation phải đảo hoặc phân loại lại đúng loại liên kết: `ProjectSourceLink`, `ClaimSubject`, `EventMembership`, `ApplicationRoundSourceLink`, `LegalImpact` và `Project/RoundRequirementReference`. Unmerge chỉ đổi trạng thái/hiệu lực link và tạo operation history; không xóa liên kết phát sinh sau merge. Projection và timeline được rebuild từ link history, correction và conflict review.

#### Canonical project read projection

Claim có provenance là nguồn dữ liệu sự thật; `ProjectProfileProjection` và `ProjectPriceProjection` là read projection được chọn từ các Claim/Verification theo policy, không phải nơi tạo bằng chứng. Profile projection có thể biểu diễn tên hiển thị, mã dự án, quy mô, số căn, diện tích, mốc cập nhật và các giá trị hiện hành. Price projection có nhiều dòng theo `price_type` (`sale`, `rent`, `rent_to_own`), đơn vị tính, tiền tệ và khoảng hiệu lực. Giá trị mâu thuẫn vẫn tồn tại dưới Claim; projection chỉ chọn giá trị được policy cho phép và phải trỏ về claim/version đã chọn.

Điều kiện, đối tượng áp dụng và yêu cầu hồ sơ thuộc ApplicationRound/RequirementSet/RequirementReference, không bị nhồi vào một JSON hoặc một enum của ProjectRecord.

Nhóm dữ liệu nghiệp vụ tối thiểu của ProjectRecord/read projection gồm: tên và mã qua Alias/Claim; chủ đầu tư qua Developer/ProjectParty; địa điểm qua Location/ProjectLocation; quy mô `area_sqm`, số căn `unit_count`/`apartment_count`; giá `sale`, `rent`, `rent_to_own` với `amount`, `currency_code`, `price_unit`, khoảng hiệu lực; mốc xây dựng qua ConstructionStatusHistory; mốc và trạng thái pháp lý qua ProjectLegalMilestone/ApprovalState; đợt tiếp nhận qua ApplicationRound/StatusHistory với thời hạn; điều kiện, đối tượng và giấy tờ qua RequirementReference/RequirementSet. Mỗi giá trị canonical đều là projection có pointer tới ClaimVersion/Verification, không thay thế Claim có provenance.

`ConstructionStatusHistory` là append-only fact history với valid interval, source-recorded time, correction/supersedes link và verification; `ConstructionStatusProjection` chỉ là trạng thái hiện hành. Correction, reopening, suspension và missing intermediate history không xóa mốc cũ.

`ApplicationRound` có `ApplicationRoundStatusHistory` riêng. Extension, reopening, correction, cancellation và late historical ingestion tạo status revision/operation mới; không sửa âm thầm `open_at`/`close_at` hoặc suy ra round closed chỉ vì source tạm thời không truy cập được.

#### Phạm vi project/part/building/round

`ProjectRecord` có `record_scope`: `project`, `subproject`, `phase`, `building`, `block`, `site` hoặc `unknown`. Quan hệ `ProjectLink.link_type` biểu diễn `part_of`, `phase_of`, `building_of`, `related_to` và `merged_into`; ApplicationRound luôn tham chiếu đúng project scope áp dụng, không gắn mơ hồ vào tên bài viết.

Một SourceItem có thể đề cập nhiều ProjectRecord và Event. Quan hệ tới ProjectRecord đi qua `ProjectSourceLink`; quan hệ tới Event đi qua EventMembership. Mỗi liên kết phải có `mention_role`, EvidenceSpan hoặc lý do review; không ép một SourceItem chỉ có một project.

### 4.5. Event Intelligence

`Event` là aggregate độc lập có project scope, `EventVersion` và `EventMembership`. Membership versioned cho phép một SourceItem thuộc event này ở một thời điểm và được tách/điều chỉnh sau đó. Event identity dựa trên project/event type/occurrence window/location/claim cluster, không chỉ publication time.

Event merge/unmerge dùng `MergeOperation`/`LinkOperation`; newsfeed chỉ deduplicate ở projection, không xóa Observation hoặc Source Item.

### 4.6. Legal Intelligence

- `LegalDocument` là identity của văn bản; `LegalVersion` là phiên bản phát hành/sửa đổi; `LegalClause` là đơn vị điều khoản trong một version.
- `LegalRelation` biểu diễn `amends`, `supplements`, `replaces`, `annuls`, `implements` hoặc `references`, có Evidence và effective state.
- `ProjectLegalMilestone` là các mốc pháp lý/approval cụ thể của từng ProjectRecord, có loại milestone, applicability, occurred/effective interval, Evidence và Verification. Một project có thể có nhiều milestone, không mặc định theo một tuyến tính chung.
- `ProjectLegalApprovalState` là lịch sử trạng thái tổng hợp ở cấp project/approval scope, dùng cho read/query; nó không thay thế milestone, Claim/Verification hoặc LegalDocument effectiveness.
- `LegalImpact` liên kết thay đổi điều khoản với ProjectRecord, ApplicationRound và `DocumentRequirementReference`.
- `DocumentRequirementReference` ở v0.4 là contract versioned gồm requirement code/state, subject scope, legal clause, effective interval, evidence và interpretation state. Ở v0.3, `WatchLegalDocument` chỉ giữ `legal_subject_key`/SourceItem hoặc rule đã qualify; `legal_document_id` là delayed constraint tới v0.4. Requirement Reference không phải checklist cá nhân và không phụ thuộc Document Center.

Văn bản gốc, extraction, AI interpretation và verified conclusion là bốn lớp khác nhau; chỉ lớp phù hợp policy mới được dùng tạo cảnh báo hồ sơ.

`ProjectLegalApprovalState`, `Claim/Project Verification State` và `LegalDocument.effectiveness_state` là ba chiều khác nhau. Không suy ra project legal state chỉ vì một văn bản effective hoặc source không truy cập được.

`ProjectLegalMilestone` và `ProjectLegalApprovalState` bắt đầu ở v0.2 để đáp ứng FR-022, sử dụng Claim, EvidenceSpan và Verification của v0.2. V0.2 chưa cần `LegalDocument`/`LegalClause`; các liên kết legal-document/clause và Legal Intelligence đầy đủ chỉ materialize từ v0.4 qua delayed subject key, không tạo dependency ngược.

### 4.7. Document Center

`RequirementSet` là bộ yêu cầu versioned theo subject scope, project/round và effective interval. `RequirementItem` là item typed như document, form, declaration, eligibility evidence hoặc note; không dùng EAV tổng quát. `Form` và `Instruction` có version, source/evidence và applicability.

`PersonalApplicationTracker` là aggregate của một User, có `PersonalChecklistItem` chứa trạng thái/ghi chú cá nhân. Shared RequirementSet/LegalImpact không được cập nhật từ checklist cá nhân. MVP chỉ lưu metadata trạng thái/ghi chú, không mặc định lưu file scan.

### 4.8. User & Notification

- `User`, `Role`, `Permission`, `RolePermission` tạo identity/access; authorization không phải business verification.
- `Watchlist` tham chiếu các bảng target được phép bằng các bảng liên kết explicit (`watch_project`, `watch_event`, `watch_legal_document`, `watch_region`, `watch_search_condition`) thay vì một foreign key polymorphic không ràng buộc; target legal ở v0.3 có thể là subject key chưa materialize LegalDocument.
- `Alert` là sự kiện cần thông báo, deduplicate bằng rule/project/event/change key; `NotificationDelivery` là attempt của từng kênh.
- Alert/Notification có thể pending/failed mà không rollback canonical state.

### 4.9. Durable Execution & Operations

`LogicalJob` đại diện yêu cầu nghiệp vụ ổn định; `Execution` là attempt; `LeaseScope` sở hữu resource scope và fencing counter monotonic; `ExecutionLease` là lịch sử ownership kèm token; `StageTransition` là logical stage execution ổn định và `StageTransitionHistory` lưu mọi state transition; `OutboxIntent` là durable event/job intent; `ConsumerReceipt` ghi idempotent delivery; `CheckpointLedger` lưu item disposition và watermarks; `DLQEntry` và `ReconciliationItem` giữ lỗi cần xử lý.

`ExternalCallAttempt` là technical entity thuộc execution, ghi từng lần gọi source/API/AI/OCR/notification với provider request key, timeout, response state (`succeeded`, `failed`, `timeout`, `uncertain_delivery`, `cancelled`) và cost. Nó không biến external call thành exactly-once; retry tạo attempt mới nhưng giữ logical execution key.

Stable key:

```text
execution_key = logical_job_id + stage_name + source_item_identity
                + content_version_identity? + policy_version
```

Retry cùng logical job giữ execution key; collection/observation mới có Observation Identity mới. At-least-once delivery yêu cầu consumer idempotent. Domain mutation + audit + outbox intent cùng Structured Storage transaction khi cùng boundary; không có exactly-once với external API/AI/notification.

Một `LeaseScope` duy nhất bảo vệ cùng `resource_scope_key` dù các Logical Job khác nhau cùng thao tác checkpoint/project aggregate. Claim/renew/release và protected mutation phải kiểm tra current owner + fencing token trong cùng transaction; tạo Execution mới không reset token. Outbox có `ordering_scope`/sequence và consumer có `ConsumerReceipt` unique theo consumer+intent/message key.

### 4.10. Review và Audit

`ReviewTask` có loại task, risk class, subject links được kiểm soát, evidence, assignee, decision và SLA/priority, bắt đầu từ v0.2. V0.1 dùng DLQ/Reconciliation cho exception kỹ thuật và không giả định đã có ReviewDecision. `AuditLog` append-only ghi actor/user/job, operation, before/after reference, reason, policy version, correlation ID và thời điểm.

#### Query project-centric

- Timeline: ProjectRecord → ProjectSourceLink/EventMembership/status histories → Evidence/Claim/Verification; sắp xếp theo occurrence/effective/published/observed và giữ cả correction.
- Newsfeed mặc định: chỉ suppress SourceItem đã gắn vào project/event ở display projection; update mới có giá trị phải xuất hiện thành Event/Project update, không bị ẩn vì đã linked.
- Source drill-down: ProjectSourceLink → SourceItem → Observation → ContentVersion/NormalizedData → RawEvidence/EvidenceSpan, kèm access/purge state.
- Historical relink: LinkOperation typed → SourceItem/Claim/Event/Round/LegalImpact/Requirement link history; unmerge/rebuild không phá post-merge data.

Review task không tự thành công khi hết hạn; có thể chuyển `expired`/`escalated` và giữ subject ở trạng thái chưa xác minh hoặc pending.

## 5. Domain events và integration contract

Domain event bắt buộc có `event_id`, `event_type`, `schema_version`, `aggregate_id`, `aggregate_version`, `occurred_at`, `producer_context`, `processing_run_id` và provenance pointer. Ví dụ:

- `SourceQualified`, `SourceActivated`, `SourcePaused`;
- `ObservationRecorded`, `ContentVersionDetected`, `SourceItemUnavailable`;
- `CollectionRunCompleted`, `StageReady`, `ProcessingStageFailed`;
- `CandidateProjectCreated`, `ProjectPromoted`, `ProjectLinkChanged`;
- `ClaimCreated`, `ClaimConflictDetected`, `VerificationChanged`;
- `EventMembershipChanged`, `EventVersionCreated`;
- `LegalVersionDetected`, `LegalImpactDetected`, `RequirementReferenceChanged`;
- `AlertCreated`, `NotificationDeliveryChanged`;
- `MergeOperationStarted`, `LinkOperationChanged`, `ProjectionRebuildRequested`.

Event delivery at-least-once; consumer phải lưu idempotency result theo event/command key. Event không thay thế audit log và không được dùng để bypass AuthZ/policy.

## 6. Invariant quan trọng

### Identity và provenance

- Source Item Identity không chứa observation timestamp.
- Observation có thể không có SourceItem/ContentVersion khi fetch thất bại hoặc identity chưa xác định.
- Observation vẫn bắt buộc có `source_id`, `entry_point_id`, locator snapshot, CollectionRun/Execution reference và access/failure state; thiếu SourceItem/RawEvidence không làm mất khả năng truy vết attempt.
- Liên kết Observation→ContentVersion sau parse được ghi qua versioned `ObservationContentLink`/audit; không sửa lịch sử Observation hoặc biến retry thành observation mới.
- Content A→B→A tái sử dụng ContentVersion của A nhưng tạo Observation mới.
- URL đổi nhưng native ID giữ nguyên thì giữ SourceItem; URL là locator versioned.
- Raw hash khác nhưng normalized content tương đương không tự merge SourceItem; chỉ tạo near-duplicate candidate và giữ hai Observation/RawEvidence.
- Parser/model/policy mới tạo ProcessingRun/NormalizedData/AIOutput representation/version mới, không đổi ContentVersion Identity hoặc sửa output cũ.
- Fetch thất bại trước khi resolve identity vẫn có Observation/Run/locator state; không tạo UUID giả cho SourceItem.
- Retention purge raw không được làm mất provenance tối thiểu: source, native/locator identity, content hash, observed time, processor/policy, evidence location availability state.
- EvidenceSpan chỉ hợp lệ nếu RawEvidence/ContentVersion/NormalizedData nằm trong cùng Source→EntryPoint→Observation/ContentVersion chain; ClaimEvidence bị từ chối nếu project subject không có ProjectSourceLink phù hợp hoặc review exception có căn cứ.

### Claim value và provenance

`Claim` là identity của predicate/scope; `ClaimVersion` là giá trị và validity cụ thể. Mỗi version có typed value, scope, valid interval, source reliability/authority snapshot, Evidence relation và Verification history. Nhiều ClaimVersion conflicting được giữ đồng thời; canonical read projection chỉ chọn version theo policy và luôn trỏ về version đã chọn.

### Project và link graph

- Không self-merge; không được tạo cycle trong `merged_into`/canonical redirect.
- ProjectRecord cũ không bị hard-delete vì merge.
- Official verification là state của Claim/Verification, không phải hệ quả của canonical promotion.
- Merge/unmerge/correction cạnh tranh phải dùng expected version/fencing; stale command bị từ chối.
- Historical relink resumable theo từng link; lỗi một link không đánh dấu operation hoàn tất.
- Post-merge SourceItem/Claim/Event/Document không bị xóa khi unmerge; link không chắc chắn chuyển review.

### Durable execution

- Không advance collection checkpoint nếu item chưa có durable disposition và stage intent.
- AI stage chỉ ready khi parser/normalization input condition thỏa; không chạy trên raw chưa được policy cho phép.
- Worker mất lease không được ghi checkpoint, canonical state, audit side effect hoặc stage transition.
- Retry cùng execution key là idempotent; external API attempt có status/timeout/uncertain riêng.
- Outbox intent và audit không được mất nếu domain mutation đã commit.

## 7. Retention, classification và quyền truy cập

| Nhóm dữ liệu | Classification mặc định | Quyền chính | Retention định hướng |
|---|---|---|---|
| Source registry/policy | Internal | Developer/Admin | Giữ theo vòng đời source và audit |
| Raw public evidence | Restricted/Internal | Worker, authorized reviewer, user theo policy | Theo retention class; purge có audit |
| Source item/claim/project/event | Internal/Public projection tùy field | Người dùng theo visibility; reviewer write | Giữ lịch sử, correction không xóa |
| AI output/processing metadata | Internal | Developer/reviewer, downstream policy | Giữ theo run/model policy |
| Legal/document shared | Internal/Restricted | Người dùng theo quyền | Theo version/effective/retention policy |
| Personal tracker/notes | Personal | Chủ User và authorized support tối thiểu | User/lifecycle policy; không dùng cho public projection |
| Credentials/secrets | Secret | Runtime component cụ thể | Không lưu trong repository/raw/log |

Raw immutable không có nghĩa vĩnh viễn. Retention/deletion/legal hold là policy riêng; purge tạo audit và trạng thái `content_purged` để provenance không giả vờ còn nội dung.

## 8. Phân kỳ theo MVP

| Phiên bản | Domain cần triển khai | Chưa cần triển khai đầy đủ |
|---|---|---|
| v0.1 | Source, EntryPoint, Policy, Qualification; RawEvidence metadata; SourceItem/Observation/raw hash; CollectionRun; ProcessingRun tối thiểu; NormalizedData common fields; LogicalJob/Execution/Lease/StageTransition/Outbox/Checkpoint/DLQ/Reconciliation; User/Auth tối thiểu; Audit/backup metadata | Candidate/Canonical resolution, ProjectSourceLink, Event, Claim verification, ReviewTask/ReviewDecision, Legal, shared Document Center, rich alerts |
| v0.2 | AIOutput/metadata/EvidenceSpan; Claim/Evidence/Verification; ProjectRecord/alias/location/party; ResolutionProposal/ProjectLink; Event/EventMembership/Version; ConstructionStatus; ProjectLegalMilestone/ProjectLegalApprovalState bằng Claim/Evidence/Verification; status tracks; merge/unmerge/relink; project-centric query | LegalDocument/LegalClause/LegalImpact đầy đủ, legal clause diff, full Document Center, external notification channels |
| v0.3 | Source Discovery activation, source health/change signal, Watchlist, Alert, NotificationDelivery; watch legal subject contract không FK cứng LegalDocument | Legal impact và checklist materialization |
| v0.4 | LegalDocument/Version/Clause/Relation/Impact; materialize delayed LegalDocument/LegalClause links từ v0.2; DocumentRequirementReference; Application Round impact contract | Full RequirementSet/Form/Instruction/checklist UI |
| v0.5 | RequirementSet/Item, Form, Instruction, PersonalApplicationTracker/Checklist | Production hardening tổng thể |
| v1.0 | Cross-context hardening, retention/deletion policy đầy đủ, export, recovery/observability/SLO theo phê duyệt | Không có thêm domain bắt buộc ngoài quyết định đã phê duyệt |

## 9. Quyết định còn mở

- Database engine, ORM và physical partition/index strategy.
- Cách lưu raw blob và cơ chế backup ngoài máy chủ.
- Cách biểu diễn full-text/search projection và có cần vector search hay không.
- Exact rule để promotion/merge tự động theo risk; không tự đặt confidence threshold.
- Quyền và retention của raw/media/PDF, đặc biệt nội dung Facebook.
- Phạm vi địa lý và taxonomy loại Project/Party/Location ở mức toàn quốc.
- Cấu hình authentication/identity provider và public visibility của candidate project.

Tài liệu này không tạo physical SQL schema, migration hoặc source code.
