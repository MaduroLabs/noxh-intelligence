# LOGICAL DATABASE DESIGN — NOXH Intelligence

**Phiên bản:** 0.2
**Trạng thái:** Domain Baseline — Reviewed & Accepted
**Căn cứ:** `DOMAIN_MODEL.md`, Architecture Baseline, Product/MVP/Research Baseline
**Ràng buộc:** Không phụ thuộc database engine; không phải SQL schema/migration; chưa chốt ORM, partitioning vật lý hoặc nhà cung cấp.

## 1. Nguyên tắc thiết kế

- Logical table là đơn vị lưu trữ/transaction, không đồng nghĩa với bounded context hay deployment unit.
- Bảng nghiệp vụ có primary key ổn định dạng `id` logic; business identity được ghi riêng và có unique constraint phù hợp.
- Foreign key cho quan hệ được biết trước; không dùng một `subject_type + subject_id` generic cho mọi liên kết nghiệp vụ.
- JSON/object chỉ dùng cho payload adapter giới hạn, policy snapshot hoặc metadata không ảnh hưởng canonical integrity; không dùng EAV/generic JSON cho Project, Claim, Legal hoặc Requirement.
- Raw payload/file được lưu qua `raw_artifact_ref`; Structured Storage chỉ lưu metadata, hash, lifecycle và provenance.
- Domain mutation, audit và Outbox Intent trong cùng boundary phải atomic. Giao hàng downstream at-least-once và consumer idempotent.
- Versioning là append-only hoặc effective-dated ở các bảng yêu cầu lịch sử; correction/merge/unmerge không hard-delete entity cũ.
- Timestamp luôn có timezone; phân biệt `occurred_at`, `published_at`, `effective_from`, `observed_at`, `created_at`, `updated_at`.
- Unknown/missing/conflicting không dùng `0`, chuỗi rỗng hoặc giá trị mặc định gây hiểu nhầm.

## 2. Quy ước kiểu dữ liệu logic

| Kiểu | Ý nghĩa |
|---|---|
| `uuid` | Định danh ngẫu nhiên/ổn định của record, không phụ thuộc engine |
| `string(n)` | Chuỗi giới hạn độ dài khi có constraint nghiệp vụ |
| `text` | Nội dung dài, có thể Unicode tiếng Việt |
| `enum` | Tập giá trị được kiểm soát trong domain; version/migration khi mở rộng |
| `boolean` | Có/không; không dùng cho trạng thái nhiều chiều |
| `integer` / `decimal(p,s)` | Số đếm hoặc số thập phân; diện tích/tiền phải có đơn vị |
| `money` | `amount decimal` + `currency_code`; không lưu tiền dưới dạng string |
| `timestamp_tz` | Mốc thời gian kèm timezone/UTC normalization |
| `date` | Ngày lịch không cần giờ |
| `url` | URL đã validate scheme/host theo source policy |
| `hash` | Digest có algorithm và canonicalization version |
| `json_object_limited` | Object có schema/context cụ thể, không được chứa toàn bộ domain |
| `file_ref` | Pointer tới raw/object storage, không phải secret hoặc signed URL vĩnh viễn |
| `geo_point` | Latitude/longitude decimal hoặc representation tương đương, có coordinate reference |

## 3. Khóa và common columns

Các bảng versioned/audit cần common columns sau khi phù hợp:

| Field | Kiểu | Null | Quy tắc |
|---|---|---|---|
| `id` | uuid | No | PK, immutable |
| `created_at` | timestamp_tz | No | Thời điểm record được tạo |
| `updated_at` | timestamp_tz | No nếu mutable | Chỉ đổi khi version/state đổi |
| `created_by` | uuid/string | Có | User hoặc job actor; system actor có code riêng |
| `record_version` | integer | No nếu aggregate | Optimistic concurrency, tăng đơn điệu |
| `status` | enum | No nếu lifecycle | Không dùng chung cho mọi chiều nghiệp vụ |
| `retention_class` | enum | Có | Chính sách giữ/xóa; không mặc định vĩnh viễn |
| `purged_at` | timestamp_tz | Có | Raw content purge; metadata provenance vẫn có thể còn |

Business key không dùng thời điểm quan sát. `content_hash` phải đi kèm `hash_algorithm` và `canonicalization_version`.

## 4. ERD tổng quan

```mermaid
erDiagram
    SOURCE ||--o{ SOURCE_ENTRY_POINT : has
    SOURCE ||--o{ SOURCE_POLICY_VERSION : governed_by
    SOURCE ||--o{ SOURCE_QUALIFICATION : evaluated_by
    SOURCE_ENTRY_POINT ||--o{ COLLECTION_RUN : runs
    SOURCE_ITEM ||--o{ CONTENT_VERSION : has
    RAW_EVIDENCE o|--o{ OBSERVATION : may_support
    OBSERVATION }o--o| SOURCE_ITEM : may_identify
    CONTENT_VERSION o|--o{ OBSERVATION : may_identify
    SOURCE_ITEM ||--o{ PROJECT_SOURCE_LINK : mentioned_by
    PROJECT_RECORD ||--o{ PROJECT_SOURCE_LINK : has_source_mentions
    APPLICATION_ROUND ||--o{ APPLICATION_ROUND_SOURCE_LINK : has_source_mentions
    SOURCE_ITEM ||--o{ APPLICATION_ROUND_SOURCE_LINK : mentions_round
    CONTENT_VERSION ||--o{ NORMALIZED_DATA : parsed_to
    COLLECTION_RUN ||--o{ OBSERVATION : produces
    PROCESSING_RUN ||--o{ PROCESSING_STAGE : contains
    PROCESSING_STAGE ||--o{ AI_OUTPUT : produces
    AI_OUTPUT ||--o{ EVIDENCE_SPAN : grounds
    EVIDENCE_SPAN ||--o{ CLAIM_EVIDENCE : supports
    CLAIM ||--o{ CLAIM_PROJECT_SUBJECT : has_project_subject
    PROJECT_RECORD ||--o{ CLAIM_PROJECT_SUBJECT : is_subject_of
    PROJECT_RECORD ||--o{ PROJECT_ALIAS : named_as
    PROJECT_RECORD ||--o{ PROJECT_LOCATION : located_at
    PROJECT_RECORD ||--o{ PROJECT_PARTY : involves
    PROJECT_RECORD ||--o{ PROJECT_LINK : linked
    PROJECT_RECORD ||--o{ PROJECT_PROFILE_PROJECTION : projects
    PROJECT_PROFILE_PROJECTION ||--o{ PROJECT_PROFILE_PROJECTION_CLAIM : grounded_by
    CLAIM_VERSION ||--o{ PROJECT_PROFILE_PROJECTION_CLAIM : selected_for
    PROJECT_RECORD ||--o{ PROJECT_PRICE_PROJECTION : prices
    PROJECT_RECORD ||--o{ APPLICATION_ROUND : opens
    PROJECT_RECORD ||--o{ EVENT : contains
    EVENT ||--o{ EVENT_MEMBERSHIP : cited_by
    SOURCE_ITEM ||--o{ EVENT_MEMBERSHIP : participates
    CLAIM ||--o{ CLAIM_VERSION : versions
    CLAIM_VERSION ||--o{ CLAIM_EVIDENCE : has
    LEGAL_DOCUMENT ||--o{ LEGAL_VERSION : versions
    LEGAL_VERSION ||--o{ LEGAL_CLAUSE : contains
    LEGAL_VERSION ||--o{ LEGAL_IMPACT : creates
    PROJECT_RECORD ||--o{ LEGAL_IMPACT : affected_by
    APPLICATION_ROUND ||--o{ LEGAL_IMPACT : affected_by
    DOCUMENT_REQUIREMENT_REFERENCE ||--o{ LEGAL_IMPACT : affected_by
    REQUIREMENT_SET ||--o{ REQUIREMENT_ITEM : contains
    APPLICATION_ROUND ||--o{ REQUIREMENT_SET : uses
    USER ||--o{ PERSONAL_APPLICATION_TRACKER : owns
    PERSONAL_APPLICATION_TRACKER ||--o{ PERSONAL_CHECKLIST_ITEM : contains
    USER ||--o{ WATCHLIST : owns
    WATCHLIST ||--o{ ALERT : creates
    ALERT ||--o{ NOTIFICATION_DELIVERY : delivers
    LOGICAL_JOB ||--o{ EXECUTION : attempts
    EXECUTION ||--o{ EXECUTION_LEASE : has_lease_history
    LEASE_SCOPE ||--o{ EXECUTION_LEASE : grants
    LOGICAL_JOB ||--o{ STAGE_TRANSITION : creates
    STAGE_TRANSITION ||--o{ OUTBOX_INTENT : emits
    SOURCE_ENTRY_POINT ||--o{ CHECKPOINT_LEDGER : scopes
```

## 5. ERD theo bounded context

### 5.1 Source Governance và Evidence/Collection

```mermaid
erDiagram
    SOURCE ||--o{ SOURCE_ENTRY_POINT : exposes
    SOURCE ||--o{ SOURCE_POLICY_VERSION : has
    SOURCE ||--o{ SOURCE_QUALIFICATION : receives
    SOURCE_ENTRY_POINT ||--o{ COLLECTION_RUN : starts
    COLLECTION_RUN ||--o{ OBSERVATION : records
    RAW_EVIDENCE o|--o{ OBSERVATION : may_payload
    SOURCE_ITEM ||--o{ CONTENT_VERSION : changes
    OBSERVATION }o--o| SOURCE_ITEM : may_identify
    CONTENT_VERSION o|--o{ OBSERVATION : may_identify
    PROJECT_RECORD ||--o{ PROJECT_SOURCE_LINK : mentioned
    SOURCE_ITEM ||--o{ PROJECT_SOURCE_LINK : linked
    APPLICATION_ROUND ||--o{ APPLICATION_ROUND_SOURCE_LINK : mentioned
    SOURCE_ITEM ||--o{ APPLICATION_ROUND_SOURCE_LINK : linked
    CONTENT_VERSION ||--o{ NORMALIZED_DATA : normalized
    CONTENT_VERSION ||--o{ EVIDENCE_SPAN : anchors
```

### 5.2 Intelligence, Project và Event

```mermaid
erDiagram
    PROCESSING_RUN ||--o{ PROCESSING_STAGE : has
    PROCESSING_STAGE ||--o{ AI_OUTPUT : produces
    AI_OUTPUT ||--o{ EVIDENCE_SPAN : grounds
    PROJECT_RECORD ||--o{ PROJECT_ALIAS : uses
    PROJECT_RECORD ||--o{ PROJECT_LOCATION : has
    PROJECT_RECORD ||--o{ PROJECT_PARTY : relates
    PROJECT_RECORD ||--o{ PROJECT_LINK : connects
    PROJECT_RECORD ||--o{ PROJECT_SOURCE_LINK : has_source_links
    SOURCE_ITEM ||--o{ PROJECT_SOURCE_LINK : mentions_project
    PROJECT_RECORD ||--o{ PROJECT_RESOLUTION_PROPOSAL : candidate_for
    PROJECT_RECORD ||--o{ CLAIM_PROJECT_SUBJECT : subject_of
    CLAIM ||--o{ CLAIM_PROJECT_SUBJECT : concerns
    CLAIM_VERSION ||--o{ VERIFICATION : receives
    CLAIM_VERSION ||--o{ CLAIM_EVIDENCE : supported_by
    PROJECT_RECORD ||--o{ EVENT : scope
    EVENT ||--o{ EVENT_VERSION : changes
    EVENT ||--o{ EVENT_MEMBERSHIP : contains
    SOURCE_ITEM ||--o{ EVENT_MEMBERSHIP : member
```

### 5.3 Legal và Document Center

```mermaid
erDiagram
    LEGAL_DOCUMENT ||--o{ LEGAL_VERSION : publishes
    LEGAL_VERSION ||--o{ LEGAL_CLAUSE : contains
    LEGAL_VERSION ||--o{ LEGAL_RELATION : relates
    LEGAL_CLAUSE ||--o{ LEGAL_IMPACT : impacts
    DOCUMENT_REQUIREMENT_REFERENCE ||--o{ LEGAL_IMPACT : referenced
    APPLICATION_ROUND ||--o{ REQUIREMENT_SET : applies
    REQUIREMENT_SET ||--o{ REQUIREMENT_ITEM : contains
    REQUIREMENT_ITEM ||--o{ FORM : evidenced_by
    REQUIREMENT_ITEM ||--o{ INSTRUCTION : explained_by
    USER ||--o{ PERSONAL_APPLICATION_TRACKER : owns
    PERSONAL_APPLICATION_TRACKER ||--o{ PERSONAL_CHECKLIST_ITEM : tracks
```

### 5.4 Durable Execution, Review và Notification

```mermaid
erDiagram
    LOGICAL_JOB ||--o{ EXECUTION : attempts
    EXECUTION ||--o{ EXECUTION_LEASE : lease_history
    LEASE_SCOPE ||--o{ EXECUTION_LEASE : protects
    LOGICAL_JOB ||--o{ STAGE_TRANSITION : moves
    STAGE_TRANSITION ||--o{ OUTBOX_INTENT : emits
    SOURCE_ENTRY_POINT ||--o{ CHECKPOINT_LEDGER : covers
    LOGICAL_JOB ||--o{ DLQ_ENTRY : dead_letters
    LOGICAL_JOB ||--o{ RECONCILIATION_ITEM : reconciles
    REVIEW_TASK ||--o{ REVIEW_DECISION : decides
    MERGE_OPERATION ||--o{ LINK_OPERATION : changes
    ALERT ||--o{ ALERT_OCCURRENCE : groups
    ALERT ||--o{ NOTIFICATION_DELIVERY : attempts
```

## 6. Logical table catalog và constraints

Các bảng dưới đây là schema logic. `MVP` chỉ phiên bản đầu tiên bảng/boundary thực sự cần; bảng target có thể chỉ là projection hoặc contract ở phiên bản sau.

### 6.1 Source Governance

| Bảng logic | Sở hữu/trách nhiệm | PK và business identity | Trường chính / kiểu logic | FK, cardinality, constraint | Version/lifecycle/retention | Query/index logic | MVP |
|---|---|---|---|---|---|---|---|
| `source` | Source Governance; registry chủ thể nguồn | `source_id`; `source_code` unique | `name string`, `source_type enum`, `issuer_name`, `authority_level`, `reliability_class`, `collection_priority`, `lifecycle_state` | `source_code` unique; priority/reliability độc lập | State active/paused/retired; policy retention | unique source_code; type/state/priority | v0.1 |
| `source_entry_point` | Entry URL/API/listing/detail/attachment | `entry_point_id`; source + canonical locator | `entry_type enum`, `locator url`, `native_locator`, `parent_entry_point_id?`, `capability_flags`, `crawl_scope` | FK source; self-parent optional; unique source+locator | Version locator/policy; pause độc lập | source+type+state; unique source+locator | v0.1 |
| `source_policy_version` | Access, terms, budget, retention | `policy_version_id`; source+version_no | `access_method`, `permission_state`, `allowed_hosts`, `rate_limit`, `max_bytes`, `max_depth`, `budget`, `effective_from/to` | FK source; chỉ một current policy cho thời điểm | Append-only effective dated | source+effective; active policy | v0.1 |
| `source_qualification` | Kết quả qualify/discovery | `qualification_id`; source/entry + attempt | `decision enum`, `access_state`, `terms_state`, `reviewed_by`, `reviewed_at`, `reason` | FK source, entry optional; decision cần actor/policy | Append-only; retention theo audit | source/state/reviewed_at | v0.1 |
| `source_qualification_source_item` | Qualification evidence từ Source Item | `qualification_id` + `source_item_id` | `qualification_id`, `source_item_id`, `evidence_span_id?` | Explicit source/item FK; `evidence_span_id` nullable/delayed FK tới v0.2; unique qualification+item | Append-only | qualification/source item | v0.1 |

### 6.2 Evidence và Collection

| Bảng logic | Sở hữu/trách nhiệm | PK và business identity | Trường chính / kiểu logic | FK, cardinality, constraint | Version/lifecycle/retention | Query/index logic | MVP |
|---|---|---|---|---|---|---|---|
| `raw_evidence` | Raw metadata và artifact pointer | `raw_evidence_id`; artifact digest + observation attempt | `artifact_ref file_ref`, `raw_hash hash`, `hash_algorithm`, `media_type`, `byte_size`, `storage_state`, `retention_class`, `purged_at?` | digest không tự làm Source Item identity; blob availability có thể missing | Immutable metadata; `stored/quarantined/purged/unavailable` | raw_hash; storage_state; retention_due | v0.1 |
| `source_item` | Logical content trên source | `source_item_id`; source + native ID hoặc provisional locator key | `source_id`, `native_item_id?`, `identity_kind`, `canonical_locator?`, `item_type`, `issuer_ref?`, `lifecycle_state` | unique source+native ID; fallback source+locator; no observation time | Active/hidden/unavailable/retained; không hard-delete | source+native; source+locator; state | v0.1 |
| `content_version` | Nội dung/hash version | `content_version_id`; source_item+content signature | `source_item_id`, `raw_hash?`, `normalized_hash?`, `signature_version`, `first_observed_at`, `last_observed_at` | unique source_item+signature; raw/normalized có thể null ở early stage | Append-only; reprocessing không đổi identity | source_item+hash; first/last observed | v0.1 |
| `observation` | Một lần nhìn thấy/thu thập | `observation_id`; `observation_key` | `source_id`, `entry_point_id`, `locator_snapshot`, `execution_id`, `collection_run_id`, `source_item_id?`, `content_version_id?`, `raw_evidence_id?`, `observed_at`, `attempt_state`, `access_state`, `failure_code?` | Source/entry/locator/execution/run bắt buộc; SourceItem/Version/Raw nullable khi fail; unique run+adapter item sequence | Append-only; failure/uncertain retained | source+entry+observed; run+state; locator | v0.1 |
| `observation_content_link` | Liên kết Observation→ContentVersion sau parse | `observation_content_link_id`; observation+version+link sequence | `observation_id`, `content_version_id`, `link_state`, `linked_at`, `processing_run_id`, `link_reason`, `audit_log_id` | Append-only link history; only one current accepted link per observation; no overwrite original observation | Versioned; audit retained | observation/current; content version | v0.1 |
| `normalized_data` | Parsed/normalized projection version | `normalized_data_id`; content_version+normalizer version | typed `title?`, `body_text?`, `publication_at?`, `canonical_url?`, `address_text?`, `language?`, `normalized_hash?`, `parser_version`, `normalizer_version` | FK content_version; normalized hash unique per version+algorithm | Immutable version; reprocess tạo row mới | normalized_hash; content_type; publication_at | v0.1 |
| `collection_run` | Backfill/incremental/manual run | `collection_run_id`; run key | `source_id`, `entry_point_id`, `mode`, `started_at`, `finished_at?`, `coverage_state`, `cursor_snapshot?`, `item_counts`, `budget_usage`, `failure_summary` | FK source/entry; completion chỉ khi coverage disposition | Run lifecycle; operational retention | source+started; state; mode | v0.1 |
| `collection_run_item` | Ledger item trong run | `run_item_id`; collection_run+item execution key | `source_item_id?`, `observation_id?`, `locator`, `disposition`, `retry_intent_id?`, `error_code?` | FK nullable; unique run+stable item key | Append-only-ish state transitions; không bỏ failure | run+disposition; source item | v0.1 |
| `source_item_match` | Candidate same/near duplicate giữa Source Item | `match_id`; unordered source_item pair + policy/version | `left_source_item_id`, `right_source_item_id`, `match_type`, `match_state`, `evidence_span_id?`, `policy_version`, `decided_by?` | left != right; pair canonical ordering; no automatic identity merge | Proposal/accepted/rejected; history retained | pair/state; match type | v0.1/v0.2 |

### 6.2.1 Identity, version và observation rules

| Lớp | Logical key | Có thể null? | Quy tắc |
|---|---|---|---|
| Source Item Identity | `source_id + native_item_id`; fallback `source_id + canonical_locator`; provisional nếu chưa đủ | Source Item record không null; Observation có thể chưa có Source Item | Không chứa observation timestamp; URL đổi nhưng native ID giữ nguyên thì cùng Source Item |
| Content Version Identity | `source_item_id + content_signature` | Có thể chưa tồn tại ở collection stage | Signature có raw hash trước parse và normalized hash sau parse theo policy; A→B→A dùng lại version A |
| Observation Identity | `observation_id` + deterministic `observation_key` của collection/processing attempt | SourceItem/ContentVersion/RawEvidence đều có thể null khi fetch/identity fail | Mỗi collection run/re-fetch mới là Observation mới; retry cùng logical execution không nhân bản Observation thành công |
| Cross-source match | `source_item_match` với cặp SourceItem canonical order | Không tạo SourceItem chung | Cùng bài ở nhiều nguồn chỉ tạo match candidate/accepted; không gộp Source Item Identity |

Các trường hợp đặc biệt:

- `URL thay đổi, native ID giữ nguyên`: update locator version/history, không tạo SourceItem mới.
- `Cùng nội dung thu thập nhiều lần`: một ContentVersion, nhiều Observation, mỗi Observation có thời điểm/access state riêng.
- `Raw hash khác, normalized hash tương đương`: tạo `source_item_match` loại `normalized_equivalent`; không tự merge và vẫn giữ raw/version.
- `ContentVersion chưa có tại collection`: Observation/Raw metadata commit trước; stage transition chờ parser/normalized hash; không tạo content version giả.
- `Fetch thất bại trước khi resolve identity`: Observation có `source_id`, locator/attempt và failure state nhưng `source_item_id/content_version_id` null; retry/reconciliation có thể liên kết sau.
- `Parser/model/policy thay đổi`: tạo ProcessingRun/Stage/NormalizedData/AIOutput mới, không đổi SourceItem/Observation/Raw hash.
- `Source content change` chỉ xảy ra khi raw/content signature của SourceItem khác và tạo ContentVersion mới. `Derived representation change` xảy ra khi parser/normalizer/OCR/model/policy đổi; tạo NormalizedData/AIOutput/ProcessingRun mới dù ContentVersion có thể giữ nguyên. Hai loại change không được gộp vào một `content_version_id` mới chỉ vì code/model đổi.
- `Raw purge`: giữ hash, source, observation time, processor/policy và location availability `purged`; EvidenceSpan không được tuyên bố còn đọc được.

### 6.3 Processing và Intelligence

| Bảng logic | Sở hữu/trách nhiệm | PK và business identity | Trường chính / kiểu logic | FK, cardinality, constraint | Version/lifecycle/retention | Query/index logic | MVP |
|---|---|---|---|---|---|---|---|
| `processing_run` | Một lần xử lý/reprocess | `processing_run_id`; processing key | `run_type`, `trigger`, `policy_version`, `processor_version`, `model_ref?`, `input_scope`, `status`, `started/finished_at` | source/collection optional; status terminal audit | Append-only run | type/status/started; source scope | v0.1 |
| `processing_stage` | Stage trong ProcessingRun | `stage_id`; run+stage+execution key | `stage_name`, `readiness_state`, `started/finished_at`, `attempt_count`, `input_refs`, `output_refs`, `failure_code?` | unique run+stage+execution key | State machine, retry history | run+state; stage+key | v0.1 |
| `ai_processing_metadata` | Provider/model/cost/safety | `ai_metadata_id`; processing_stage+attempt | `provider`, `model`, `model_version?`, `request_hash`, `token_usage?`, `cost_amount?`, `currency?`, `timeout_ms`, `safety_result`, `prompt_policy_version` | FK stage; no secret prompt/token | Restricted; retention theo AI policy | provider/model/time/cost; safety_result | v0.2 |
| `ai_output` | Typed AI result | `ai_output_id`; stage+output_version | `output_type`, `schema_version`, `payload_schema_ref`, `result_state`, `inference_label`, `evidence_required`, `created_at` | FK stage; payload validated; no direct canonical FK required | Versioned; superseded not overwritten | type/state/stage; schema/version | v0.2 |
| `evidence_span` | Vị trí evidence trong artifact/representation | `evidence_span_id`; artifact/content+location | `raw_evidence_id?`, `content_version_id?`, `normalized_data_id?`, `location_type`, `page_no?`, `char_start/end?`, `selector?`, `bbox?`, `excerpt_hash?`, `availability_state` | At least one source anchor; anchors phải cùng provenance chain/SourceItem; location constraint theo type | Retain metadata when raw purged | content_version/page; raw/location | v0.2 |
| `claim` | Identity của statement/predicate | `claim_id`; predicate+scope identity | `claim_type`, `predicate`, `value_type`, `claim_state`, `record_version` | Subjects qua typed subject links; no mutable canonical value in root | Identity retained; versions child | type/state; subject links | v0.2 |
| `claim_version` | Giá trị/scope/validity của Claim | `claim_version_id`; claim+version_no | `claim_id`, typed value columns, `scope_key`, `valid_from/to`, `source_reliability_snapshot`, `source_authority_snapshot`, `content_version_id?`, `version_no`, `version_state` | unique claim+version; conflicting values coexist; source snapshot immutable | Append-only; superseded/rejected retained | claim+version/state; validity; scope | v0.2 |
| `claim_project_subject` | Claim–Project subject history | `claim_project_subject_id`; claim+project+validity | `claim_id`, `project_id`, `subject_role`, `link_state`, `valid_from/to`, `project_source_link_id?`, `operation_id?` | Explicit FK; link/evidence compatibility checked; no generic subject | Versioned link | project+claim/state; claim | v0.2 |
| `claim_event_subject` | Claim–Event subject | `claim_event_subject_id`; claim+event | `claim_id`, `event_id`, `subject_role`, `link_state`, `valid_from/to`, `operation_id?` | Explicit FK; versioned | Versioned link | event+claim | v0.2 |
| `claim_round_subject` | Claim–ApplicationRound subject | `claim_round_subject_id`; claim+round | `claim_id`, `round_id`, `subject_role`, `link_state`, `valid_from/to`, `operation_id?` | Explicit FK; versioned | Versioned link | round+claim | v0.2 |
| `claim_legal_clause_subject` | Claim–LegalClause subject contract | `claim_legal_subject_id`; claim+subject key/clause | `claim_id`, `legal_subject_key`, `legal_clause_id?`, `subject_role`, `link_state`, `valid_from/to`, `operation_id?` | Contract có từ v0.2 bằng subject key/evidence; `legal_clause_id` là delayed FK materialize ở v0.4 | Versioned link | claim/subject/clause/state | v0.2/v0.4 |
| `claim_evidence` | Support/conflict relation | `claim_evidence_id`; claim_version+evidence+relation | `claim_version_id`, `evidence_span_id`, `relation_type`, `strength_label?`, `reason?` | Evidence chain/subject phải tương thích ClaimVersion và ProjectSourceLink/Round/Event scope; unique version+span+relation | Append-only correction | claim version; evidence; relation | v0.2 |
| `verification` | Verification decision/state | `verification_id`; claim_version+decision version | `claim_version_id`, `state`, `rule_id?`, `policy_version`, `actor_type`, `actor_id?`, `reason`, `decided_at`, `expires_at?` | State transition requires evidence/policy; official requires approved basis | Append-only decision history | claim version+state; decided_at; rule | v0.2 |

### 6.4 Project và Event

| Bảng logic | Sở hữu/trách nhiệm | PK và business identity | Trường chính / kiểu logic | FK, cardinality, constraint | Version/lifecycle/retention | Query/index logic | MVP |
|---|---|---|---|---|---|---|---|
| `project_record` | Candidate/Canonical identity | `project_id`; stable internal identity | `record_scope`, `identity_state`, `canonical_root_id?`, `official_verification_state` (derived projection only), `record_version` | self FK root; root cannot cycle; old record retained; official state không phải nguồn xác minh | candidate/canonical/redirected/archived | state/root; region; updated_at | v0.2 |
| `project_alias` | Tên/mã thay thế theo thời gian | `project_alias_id`; project+normalized alias+kind+validity | `alias_text`, `normalized_alias`, `alias_type`, `valid_from/to`, `source_evidence_id?`, `is_preferred` | unique project+normalized+type+interval rule; no empty alias | Effective-dated | normalized alias; project+type | v0.2 |
| `developer` | Chủ đầu tư/nhà phát triển/chủ thể | `developer_id`; registry identity | `name`, `normalized_name`, `registration_ref?`, `issuer_source_id?`, `lifecycle_state` | normalized name not globally unique without evidence; alias relation optional | Versioned fields | normalized name; registration ref | v0.2 |
| `location` | Địa điểm chuẩn hóa dùng chung | `location_id`; normalized address/geocode identity | `address_text`, `province_code`, `district_code?`, `ward_code?`, `latitude?`, `longitude?`, `geometry_source?` | coordinate range; code taxonomy version | Versioned/retained | province/district; geo; normalized address | v0.2 |
| `project_location` | Project-location history | `project_location_id`; project+location+role+validity | `project_id`, `location_id`, `location_role`, `valid_from/to`, `evidence_id?`, `verification_state` | project/location FK; multiple historical allowed | Effective-dated | project; location; role | v0.2 |
| `project_party` | Project–Developer/agency relationship | `project_party_id`; project+party+role+validity | `project_id`, `developer_id`, `party_role`, `valid_from/to`, `evidence_id?`, `verification_state` | explicit role; no generic party id | Effective-dated | project+role; developer | v0.2 |
| `project_source_link` | Project-centric SourceItem mention | `project_source_link_id`; project+source item+role+version | `project_id`, `source_item_id`, `mention_role`, `link_state`, `evidence_span_id?`, `verification_id?`, `resolution_proposal_id?`, `valid_from/to`, `display_policy`, `operation_id?` | Many-to-many; explicit FKs; unique active project+item+role interval; independent of Event/Claim | Versioned link; reversed/reclassified retained | project+state/time; source item; mention role; display policy | v0.2 |
| `application_round_source_link` | Round-centric SourceItem mention | `round_source_link_id`; round+source item+role+version | `round_id`, `source_item_id`, `mention_role`, `link_state`, `evidence_span_id?`, `verification_id?`, `valid_from/to`, `operation_id?` | Many-to-many; explicit FKs; no inference from project link | Versioned link | round+state/time; source item | v0.2 |
| `project_profile_projection` | Canonical read projection từ Claim | `project_profile_projection_id`; project+projection version | `project_id`, `display_name?`, `project_code?`, `scale_sqm?`, `unit_count?`, `apartment_count?`, `last_construction_milestone_id?`, `last_legal_state_id?`, `projection_version` | No source-of-truth facts without typed `project_profile_projection_claim`; one current projection per project | Rebuildable/versioned | project current; code; updated | v0.2 |
| `project_profile_projection_claim` | Typed provenance của profile projection | `projection_claim_id`; projection+field+claim version | `projection_id`, `field_name`, `claim_version_id` | bounded field enum; explicit FK; unique projection+field+claim; không list ID không integrity | Append-only/rebuildable | projection/field; claim version | v0.2 |
| `project_price_projection` | Giá hiện hành được chọn từ Claim | `project_price_projection_id`; project+price type+unit+validity | `project_id`, `price_type`, `amount`, `currency_code`, `price_unit`, `valid_from/to`, `selected_claim_version_id`, `projection_version` | sale/rent/rent_to_own typed; amount/unit/currency required; multiple rows allowed | Effective/versioned projection | project+price type/effective | v0.2 |
| `project_resolution_proposal` | Match candidate projects | `proposal_id`; source item/subject+proposal version | `anchor_project_id?`, `candidate_project_id`, `resolution_state`, `feature_summary`, `risk_class`, `policy_version`, `decided_by?` | candidate distinct; evidence qua `resolution_proposal_evidence`; cannot self; decision audit | Versioned; rejected retained | state/risk; candidate/project | v0.2 |
| `resolution_proposal_evidence` | Evidence của resolution proposal | `proposal_evidence_id`; proposal+evidence span | `proposal_id`, `evidence_span_id`, `relation_type`, `reason?` | Explicit FK; unique proposal+span+relation; không dùng list ID generic | Append-only | proposal/evidence | v0.2 |
| `resolution_candidate` | Candidate row trong proposal | `resolution_candidate_id`; proposal+project | `proposal_id`, `project_id`, `match_role`, `feature_values`, `rank_order`, `review_note?` | unique proposal+project; feature payload bounded/schema | Proposal lifecycle | proposal+rank; project | v0.2 |
| `project_link` | Link graph giữa ProjectRecord | `project_link_id`; source+target+link type+operation version | `from_project_id`, `to_project_id`, `link_type`, `state`, `effective_from/to`, `created_by`, `operation_id` | no self; merged_into cannot cycle; one active redirect path | Effective/versioned; never hard-delete | from/to/state/type; root resolution | v0.2 |
| `construction_status_history` | Xây dựng độc lập | `construction_status_id`; project+status version | `project_id`, `status`, `occurred_at?`, `effective_from/to`, `source_recorded_at?`, `correction_kind`, `supersedes_status_id?`, `evidence_id?`, `verification_id?` | one current projection, many history; no legal status field; correction never deletes old | Append-only history | project+effective; status; supersedes | v0.2 |
| `project_legal_milestone` | Mốc pháp lý/approval của project | `milestone_id`; project+milestone type+occurrence/version | `project_id`, `milestone_type`, `applicability_state`, `occurred_at?`, `effective_from/to`, `milestone_state`, `evidence_span_id?`, `claim_version_id?`, `verification_id?`, `supersedes_milestone_id?` | v0.2 dùng Claim/EvidenceSpan/Verification; không FK LegalDocument/Clause; nhiều milestone/project, không universal sequence | Append-only/correction link | project+type/time; state | v0.2 |
| `project_legal_approval_state_history` | Project legal/approval read state | `approval_state_id`; project+scope+version | `project_id`, `approval_scope`, `approval_state`, `valid_from/to`, `basis_milestone_id?`, `basis_claim_version_id?`, `verification_id?` | v0.2 là projection/history từ Claim/Milestone/Verification; không thay document effectiveness | Append-only | project+scope/effective; state | v0.2 |
| `application_round` | Đợt tiếp nhận hồ sơ | `round_id`; project+round code/version | `project_id`, `round_code`, `title`, `round_state`, `open_at?`, `close_at?`, `published_at?`, `source_evidence_id?` | unique project+round_code+version; close >= open if both | State/history; retention by project | project+state/time; open_at | v0.2 |
| `application_round_status_history` | Round status/correction/extension history | `round_status_id`; round+status version | `round_id`, `round_state`, `valid_from/to`, `source_recorded_at?`, `change_kind`, `supersedes_status_id?`, `evidence_id?`, `verification_id?` | Append-only; supports extension/reopen/late ingestion | Append-only | round+effective; state | v0.2 |
| `event` | Aggregate diễn biến | `event_id`; project scope+event identity | `project_id?`, `event_type`, `identity_key`, `lifecycle_state`, `record_version` | event can be projectless candidate but must have evidence; identity not publication only | Versioned lifecycle | project+occurred; type/state | v0.2 |
| `event_version` | Event facts/time/summary version | `event_version_id`; event+version_no | `event_id`, `summary_text?`, `occurrence_from/to?`, `location_id?`, `version_no`, `evidence_state` | unique event+version; source-backed summary | Append-only | event+version; occurrence | v0.2 |
| `event_membership` | Source Item/Event relation | `membership_id`; event+source item+version | `event_id`, `source_item_id`, `membership_state`, `relation_role`, `evidence_span_id?`, `effective_from/to`, `operation_id?` | unique event+source item+active interval; no delete | Versioned link | event; source item; state | v0.2 |

### 6.5 Legal và Document Center

| Bảng logic | Sở hữu/trách nhiệm | PK và business identity | Trường chính / kiểu logic | FK, cardinality, constraint | Version/lifecycle/retention | Query/index logic | MVP |
|---|---|---|---|---|---|---|---|
| `legal_document` | Identity văn bản | `legal_document_id`; issuer+document number/type | `issuer_name`, `document_number`, `document_type`, `title`, `jurisdiction`, `lifecycle_state` | number may be unknown; uniqueness scoped issuer/type | Retained identity | issuer+number; type/date | v0.4 |
| `legal_version` | Phiên bản nội dung/hiệu lực | `legal_version_id`; document+version/signature | `legal_document_id`, `version_label`, `issued_at?`, `effective_from?`, `effective_to?`, `effectiveness_state`, `original_evidence_id`, `extraction_state` | one original evidence required for source version; interval rule | Append-only; superseded not deleted | document+effective; state | v0.4 |
| `legal_clause` | Điều/khoản/điểm | `legal_clause_id`; version+structural path | `legal_version_id`, `clause_path`, `heading?`, `text_original?`, `text_extracted?`, `page_no?`, `clause_hash` | unique version+path; original text separate extraction | Versioned | version+path; hash | v0.4 |
| `legal_relation` | Sửa đổi/bổ sung/thay thế | `legal_relation_id`; from version/to version/type | `from_legal_version_id`, `to_legal_version_id`, `relation_type`, `evidence_id`, `verified_state` | cannot self; explicit relation type | Append-only | from/to/type | v0.4 |
| `legal_impact` | Tác động pháp lý | `legal_impact_id`; legal clause/version + typed target | `legal_clause_id`, `legal_version_id`, `project_id?`, `round_id?`, `requirement_reference_id?`, `impact_type`, `impact_state`, `analysis_layer`, `evidence_id?` | At least one explicit target FK; AI interpretation separate; no generic subject ID | Versioned; review retained | version+state/type; project/round; requirement | v0.4 |
| `document_requirement_reference` | Contract v0.4 | `requirement_reference_id`; subject+requirement code+version | `subject_scope`, `subject_key`, `requirement_code`, `requirement_state`, `requirement_set_version`, `effective_from/to`, `interpretation_state`, `legal_clause_id`, `evidence_id` | no Document Center FK required; subject key contract versioned | Effective/versioned | subject+effective; code/state | v0.4 |
| `project_requirement_reference` | Explicit project target | `project_requirement_reference_id`; ref+project | `requirement_reference_id`, `project_id`, `relation_state` | unique ref+project | Link version | project+ref | v0.4 |
| `round_requirement_reference` | Explicit round target | `round_requirement_reference_id`; ref+round | `requirement_reference_id`, `round_id`, `relation_state` | unique ref+round | Link version | round+ref | v0.4 |
| `requirement_set` | Shared hồ sơ/requirements | `requirement_set_id`; subject+version | `project_id?`, `round_id?`, `set_type`, `version_no`, `effective_from/to`, `requirement_reference_id?`, `lifecycle_state` | exactly one applicable scope by type; no personal tracker FK; reference FK explicit | Append-only versions | project/round+effective; state | v0.5 |
| `requirement_item` | Một yêu cầu hồ sơ typed | `requirement_item_id`; set+item code+version | `requirement_set_id`, `item_code`, `item_type`, `label`, `mandatory_state`, `description?`, `sensitivity`, `evidence_id?` | unique set+item_code; typed item not generic EAV | Versioned | set+mandatory; item type | v0.5 |
| `form` | Biểu mẫu/version | `form_id`; form code+version | `form_code`, `version_label`, `title`, `file_evidence_id?`, `source_url?`, `effective_from/to` | unique code+version; file optional if link-only | Versioned | code/effective | v0.5 |
| `instruction` | Hướng dẫn chuẩn bị | `instruction_id`; item/form+version | `requirement_item_id?`, `form_id?`, `version_no`, `content_text?`, `source_evidence_id`, `effective_from/to` | at least one item/form; source required | Versioned | requirement/form+effective | v0.5 |
| `personal_application_tracker` | Tracker riêng của User | `tracker_id`; user+project/round scope | `user_id`, `project_id?`, `round_id?`, `tracker_state`, `created_at` | user required; at least one project/round if scoped | User lifecycle; personal retention | user+state; round | v0.5 |
| `personal_checklist_item` | Checklist/status/note riêng | `checklist_item_id`; tracker+requirement item/code | `tracker_id`, `requirement_item_id?`, `custom_label?`, `state`, `note?`, `due_date?`, `completed_at?` | no public projection; scan ref absent by default | Personal; audit access; delete per user policy | tracker+state; due_date | v0.5 |

### 6.6 Identity, Watchlist và Notification

| Bảng logic | Sở hữu/trách nhiệm | PK và business identity | Trường chính / kiểu logic | FK, cardinality, constraint | Version/lifecycle/retention | Query/index logic | MVP |
|---|---|---|---|---|---|---|---|
| `user` | User account | `user_id`; external subject/email policy | `external_subject`, `display_name`, `locale`, `account_state`, `created_at` | external subject unique; no secret/password in domain table | Active/suspended/deleted; PII retention | external subject/state | v0.1 |
| `role` | Role | `role_id`; role_code | `role_code`, `name`, `description`, `state` | unique code | Versioned permission assignment | code/state | v0.1 |
| `permission` | Permission | `permission_id`; permission_code | `permission_code`, `resource`, `action`, `scope_type` | unique code | Managed catalog | code/resource/action | v0.1 |
| `role_permission` | Role–Permission | role+permission | `role_id`, `permission_id`, `effect`, `scope_policy` | composite PK; no duplicate | Effective dated if needed | role; permission | v0.1 |
| `user_role` | User–Role | user+role+scope | `user_id`, `role_id`, `scope_key?`, `valid_from/to` | composite unique interval | Effective dated | user/state; role | v0.1 |
| `watchlist` | User watch configuration | `watchlist_id`; user+name | `user_id`, `name`, `state`, `frequency`, `channel_policy` | user required | Active/paused/retired | user+state | v0.3 |
| `watch_project` | Project target | watchlist+project | `watchlist_id`, `project_id`, `rule_config` | composite unique | Rule versioned if changed | watchlist; project | v0.3 |
| `watch_event` | Event target | watchlist+event | `watchlist_id`, `event_id`, `rule_config` | composite unique | Same | watchlist; event | v0.3 |
| `watch_legal_document` | Legal target contract trước Legal Intelligence | `watch_target_id`; watchlist+legal subject key | `watchlist_id`, `legal_subject_key`, `source_item_id?`, `legal_document_id?`, `link_state`, `rule_config` | v0.3 không hard-FK `legal_document`; v0.4 materialize nullable FK sau khi LegalDocument tồn tại; composite unique trong scope | Target versioned | watchlist+state; subject key/document | v0.3 |
| `watch_region` | Region target | watchlist+region key | `watchlist_id`, `region_code`, `rule_config` | composite unique | Same | watchlist; region | v0.3 |
| `watch_search_condition` | Search target | watchlist+condition version | `watchlist_id`, `condition_schema_version`, typed condition fields | bounded schema, no arbitrary executable query | Versioned | watchlist+state | v0.3 |
| `alert` | Alert logical occurrence group | `alert_id`; dedup key | `watchlist_id`, `alert_type`, `dedup_key`, `severity`, `state`, `project_id?`, `event_id?`, `legal_document_id?`, `provenance_ref` | explicit nullable targets; at least one target or source change ref | Open/ack/suppressed/closed | watchlist+state; dedup; created_at | v0.3 |
| `alert_occurrence` | Each change causing alert | `alert_occurrence_id`; alert+change signature | `alert_id`, `change_signature`, `evidence_id?`, `occurred_at`, `deduped_state` | unique alert+signature | Append-only | alert+occurred | v0.3 |
| `notification_delivery` | Channel attempt | `delivery_id`; alert+channel+attempt | `alert_id`, `channel`, `attempt_no`, `delivery_state`, `provider_ref?`, `sent_at?`, `failure_code?` | unique alert+channel+attempt; no exactly-once external | Attempt history/retention | alert+state; retry due | v0.3 |

### 6.7 Durable Execution và Operations

| Bảng logic | Sở hữu/trách nhiệm | PK và business identity | Trường chính / kiểu logic | FK, cardinality, constraint | Version/lifecycle/retention | Query/index logic | MVP |
|---|---|---|---|---|---|---|---|
| `logical_job` | Job nghiệp vụ ổn định | `logical_job_id`; stable request key | `job_type`, `source_id?`, `scope`, `priority`, `idempotency_key`, `job_state`, `requested_by`, `created_at` | idempotency key unique trong policy scope; source optional | Pending/running/retry/cancelled/completed | state/priority/next_run; idempotency | v0.1 |
| `execution` | Attempt của job | `execution_id`; logical_job+attempt | `logical_job_id`, `execution_key`, `attempt_no`, `worker_id`, `execution_state`, `started/finished_at`, `deadline_at`, `external_attempt_ref?` | unique execution key+attempt; attempt sequence | Append-only attempts | job+state; lease expiry; execution key | v0.1 |
| `external_call_attempt` | Lần gọi source/API/AI/OCR/notification | `external_call_attempt_id`; execution+provider request key | `execution_id`, `call_kind`, `provider`, `provider_request_key`, `started/finished_at`, `timeout_at`, `response_state`, `external_ref?`, `cost_amount?`, `currency?`, `error_code?` | unique execution+provider request key; uncertain delivery is terminal-for-attempt, not success | Append-only attempt/cost; restricted retention | execution+state; provider/time; request key | v0.1 |
| `lease_scope` | Protected resource ownership counter | `lease_scope_id`; `resource_scope_key` unique | `resource_scope_key`, `current_execution_id?`, `current_owner_id?`, `fencing_token`, `lease_expires_at?`, `record_version` | One current owner per resource scope; fencing token monotonic and never reset by new Execution | Current ownership + history/audit | resource scope; expiry; owner | v0.1 |
| `execution_lease` | Ownership/lease history | `lease_id`; scope+execution+token | `lease_scope_id`, `execution_id`, `owner_id`, `fencing_token`, `lease_expires_at`, `last_heartbeat_at`, `lease_state` | one active lease/scope; token must equal current scope token for protected write | Expired/revoked retained operationally | scope+expiry; owner; token | v0.1 |
| `stage_transition` | Stable logical stage execution | `stage_transition_id`; execution key+stage | `logical_job_id`, `stage_name`, `execution_key`, `current_state`, `readiness_condition`, `input_refs`, `output_refs`, `record_version` | unique logical stage+execution key; retry updates same row | Current state; history child | stage/state/ready; execution key | v0.1 |
| `stage_transition_history` | All stage state transitions | `stage_transition_history_id`; transition+sequence | `stage_transition_id`, `sequence_no`, `from_state`, `to_state`, `attempt_no`, `actor_execution_id?`, `occurred_at`, `reason` | unique transition+sequence; append-only | Full transition audit | transition+sequence; state/time | v0.1 |
| `consumer_receipt` | Idempotent consumer result | `consumer_receipt_id`; consumer+message key | `consumer_name`, `message_key`, `outbox_intent_id?`, `consumer_state`, `processed_at`, `result_ref?`, `error_code?` | unique consumer+message key; receipt commit with side effect | Retain according to replay window/audit | consumer+message; state/time | v0.1 |
| `outbox_intent` | Durable event/job intent | `outbox_intent_id`; intent key | `stage_transition_id?`, `event_type`, `payload_ref`, `intent_key`, `ordering_scope`, `sequence_no`, `depends_on_intent_id?`, `delivery_state`, `attempt_count`, `next_attempt_at` | intent_key unique; ordering scope sequence; payload no secret | Pending/delivered/failed; retention after audit | delivery_state/next_attempt; ordering scope/sequence | v0.1 |
| `checkpoint_ledger` | Cursor + processing watermark | `checkpoint_id`; source+entry+mode | `source_id`, `entry_point_id`, `mode`, `resource_scope_key`, `collection_cursor?`, `collection_watermark?`, `processing_watermark?`, `coverage_state`, `record_version` | one active checkpoint per source/entry/mode; protected by lease scope; CAS version | Current + history/audit | source+entry+mode; state; scope | v0.1 |
| `checkpoint_item` | Current item disposition projection | `checkpoint_item_id`; checkpoint+stable item key | `checkpoint_id`, `stable_item_key`, `current_disposition`, `current_observation_id?`, `current_content_version_id?`, `unresolved_gap`, `record_version` | unique checkpoint+stable item key; unresolved cannot be hidden | Current projection; history child | checkpoint+disposition; stable key | v0.1 |
| `checkpoint_item_disposition` | Item history across runs/versions | `disposition_id`; checkpoint item+sequence | `checkpoint_item_id`, `collection_run_id`, `observation_id?`, `content_version_id?`, `disposition`, `stage_state`, `failure_code?`, `recorded_at`, `previous_disposition_id?` | append-only; preserves same item across runs/content versions | Full history/retention policy | checkpoint item/time; run/disposition | v0.1 |
| `dlq_entry` | Dead-letter attempt | `dlq_entry_id`; execution/stage+failure signature | `logical_job_id`, `execution_id?`, `stage_name`, `identity_refs`, `error_code`, `attempt_count`, `retry_eligibility`, `raw_ref?`, `state` | job required; resolution audit | Retain until resolution + audit | state/next_action; source/job | v0.1 |
| `reconciliation_item` | Incomplete cross-store state | `reconciliation_id`; anomaly key | `anomaly_type`, `raw_ref?`, `metadata_ref?`, `stage_ref?`, `detected_at`, `state`, `repair_run_id?` | explicit refs; no auto-success | Open/repairing/resolved/quarantined | state/type/detected | v0.1 |
| `review_task` | Human exception review | `review_task_id`; task key | `task_type`, `risk_class`, `priority`, `state`, `assigned_to?`, `due_at?`, `reason` | Subject/evidence linked through typed `review_task_*` tables; no generic subject ID; no anonymous auto-close | Open/assigned/decided/escalated | state/risk/assignee | v0.2 |
| `review_task_project` | Project review subject | `review_task_id` + `project_id` | `review_task_id`, `project_id` | Explicit FK; one-to-one per task/type | Append-only link | task/project | v0.2 |
| `review_task_claim` | Claim review subject | `review_task_id` + `claim_id` | `review_task_id`, `claim_id` | Explicit FK; one-to-one per task/type | Append-only link | task/claim | v0.2 |
| `review_task_source` | Source/access review subject | `review_task_id` + `source_id` | `review_task_id`, `source_id`, `entry_point_id?` | Explicit FK | Append-only link | task/source | v0.2 |
| `review_task_event` | Event review subject | `review_task_id` + `event_id` | `review_task_id`, `event_id` | Explicit FK | Append-only link | task/event | v0.2 |
| `review_task_legal` | Legal review subject | `review_task_id` + `legal_version_id?`/`legal_impact_id?` | Explicit typed FK pair, at least one | Explicit FK; no generic subject ID | Append-only link | task/legal | v0.4 |
| `review_task_merge` | Merge/relink review subject | `review_task_id` + `merge_operation_id` | `review_task_id`, `merge_operation_id` | Explicit FK | Append-only link | task/operation | v0.2 |
| `review_decision` | Decision/audit của review | `review_decision_id`; task+decision_no | `review_task_id`, `decision`, `actor_id`, `reason`, `policy_version`, `decided_at`, `before_ref`, `after_ref` | task required; immutable | Append-only | task+decided_at | v0.2 |
| `merge_operation` | Merge/unmerge orchestration | `merge_operation_id`; typed source/target+operation | `operation_type`, `context_type`, `source_project_id?`, `target_project_id?`, `source_event_id?`, `target_event_id?`, `state`, `actor/job`, `reason`, `started/completed_at`, `record_version` | Check exactly one valid typed source/target pair; source != target; graph validation | Pending/partial/completed/reversed; retained | state/source/target; started | v0.2 |
| `link_operation` | Per-link operation envelope | `link_operation_id`; merge+sequence | `merge_operation_id`, `link_kind`, `before_state`, `after_state`, `result_state`, `error_code?`, `processed_at?` | Target link FK lives in typed child table; no generic link_id | Append-only per-link | operation+state | v0.2 |
| `project_link_operation` | Project link effect | `link_operation_id` + `project_link_id` | `link_operation_id`, `project_link_id` | One-to-one FKs; explicit integrity | Append-only | project link/operation | v0.2 |
| `project_source_link_operation` | SourceItem–Project link effect | `link_operation_id` + `project_source_link_id` | `link_operation_id`, `project_source_link_id` | One-to-one FK; supports relink/reclassify/reverse | Append-only | project source link/operation | v0.2 |
| `application_round_source_link_operation` | SourceItem–Round link effect | `link_operation_id` + `round_source_link_id` | `link_operation_id`, `round_source_link_id` | One-to-one FK; supports round relink/reclassify | Append-only | round source link/operation | v0.2 |
| `event_membership_operation` | Event membership effect | `link_operation_id` + `membership_id` | `link_operation_id`, `event_membership_id` | One-to-one FKs; explicit integrity | Append-only | membership/operation | v0.2 |
| `claim_evidence_operation` | Claim-evidence effect | `link_operation_id` + `claim_evidence_id` | `link_operation_id`, `claim_evidence_id` | One-to-one FKs; explicit integrity | Append-only | claim evidence/operation | v0.2 |
| `claim_subject_operation` | Claim subject effect | `link_operation_id` + one typed claim subject FK | `link_operation_id`, `claim_project_subject_id?`, `claim_event_subject_id?`, `claim_round_subject_id?`, `claim_legal_subject_id?` | Exactly one explicit subject-link FK | Append-only | subject/operation | v0.2/v0.4 |
| `legal_impact_operation` | Legal impact link effect | `link_operation_id` + `legal_impact_id` | `link_operation_id`, `legal_impact_id` | One-to-one FKs; explicit integrity | Append-only | impact/operation | v0.4 |
| `requirement_reference_operation` | Requirement reference link effect | `link_operation_id` + typed reference link | `link_operation_id`, `project_requirement_reference_id?`, `round_requirement_reference_id?` | Exactly one explicit link FK | Append-only | reference/operation | v0.4 |
| `audit_log` | Immutable security/business audit | `audit_log_id`; correlation+sequence | `actor_type`, `actor_id?`, `operation`, `aggregate_type`, `aggregate_id`, `before_ref?`, `after_ref?`, `reason?`, `policy_version?`, `correlation_id`, `occurred_at` | allowed aggregate/operation enum; append-only | Retention/legal hold; no silent update | aggregate/time; correlation; actor | v0.1 |

## 7. Transaction boundary và consistency

### 7.1. Local atomic transactions

| Boundary | Atomic trong cùng transaction | Không bao gồm |
|---|---|---|
| Source activation | Source state, policy pointer, qualification decision, audit, outbox | External access probe |
| Raw observation | Raw metadata, Observation, SourceItem/Version reference nếu xác định, collection item disposition, stage intent, checkpoint ledger | Blob write itself, parser, AI |
| Normalization stage | ProcessingStage, NormalizedData, hash, audit/outbox | Canonical Project/Claim |
| Canonical command | Project/Claim/Event/Legal/Document mutation, explicit links, audit, outbox | Notification network delivery |
| Merge link step | Merge/LinkOperation, link state, audit | Long-running relink all projections |
| Job claim | Execution, Lease, fencing token, audit/heartbeat state | External API request |
| Alert creation | Alert, occurrence, notification intent, audit | Email/push provider delivery |

### 7.2. Consistency

- Strong/local: unique Source Item identity, active lease ownership, record version/CAS, merge operation state, authorization and audit append.
- Eventual: parsing, AI output, entity resolution, search/newsfeed projections, legal impact, alert delivery.
- At-least-once: Outbox and stage delivery; consumer idempotency bắt buộc.
- No exactly-once: external source fetch, AI API, OCR provider, email/push; mỗi attempt có cost/timeout/uncertain state.

## 8. Logical index và access pattern tổng hợp

| Access pattern | Index/constraint logic |
|---|---|
| Source monitoring theo lịch | `source_entry_point(state, next_run_at)`, `source_policy_version(source_id, effective)` |
| Resume collection | `checkpoint_ledger(source_id, entry_point_id, mode)`, `checkpoint_item(checkpoint_id, disposition)` |
| Idempotent stage | unique `execution_key`, `stage_transition(logical_job_id, stage_name, execution_key)` |
| Raw/version lookup | `raw_evidence(raw_hash)`, `content_version(source_item_id, signature)`, `observation(source_item_id, observed_at)` |
| Project search | alias normalized, location region, project role/state/root |
| Provenance drill-down | evidence span content/raw/page, claim evidence claim/evidence, processing run input/output |
| Event timeline | event project/occurrence, membership source item/state |
| Legal effective query | legal version document/effective, clause path/hash, requirement reference subject/effective |
| Review operations | review task state/risk/assignee, merge operation state, link operation pending |
| Notification retry | delivery state/next attempt, alert dedup key |

## 8.1. Protected mutation, lease và durable delivery

- `lease_scope.resource_scope_key` là phạm vi bảo vệ ổn định. Mọi `LogicalJob` có thể cập nhật cùng checkpoint, projection hoặc aggregate phải claim cùng scope; không tạo một lease độc lập theo từng job để tránh hai owner hợp lệ.
- `lease_scope.fencing_token` tăng đơn điệu trong phạm vi đó và không reset khi tạo `Execution` mới. Protected mutation kiểm tra `current_execution_id`, `current_owner_id`, token và `record_version` trong cùng local transaction với mutation; Worker A đã hết lease không thể revive lease hoặc commit state sau khi Worker B nhận quyền.
- `execution_lease` có heartbeat/renewal/revoke/expiry. Retry của cùng logical job giữ `execution_key` nhưng tạo attempt/Execution phù hợp; timeout, cancellation và stale execution là disposition khác nhau, không tự coi là success.
- `stage_transition` là current projection duy nhất của một logical stage key; `stage_transition_history` là append-only. Retry cùng `logical_job_id + stage_name + execution_key` update current row và thêm history, không tạo duplicate logical transition. Reprocess do policy/model mới dùng execution key/policy context mới và vẫn giữ lịch sử.
- `outbox_intent` được commit cùng domain mutation + audit. `ordering_scope`, `sequence_no` và `depends_on_intent_id` bảo đảm thứ tự logic; consumer ghi `consumer_receipt` cùng side effect trong local transaction và duplicate delivery là no-op an toàn.
- External API không tham gia distributed transaction. `external_call_attempt` ghi request key, timeout, response state (`uncertain_delivery` riêng), reference và cost; retry sau uncertain delivery phải qua policy/reconciliation, không giả định exactly-once.
- `checkpoint_item` là projection hiện tại, còn `checkpoint_item_disposition` lưu mọi disposition theo `CollectionRun`, `Observation` và `ContentVersion`. Gap unresolved không được ẩn hoặc bỏ qua khi checkpoint advance; một item có thể tiếp tục có lịch sử qua nhiều run/version.

### 8.1.1. Reconciliation giữa các store

| Tình huống | Phát hiện | Cách xử lý an toàn |
|---|---|---|
| Raw blob đã lưu nhưng metadata commit thất bại | Object listing/hash/receipt không có `raw_evidence` tương ứng | Tạo `reconciliation_item=orphan_blob`, quarantine/expire theo retention; không coi là Observation thành công |
| Metadata tồn tại nhưng raw blob không truy cập được | `raw_evidence.storage_state`/head check không khớp `artifact_ref` | Giữ metadata/provenance, đánh dấu unavailable/purged đúng bằng chứng, không tạo content access giả |
| Domain mutation commit nhưng downstream intent chưa có | Reconciliation thấy stage readiness thiếu `outbox_intent` | Rebuild intent idempotently theo stable key; không advance checkpoint qua item unresolved |
| Outbox dispatch không biết external đã nhận | `external_call_attempt=uncertain_delivery` hoặc mất response | Không gửi mù duplicate; reconcile bằng provider reference/idempotency key hoặc chuyển review/DLQ theo policy |

Không giả định distributed transaction giữa raw/object storage, structured storage và external API; mọi repair đều append audit và giữ attempt/history.

## 8.2. Query pattern project-centric

| Nhu cầu | Luồng truy vấn logic | Quy tắc hiển thị/lịch sử |
|---|---|---|
| Project timeline | `project_record` → `project_source_link`/`event_membership`/status histories → evidence/provenance, sort theo `occurred_at`, `effective_from`, `published_at`, `observed_at` | Event/update có giá trị mới được hiển thị; không lấy publication time làm occurrence mặc định |
| Newsfeed mặc định | lọc SourceItem qua link active và `display_policy`, sau đó group vào Event/Project update | chỉ suppress trùng ở projection; raw item, link và update mới vẫn truy cập được |
| Source drill-down | Project → ProjectSourceLink → SourceItem → Observation → ContentVersion/NormalizedData → RawEvidence/EvidenceSpan | hiển thị availability/purge state; không tuyên bố đã xóa khi chỉ fetch thất bại |
| Historical relink | LinkOperation typed → ProjectSourceLink/ClaimSubject/EventMembership/RoundSourceLink/LegalImpact/RequirementReference | operation history và validity interval giữ trước/sau; rebuild projection không xóa link gốc |
| Mâu thuẫn project | Project → ClaimVersion + ClaimEvidence + Verification + source reliability snapshot | read projection chỉ chọn theo policy; các giá trị mâu thuẫn vẫn query được |

## 9. Migration path theo MVP

| Từ → đến | Migration logic |
|---|---|
| v0.1 → v0.2 | Giữ SourceItem/Observation/Raw IDs; thêm ProjectRecord, Claim/Evidence/Verification, ProjectLegalMilestone/ProjectLegalApprovalState và link lịch sử qua Evidence/SourceItem; không đổi Source Item Identity hoặc tạo FK LegalDocument/Clause |
| v0.2 → v0.3 | Thêm Watchlist/Alert/Delivery projection; consume Project/Event/Legal events, không sửa canonical history |
| v0.3 → v0.4 | Thêm LegalDocument/Version/Clause/Impact và RequirementReference; materialize `watch_legal_document.legal_document_id` và `claim_legal_clause_subject.legal_clause_id` từ delayed subject key, không làm v0.3 phụ thuộc ngược |
| v0.4 → v0.5 | Materialize RequirementSet/Form/Instruction từ RequirementReference; Document Center không sở hữu Legal source |
| v0.5 → v1.0 | Bổ sung retention/deletion hardening, export, SLO/RTO/RPO, index/partition theo benchmark |

### 9.4. Kiểm tra dependency theo phiên bản

| Kiểm tra | Kết quả thiết kế |
|---|---|
| v0.1 có FK tới v0.2+ không? | Không bắt buộc. `source_qualification_source_item.evidence_span_id` nullable/delayed; v0.1 dùng SourceItem/raw locator. |
| v0.2 có FK cứng tới Legal v0.4 không? | Không. Claim legal giữ subject key/evidence; `legal_clause_id` materialize ở v0.4. |
| v0.3 có FK cứng tới LegalDocument v0.4 không? | Không. `watch_legal_document` dùng legal subject key/SourceItem; backfill materialize sau. |
| v0.4 có phụ thuộc Document Center v0.5 không? | Không. `DocumentRequirementReference` độc lập; RequirementSet nullable/delayed ở v0.5. |
| ReviewTask/ReviewDecision | Cả hai bắt đầu v0.2; v0.1 dùng DLQ/Reconciliation, không tạo FK giả cho review decision. |
| Mapping toàn bộ table | Catalog hiện có 111 logical table rows; table-name coverage có đối chiếu với Data Dictionary. Đây không phải kết luận 100% field coverage; field-level audit nằm ở Data Dictionary §3.2. |

### 9.1. Delayed constraint và dependency không đồng bộ

- `source_qualification_source_item` tồn tại v0.1 với FK `source_item_id`; `evidence_span_id` nullable và chỉ trở thành hard FK khi EvidenceSpan có ở v0.2. V0.1 dùng SourceItem/raw locator + qualification audit, không triển khai sớm AI evidence.
- `claim` v0.2 không có FK trực tiếp tới `legal_clause`. `claim_legal_clause_subject` là logical contract v0.2 với `legal_subject_key`/evidence reference trì hoãn; FK `legal_clause_id` materialize ở v0.4.
- `watch_legal_document` v0.3 theo dõi subject key/source item hoặc manual rule; chỉ v0.4 liên kết LegalDocument đã chuẩn hóa. Không tạo bảng LegalDocument rỗng chỉ để thỏa FK.
- `review_task` lifecycle tối thiểu cho exception source ở v0.1 được thay bằng `reconciliation_item`/DLQ; aggregate `ReviewTask` và `ReviewDecision` bắt đầu ở v0.2. Bản catalog không gọi v0.1 là human review đầy đủ.
- `requirement_set.requirement_reference_id` nullable/delayed ở v0.5; Legal Intelligence v0.4 chỉ phát hành `DocumentRequirementReference` và không phụ thuộc Document Center.

## 9.2. Minimal persistence model cho vertical slice v0.1

Logical catalog là target domain; không đồng nghĩa mỗi dòng phải là physical table ngay. Vertical slice v0.1 cần các nhóm persistence sau:

| Nhóm | Logical persistence tối thiểu | Lý do bắt buộc |
|---|---|---|
| Source contract | `source`, `source_entry_point`, `source_policy_version`, `source_qualification`, `source_qualification_source_item` | kích hoạt/pausing, quyền truy cập, lịch và căn cứ qualification có audit |
| Evidence identity | `raw_evidence`, `source_item`, `content_version`, `observation`, `observation_content_link`, `normalized_data` | backfill/incremental, A→B→A, provenance và liên kết version sau parsing |
| Collection coverage | `collection_run`, `collection_run_item`, `checkpoint_ledger`, `checkpoint_item`, `checkpoint_item_disposition` | không bỏ item lỗi, resume và unresolved gap |
| Durable execution | `logical_job`, `execution`, `lease_scope`, `execution_lease`, `external_call_attempt`, `processing_run`, `processing_stage`, `stage_transition`, `stage_transition_history` | retry, fencing, readiness và trạng thái stage |
| Durable delivery | `outbox_intent`, `consumer_receipt` | không mất downstream intent khi worker crash; at-least-once |
| Failure/recovery | `dlq_entry`, `reconciliation_item` | điều tra và phục hồi orphan/missing metadata/blob/intent |
| Access/audit | `user`, `role`, `permission`, `role_permission`, `user_role`, `audit_log` | authorization tối thiểu, audit và vận hành an toàn |

Không đưa Claim, Project, Event, Legal hoặc Personal Tracker vào physical v0.1 chỉ để làm đủ target model. `review_task` bắt đầu v0.2; v0.1 vẫn có exception queue kỹ thuật qua DLQ/reconciliation.

### 9.3. Đánh giá khả năng dùng chung persistence

- `collection_run_item` và `checkpoint_item` đều có stable item key nhưng khác transaction/audit semantics. Có thể dùng physical `collection_item_ledger` chỉ khi vẫn giữ `run_id`, `checkpoint_id`, current projection và disposition history/unique scope riêng. Mặc định v0.1 giữ logical separation để recovery rõ.
- `processing_stage` và `stage_transition` có thể cùng physical current-state row, nhưng `stage_transition_history` và ProcessingRun provenance phải độc lập. Mặc định giữ tách logic, chỉ hợp nhất vật lý sau benchmark.
- `execution` và `execution_lease` có thể dùng current `execution_state` để giảm join, nhưng `lease_scope` và lease history không được mất. Đây là tối ưu vật lý tùy chọn, không đổi domain model.
- `dlq_entry` không hợp nhất với job state: DLQ cần failure forensic, retry eligibility và retention độc lập.

Số lượng bảng vật lý v0.1 vì vậy là quyết định triển khai sau benchmark; tài liệu không đặt mục tiêu bằng số lượng bảng target.

## 10. Invariant phải có test

1. Retry cùng `execution_key` không tạo duplicate SourceItem/ContentVersion/StageTransition.
2. Cùng content A được quan sát nhiều lần tạo nhiều Observation nhưng một ContentVersion.
3. A→B→A tạo ContentVersion A cũ + Observation mới.
4. Observation fetch failure có thể thiếu SourceItem/ContentVersion và không bị coi là thành công.
5. Checkpoint không advance qua item thiếu disposition/stage intent.
6. Worker stale không ghi checkpoint/canonical state sau khi fencing token đổi.
7. AI output không thể commit canonical nếu thiếu schema/evidence/policy gate.
8. Merge A→B→C không tạo cycle; unmerge không xóa post-merge data.
9. Event/Project dedup không ẩn Source Item mới có giá trị.
10. RequirementReference v0.4 tồn tại không cần RequirementSet v0.5.
11. Personal checklist không xuất hiện trong shared requirement/public projection.
12. Raw purge làm mất content access nhưng không làm mất provenance tối thiểu/audit.
13. ProjectSourceLink là many-to-many độc lập Event/Claim; SourceItem một bài có thể link nhiều project và display suppression chỉ ở projection.
14. ClaimVersion giữ hai giá trị mâu thuẫn cùng scope/validity; projection không xóa ClaimEvidence/Verification cũ.
15. EvidenceSpan trỏ cùng provenance chain; ClaimEvidence trỏ span không tương thích bị reject.
16. Fencing token của cùng LeaseScope tăng qua Execution mới; stale Worker A bị reject ngay cả khi A còn chạy.
17. StageTransition retry cùng execution key thêm history nhưng không duplicate current row; reprocess tạo execution context mới.
18. Consumer nhận lại OutboxIntent sau commit vẫn no-op nhờ ConsumerReceipt; outbox sequence không bị đảo.
19. Checkpoint item lỗi ở run trước vẫn còn unresolved gap/disposition history và không bị checkpoint advance bỏ qua.
20. Construction/ApplicationRound late ingestion, correction, extension, reopening tạo history/supersedes link và không overwrite fact cũ.
21. ProjectLegalMilestone không buộc chuỗi tuyến tính và ProjectApprovalState không thay LegalVersion effectiveness.
22. Metadata/raw mismatch, missing downstream intent và uncertain external delivery đều tạo ReconciliationItem, không auto-success.

## 11. Quyết định còn mở

- Database engine/ORM, transaction isolation thực tế và cơ chế object storage.
- Chọn composite index/partition sau benchmark 2 vCPU/4 GB RAM.
- Cách query full-text/Unicode và có dùng search/vector service hay không.
- Encryption key management, backup target, retention class chi tiết.
- Cách serialize bounded payload của adapter/AI trong `json_object_limited`.

Tài liệu này không tạo bảng vật lý, SQL, migration hoặc code.
