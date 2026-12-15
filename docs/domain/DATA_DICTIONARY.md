# DATA DICTIONARY — NOXH Intelligence

**Phiên bản:** 0.2
**Trạng thái:** Domain Baseline — Reviewed & Accepted
**Căn cứ:** `DOMAIN_MODEL.md`, `DATABASE_DESIGN.md`, Product/Research/Architecture Baseline
**Nguyên tắc:** Tên field/bảng dùng English `snake_case`; định nghĩa nghiệp vụ và hướng dẫn sử dụng bằng tiếng Việt.

## 1. Quy ước naming

- Bảng số ít, `snake_case`: `source_item`, `project_record`, `legal_version`.
- Primary key: `<entity>_id`, kiểu logic `uuid`.
- Foreign key: cùng tên với PK được tham chiếu.
- Thời điểm: hậu tố `_at`, kiểu `timestamp_tz`; khoảng hiệu lực dùng `_from`, `_to`.
- Ngày lịch: hậu tố `_date`, kiểu `date`.
- Mã nghiệp vụ: hậu tố `_code`; phiên bản: `_version`, `_version_no` hoặc `_version_label`.
- Hash: `<content>_hash` cùng `hash_algorithm` và `canonicalization_version` khi có.
- Trạng thái: hậu tố `_state`/`_status`; không dùng một status cho nhiều chiều.
- Boolean chỉ dùng khi có đúng hai giá trị; trường chưa biết dùng `NULL`/state `unknown`.
- `*_ref` là reference/pointer, không mặc định là foreign key nếu target ở external storage; phải có loại và trạng thái availability đi kèm.

## 2. Kiểu dữ liệu, đơn vị và thời gian

| Chủ đề | Quy ước |
|---|---|
| Unicode | Tất cả text là Unicode; chuẩn hóa tiếng Việt được ghi trong `normalizer_version`, không sửa raw text |
| Timezone | Lưu mốc chuẩn UTC và giữ timezone nguồn nếu có; không dùng local time không có timezone |
| Publication/occurrence/observation | `published_at` là thời điểm nguồn công bố; `occurred_at` là thời điểm diễn biến; `observed_at` là thời điểm hệ thống nhìn thấy |
| Hiệu lực | `effective_from/to` có thể null khi văn bản không xác định; null không có nghĩa vô hạn nếu chưa có policy |
| Tiền | `amount decimal` + `currency_code`; mặc định hiển thị VND chỉ khi currency xác định; không dùng `0` cho unknown |
| Diện tích | `area_sqm decimal(12,2)` tính bằng m²; giữ `area_original_text` nếu trích xuất từ nguồn |
| Tọa độ | `latitude/longitude decimal` theo WGS84 hoặc ghi `coordinate_reference_system`; validate latitude [-90,90], longitude [-180,180] |
| Số lượng | `integer` không âm khi là count; null nếu nguồn không nêu; không suy ra zero |
| URL | `url` có scheme/host; canonicalization version riêng; URL không thay native ID |
| Hash | Digest của bytes hoặc representation cụ thể; phải ghi algorithm/canonicalization; raw hash và normalized hash không đồng nhất |
| Unknown | `NULL` + `unknown_state`/availability state khi cần; không dùng chuỗi `N/A` làm dữ liệu nghiệp vụ |
| Missing | `NULL` khi chưa nhận được/không có trường; phải phân biệt với `not_applicable` |
| Conflicting | Lưu nhiều claim/version và conflict relation; không chọn một giá trị để che conflict |
| Not applicable | Enum `not_applicable` khi field không áp dụng cho loại record đó |

## 3. Common fields

| Field | Type | Bắt buộc | Định nghĩa/nguyên tắc | Classification/access |
|---|---|---|---|---|
| `id` | uuid | Có | PK ổn định, không tái sử dụng | Internal |
| `created_at` | timestamp_tz | Có | Thời điểm record được tạo | Internal |
| `updated_at` | timestamp_tz | Theo entity | Thời điểm version/state gần nhất; không sửa raw | Internal |
| `created_by` | uuid/string | Tùy | User/job/system actor tạo record | Internal |
| `record_version` | integer | Aggregate | Optimistic concurrency version | Internal |
| `status`/`state` | enum | Tùy | Lifecycle của đúng entity; không thay thế các state machine khác | Internal |
| `retention_class` | enum | Raw/restricted | Nhóm lưu giữ/xóa theo policy | Restricted |
| `purged_at` | timestamp_tz | Tùy | Raw payload đã purge, metadata vẫn còn | Restricted |
| `reason` | text | Khi transition/rủi ro | Lý do nghiệp vụ hoặc review, không thay evidence | Internal/Restricted |
| `policy_version` | string | Khi policy quyết định | Phiên bản rule/access/risk áp dụng | Internal |
| `correlation_id` | uuid/string | Operation | Liên kết request/job/event/audit xuyên stage | Internal |

## 3.1. Quy tắc coverage và nguồn định nghĩa

- Mỗi logical table trong `DATABASE_DESIGN.md` phải có ít nhất một dòng field trong tài liệu này; các bảng link typed có thể mô tả field theo cặp nhưng vẫn phải nêu PK/FK và constraint.
- Field kế thừa MVP của bảng trong Database Design, trừ các delayed constraint được ghi rõ: `source_qualification_source_item.evidence_span_id` (FK v0.2), `watch_legal_document.legal_document_id` (materialize v0.4), `claim_legal_clause_subject.legal_clause_id` (subject-key contract v0.2, FK v0.4), `review_decision` (v0.2).
- `DATABASE_DESIGN.md` là nguồn chuẩn của catalog/PK/FK/cardinality; `DATA_DICTIONARY.md` là nguồn chuẩn của field/type/nullability/classification và enum; `STATE_MACHINES.md` là nguồn chuẩn của transition; `DOMAIN_MODEL.md` là nguồn chuẩn của ownership/invariant.
- `ProcessingRun` thuộc Durable Execution & Operations; `User` thuộc Identity & Access; `DocumentRequirementReference` thuộc Legal Intelligence. Các context khác chỉ dùng FK/contract, không sở hữu lifecycle.

### 3.2. Field-level consistency audit

`Table coverage` và `field coverage` là hai phép kiểm tra khác nhau. Kiểm tra tên bảng chỉ xác nhận table coverage; không được suy ra 100% field coverage từ kết quả đó. Field coverage được rà soát theo các field bắt buộc, PK/FK, nullability và delayed constraint sau đây; các field tùy chọn phải tiếp tục được đối chiếu khi chọn physical schema.

| Nhóm kiểm tra | Field bắt buộc/điểm kiểm tra | Kết quả đối chiếu |
|---|---|---|
| Source qualification | `qualification_id`, `source_id?`, `entry_point_id?`, `decision`, `access_state`, `terms_state`; `source_qualification_source_item.qualification_id`, `source_item_id`; `evidence_span_id` nullable v0.1 | Đã biểu diễn; access/terms là field độc lập, không phải source lifecycle state |
| Observation identity | `observation_id`, `observation_key`, `source_id`, `entry_point_id`, `locator_snapshot`, `execution_id`, `collection_run_id`, `observed_at`, `access_state`, `content_state`; SourceItem/ContentVersion/RawEvidence nullable | Đã biểu diễn; failure vẫn truy được execution/run/source/entry point |
| Version/provenance | `content_version.source_item_id`, signature fields; `observation_content_link.observation_id`, `content_version_id`, `processing_run_id`, `audit_log_id`; EvidenceSpan anchors cùng chain | Đã biểu diễn; linking sau parse có audit |
| Project-centric links | `project_source_link.project_id`, `source_item_id`, `mention_role`, `link_state`, `display_policy`; typed operation FK | Đã biểu diễn; evidence/verification/resolution là nullable có kiểm soát |
| Claim/verification | `claim.claim_id`, predicate/value type; `claim_version.claim_id`, version/value/scope/validity/source snapshots; ClaimEvidence/Verification trỏ ClaimVersion | Đã biểu diễn; conflict giữ nhiều version |
| Project legal v0.2 | `project_legal_milestone.project_id`, type/applicability/state, Claim/Evidence/Verification refs; approval history có scope/state/basis refs | Đã biểu diễn bằng v0.2 contract; không có hard FK LegalDocument/Clause |
| Durable execution | `logical_job.idempotency_key`; `execution.execution_key`, state; `lease_scope.resource_scope_key`, fencing token; stage current/history; outbox/receipt/checkpoint disposition | Đã biểu diễn; heartbeat/renewal là action, không phải state mới |
| MVP delayed links | `watch_legal_document.legal_document_id` và `claim_legal_clause_subject.legal_clause_id` delayed; `review_task/review_decision` v0.2 | Đã biểu diễn trong catalog, dictionary và migration notes |

Kết luận audit: table coverage được kiểm tra cơ học; field coverage không báo cáo bằng một phần trăm tổng quát trong baseline này. Các field bắt buộc ở trên là checklist consistency bắt buộc trước Tech Stack Selection & PoC.

## 4. Source Governance

### 4.1 `source`

| Field | Type | Required | Definition / source | Classification/access |
|---|---|---|---|---|
| `source_id` | uuid | Yes | Định danh source chủ thể/kênh | Internal |
| `source_code` | string(100) | Yes, unique | Mã ổn định do hệ thống đặt | Internal |
| `name` | string(500) | Yes | Tên nguồn/chủ thể hiển thị | Public/Internal |
| `source_type` | enum | Yes | government, investor, project, facebook_page, facebook_group, press, legal_db, manual, other | Internal |
| `issuer_name` | string(500) | No | Chủ thể phát hành/quản lý | Public/Internal |
| `authority_level` | enum | Yes | authoritative_official, official_limited, secondary, community, unknown | Internal |
| `reliability_class` | enum | Yes | R1–R4 theo issuer/authority/evidence; không suy từ platform | Internal |
| `collection_priority` | enum | Yes | P0/P1/P2; độc lập reliability | Internal |
| `lifecycle_state` | enum | Yes | candidate, assessing, active, paused, rejected, retired | Internal |
| `description` | text | No | Ghi chú phạm vi source | Internal |

### 4.2 `source_entry_point`

| Field | Type | Required | Definition / source | Classification/access |
|---|---|---|---|---|
| `entry_point_id` | uuid | Yes | PK entry point | Internal |
| `source_id` | uuid FK | Yes | Source sở hữu entry point | Internal |
| `entry_type` | enum | Yes | homepage, seed, listing, detail, attachment, api, rss, sitemap, search, manual | Internal |
| `locator` | url | Yes | URL/API locator đã policy-check | Restricted/Internal |
| `native_locator` | string(500) | No | ID/endpoint native của nguồn | Restricted |
| `parent_entry_point_id` | uuid FK | No | Listing/detail/attachment hierarchy | Internal |
| `capability_flags` | json_object_limited | Yes | Capability schema bounded: backfill, incremental, media, pagination | Internal |
| `crawl_scope` | string(1000) | No | Host/path/domain/depth scope | Internal |
| `entry_state` | enum | Yes | proposed, active, paused, blocked, retired | Internal |
| `next_run_at` | timestamp_tz | No | Lịch monitoring kế tiếp | Internal |

### 4.3 `source_policy_version`

| Field | Type | Required | Definition / source | Classification/access |
|---|---|---|---|---|
| `policy_version_id` | uuid | Yes | PK phiên bản policy | Internal |
| `source_id` | uuid FK | Yes | Source áp dụng | Internal |
| `version_no` | integer | Yes | Số phiên bản tăng dần | Internal |
| `access_method` | enum | Yes | api, html, pdf, ocr, manual, authorized_service | Internal |
| `permission_state` | enum | Yes | unknown, pending, granted, limited, revoked, not_required | Restricted |
| `terms_state` | enum | Yes | unknown, checked, restricted, disallowed | Restricted |
| `allowed_hosts` | string[]/bounded object | Yes | Host allowlist cho fetch/redirect | Restricted |
| `rate_limit` | integer/decimal | No | Request budget theo unit được ghi kèm | Internal |
| `max_bytes` | integer | No | Response/file limit | Internal |
| `max_depth` | integer | No | Crawl depth limit | Internal |
| `budget_amount` | money | No | Budget cost; currency bắt buộc nếu có | Internal |
| `retention_class` | enum | Yes | Raw/metadata retention policy | Restricted |
| `effective_from`/`effective_to` | timestamp_tz | Yes/from | Khoảng policy hiệu lực | Internal |

### 4.4 `source_qualification`

| Field | Type | Required | Definition / source | Classification/access |
|---|---|---|---|---|
| `qualification_id` | uuid | Yes | PK lần đánh giá | Internal |
| `source_id` | uuid FK | No | Source đã tồn tại; null cho candidate mới | Internal |
| `entry_point_id` | uuid FK | No | Entry được đánh giá | Internal |
| `decision` | enum | Yes | candidate, assessing, approved, rejected, needs_review | Internal |
| `access_state` | enum | Yes | unknown, accessible, access_limited, permission_lost, blocked | Internal |
| `terms_state` | enum | Yes | unknown, checked, restricted, disallowed | Restricted |
| `reviewed_by` | uuid/string | No | Actor phê duyệt/review | Internal |
| `reviewed_at` | timestamp_tz | No | Thời điểm quyết định | Internal |
| `reason` | text | Yes khi reject/review | Lý do và limitation | Internal |

`source_qualification_source_item.qualification_id`, `source_item_id` và optional `evidence_span_id` là các liên kết có integrity cho căn cứ qualification; không dùng `evidence_ref` generic.

| Field | Type | Required | Definition / source | Classification/access |
|---|---|---|---|---|
| `source_qualification_source_item.qualification_id` | uuid FK | Yes | Qualification được chứng minh | Internal |
| `source_qualification_source_item.source_item_id` | uuid FK | Yes | Source Item làm căn cứ | Internal |
| `source_qualification_source_item.evidence_span_id` | uuid FK | No v0.1; FK v0.2 | Vị trí cụ thể trong Source Item; v0.1 dùng raw locator/qualification audit | Restricted |

## 5. Evidence và Collection

### 5.1 `raw_evidence`

| Field | Type | Required | Definition / source | Classification/access |
|---|---|---|---|---|
| `raw_evidence_id` | uuid | Yes | Metadata identity của payload/file | Restricted |
| `artifact_ref` | file_ref | No | Pointer tới blob; null khi fetch chưa lưu được | Restricted |
| `raw_hash` | hash | No | Hash bytes/raw response; có thể chưa có nếu fetch fail | Restricted |
| `hash_algorithm` | string | No | sha-256 hoặc algorithm được phê duyệt | Internal |
| `canonicalization_version` | string | No | Quy tắc hash representation | Internal |
| `media_type` | string | No | MIME thực tế sau kiểm tra | Restricted |
| `byte_size` | integer | No | Kích thước tải được | Restricted |
| `storage_state` | enum | Yes | pending, stored, quarantined, unavailable, purged | Restricted |
| `retention_due_at` | timestamp_tz | No | Hạn retention theo policy | Restricted |
| `purged_at` | timestamp_tz | No | Khi content bị purge | Restricted |
| `access_class` | enum | Yes | public_reference, restricted, personal, secret_excluded | Restricted |

### 5.2 `source_item`

| Field | Type | Required | Definition / source | Classification/access |
|---|---|---|---|---|
| `source_item_id` | uuid | Yes | Identity logical của nội dung trên source | Internal |
| `source_id` | uuid FK | Yes | Source sở hữu | Internal |
| `native_item_id` | string(500) | No | ID ổn định do source cấp | Restricted |
| `identity_kind` | enum | Yes | native_id, canonical_locator, provisional, manual | Internal |
| `canonical_locator` | url | No | URL canonical theo source policy | Restricted |
| `item_type` | enum | Yes | post, page, group_post, article, notice, pdf, image, video, manual_submission | Internal |
| `issuer_ref` | string(500) | No | Author/page/agency reference; không nhất thiết User | Restricted |
| `lifecycle_state` | enum | Yes | active, changed, unavailable, deleted_confirmed, retained, purged_reference | Internal |
| `first_observed_at` | timestamp_tz | No | Observation sớm nhất | Internal |
| `last_observed_at` | timestamp_tz | No | Observation gần nhất | Internal |

### 5.3 `content_version`

| Field | Type | Required | Definition / source | Classification/access |
|---|---|---|---|---|
| `content_version_id` | uuid | Yes | Identity phiên bản nội dung | Internal |
| `source_item_id` | uuid FK | Yes | Source Item logic | Internal |
| `raw_hash` | hash | No | Raw signature; early stage có thể có | Restricted |
| `normalized_hash` | hash | No | Signature sau parse/normalize | Internal |
| `signature_version` | string | Yes | Cách tạo content signature | Internal |
| `first_observed_at` | timestamp_tz | Yes | Lần đầu thấy version | Internal |
| `last_observed_at` | timestamp_tz | Yes | Lần gần nhất thấy version | Internal |
| `availability_state` | enum | Yes | available, partial, raw_unavailable, purged | Internal |

### 5.4 `observation`

| Field | Type | Required | Definition / source | Classification/access |
|---|---|---|---|---|
| `observation_id` | uuid | Yes | Một lần quan sát/thu thập | Internal |
| `observation_key` | string(500) | Yes, unique | Deterministic cho run/item attempt; không chỉ timestamp | Internal |
| `source_id` | uuid FK | Yes | Source được quan sát; bắt buộc kể cả khi chưa resolve SourceItem | Internal |
| `entry_point_id` | uuid FK | Yes | Entry point đã dùng | Internal |
| `locator_snapshot` | url/text | Yes | Locator tại thời điểm fetch, có thể khác URL hiện tại | Restricted |
| `execution_id` | uuid FK | Yes | Execution tạo observation; truy ngược job/lease | Internal |
| `source_item_id` | uuid FK | No | Có thể null khi chưa resolve identity | Internal |
| `content_version_id` | uuid FK | No | Có thể null khi fetch fail/chưa parse | Internal |
| `raw_evidence_id` | uuid FK | No | Raw nếu lưu được | Restricted |
| `collection_run_id` | uuid FK | Yes | Collection run; manual/recovery dùng run tương ứng | Internal |
| `observed_at` | timestamp_tz | Yes | Thời điểm hệ thống quan sát | Internal |
| `published_at` | timestamp_tz | No | Thời điểm nguồn công bố nếu biết | Public/Internal |
| `access_state` | enum | Yes | accessible, access_limited, permission_lost, fetch_error, blocked | Internal |
| `content_state` | enum | Yes | not_observed, observed, unchanged, changed, unavailable_or_deleted, deleted_confirmed | Internal |
| `failure_code` | string(100) | No | Mã typed failure | Internal |

| `observation_content_link.observation_id`/`content_version_id` | uuid FK | Yes | Liên kết sau parsing; không sửa observation gốc | Internal |
| `observation_content_link.link_state` | enum | Yes | proposed, accepted, superseded, rejected | Internal |
| `observation_content_link.processing_run_id`/`audit_log_id` | uuid FK | Yes | Run và audit của việc gắn version | Internal |
| `observation_content_link.link_reason` | text | Yes | Lý do/representation signature | Internal |

### 5.5 `normalized_data`

| Field | Type | Required | Definition / source | Classification/access |
|---|---|---|---|---|
| `normalized_data_id` | uuid | Yes | Projection parse/normalize version | Internal |
| `content_version_id` | uuid FK | Yes | Input content version | Internal |
| `title` | text | No | Tiêu đề sau parse/Unicode normalization | Internal/Public projection |
| `body_text` | text | No | Text được parse, không phải raw gốc | Restricted |
| `publication_at` | timestamp_tz | No | Mốc công bố đã chuẩn hóa | Internal |
| `canonical_url` | url | No | URL sau canonicalization | Restricted |
| `address_text` | text | No | Address candidate | Internal |
| `language_code` | string(20) | No | Ngôn ngữ phát hiện | Internal |
| `normalized_hash` | hash | No | Hash representation normalized | Internal |
| `parser_version` | string | Yes | Parser/OCR version | Internal |
| `normalizer_version` | string | Yes | Unicode/field normalizer version | Internal |
| `parse_state` | enum | Yes | pending, succeeded, partial, failed, quarantined | Internal |

| Entity.field | Type | Required | Definition / source | Classification |
|---|---|---|---|---|
| `source_item_match.match_id` | uuid | Yes | Candidate same/near duplicate giữa hai Source Item | Internal |
| `source_item_match.left_source_item_id`/`right_source_item_id` | uuid FK | Yes | Cặp Source Item, canonical order, khác nhau | Internal |
| `source_item_match.match_type` | enum | Yes | exact_raw, normalized_equivalent, near_duplicate, same_article_cross_source | Internal |
| `source_item_match.match_state` | enum | Yes | proposed, accepted, rejected, needs_review | Internal |
| `source_item_match.evidence_span_id` | uuid FK | No | Căn cứ cho match | Restricted |
| `source_item_match.policy_version` | string | Yes | Dedupe/matching policy version | Internal |

## 6. Processing, AI và Evidence

### 6.1 `collection_run`

| Field | Type | Required | Definition |
|---|---|---|---|
| `collection_run_id` | uuid | Yes | PK run backfill/incremental/manual |
| `source_id` / `entry_point_id` | uuid FK | Yes/source | Scope source/entry |
| `mode` | enum | Yes | backfill, incremental, manual, discovery_probe |
| `started_at`/`finished_at` | timestamp_tz | Yes/start | Thời gian run |
| `coverage_state` | enum | Yes | complete, partial, blocked, failed, cancelled |
| `cursor_snapshot` | json_object_limited | No | Cursor typed theo adapter; không generic domain |
| `item_counts` | json_object_limited | Yes | Counters schema bounded |
| `budget_usage` | json_object_limited | Yes | request/bytes/time/AI/cost counters |
| `failure_summary` | text | No | Tóm tắt không thay item error ledger |

| Entity.field | Type | Required | Definition / source | Classification |
|---|---|---|---|---|
| `collection_run_item.run_item_id` | uuid | Yes | Item ledger của một CollectionRun | Internal |
| `collection_run_item.stable_item_key` | string/hash | Yes | Native ID/locator key ổn định; không timestamp-only | Internal |
| `collection_run_item.source_item_id`/`observation_id` | uuid FK | No | Nullable khi identity/fetch chưa thành công | Internal/Restricted |
| `collection_run_item.disposition` | enum | Yes | observed, queued, failed_retryable, needs_review, dead_letter, blocked, not_found | Internal |
| `collection_run_item.retry_intent_id` | uuid FK | No | Outbox/job intent cho retry | Internal |
| `collection_run_item.error_code` | string(100) | No | Failure typed; không advance vô điều kiện | Internal |

### 6.2 `processing_run` và `processing_stage`

| Entity.field | Type | Required | Definition / source | Classification |
|---|---|---|---|---|
| `processing_run.processing_run_id` | uuid | Yes | Identity run/reprocess | Internal |
| `processing_run.run_type` | enum | Yes | parse, normalize, ai, resolution, event, legal, projection, reprocess | Internal |
| `processing_run.trigger` | enum | Yes | collection, retry, manual, policy_change, model_change, correction | Internal |
| `processing_run.policy_version` | string | Yes | Policy/rule version | Internal |
| `processing_run.processor_version` | string | Yes | Code/parser/pipeline version | Internal |
| `processing_run.model_ref` | string | No | Model/provider reference, not secret | Restricted |
| `processing_run.status` | enum | Yes | requested, running, succeeded, partial, failed, cancelled | Internal |
| `processing_stage.stage_id` | uuid | Yes | Stage record | Internal |
| `processing_stage.processing_run_id` | uuid FK | Yes | Parent run | Internal |
| `processing_stage.stage_name` | enum | Yes | parse, normalize, dedup, ai, resolve, verify, project, event, legal, document, projection | Internal |
| `processing_stage.readiness_state` | enum | Yes | blocked, ready, running, succeeded, failed_retryable, needs_review, dead_letter | Internal |
| `processing_stage.input_refs`/`output_refs` | json_object_limited | Yes | Typed list of IDs/ref; schema-bounded | Internal |
| `processing_stage.attempt_count` | integer | Yes | Số lần stage attempt | Internal |

### 6.3 AI và Evidence Span

| Entity.field | Type | Required | Definition / source | Classification |
|---|---|---|---|---|
| `ai_processing_metadata.ai_metadata_id` | uuid | Yes | Provider attempt metadata | Restricted |
| `ai_processing_metadata.provider` | string(100) | Yes | Provider name, e.g. preferred OpenAI API survey | Restricted |
| `ai_processing_metadata.model`/`model_version` | string | Yes/model | Model reference | Restricted |
| `ai_processing_metadata.request_hash` | hash | Yes | Hash request/prompt template; không lưu secret mặc định | Restricted |
| `ai_processing_metadata.token_usage` | json_object_limited | No | Input/output token counters | Restricted |
| `ai_processing_metadata.cost_amount`/`currency` | decimal/string | No | Chi phí theo attempt | Internal |
| `ai_processing_metadata.timeout_ms` | integer | Yes | Deadline đã áp dụng | Internal |
| `ai_processing_metadata.safety_result` | enum | Yes | passed, blocked, needs_review, unavailable | Internal |
| `ai_processing_metadata.prompt_policy_version` | string | Yes | Guardrail/instruction policy | Internal |
| `ai_output.ai_output_id` | uuid | Yes | Typed AI output | Internal |
| `ai_output.output_type` | enum | Yes | classification, extraction, resolution, event, legal_diff, impact, summary | Internal |
| `ai_output.schema_version` | string | Yes | Output contract version | Internal |
| `ai_output.result_state` | enum | Yes | proposed, validated, rejected, superseded | Internal |
| `ai_output.inference_label` | enum | Yes | extracted, inferred, summarized, interpreted | Internal |
| `ai_output.evidence_required` | boolean | Yes | Output cần evidence gate hay không | Internal |
| `evidence_span.evidence_span_id` | uuid | Yes | Evidence location identity | Restricted |
| `evidence_span.raw_evidence_id` | uuid FK | No | Raw anchor nếu có | Restricted |
| `evidence_span.content_version_id` | uuid FK | No | Content version anchor | Internal |
| `evidence_span.normalized_data_id` | uuid FK | No | Parsed representation anchor | Internal |
| `evidence_span.location_type` | enum | Yes | full_item, char_range, html_selector, pdf_page, pdf_bbox, image_region, media_time | Internal |
| `evidence_span.page_no` | integer | No | Trang PDF/scan, >=1 | Internal |
| `evidence_span.char_start`/`char_end` | integer | No | Offset trong representation | Internal |
| `evidence_span.selector` | string(1000) | No | CSS/DOM/structural selector đã sanitize | Internal |
| `evidence_span.excerpt_hash` | hash | No | Hash excerpt, không thay raw | Restricted |
| `evidence_span.availability_state` | enum | Yes | available, raw_purged, location_invalid, unavailable | Internal |

## 7. Claim, Verification và Project

### 7.1 Claim và Verification

| Entity.field | Type | Required | Definition / source | Classification |
|---|---|---|---|---|
| `claim.claim_id` | uuid | Yes | Identity statement | Internal |
| `claim.record_version` | integer | Yes | Optimistic version của Claim identity | Internal |
| `claim.claim_type` | enum | Yes | project_name, address, developer, status, date, quantity, legal, application, other_schema | Internal |
| `claim.predicate` | string(200) | Yes | Thuộc tính được phát biểu | Internal |
| `claim.value_type` | enum | Yes | text, integer, decimal, money, date, timestamp, enum, boolean, location_ref | Internal |
| `claim_version.claim_version_id`/`claim_id`/`version_no` | uuid/uuid/integer | Yes | Version giá trị; append-only, unique claim+version | Internal |
| `claim_version.value_text`/`value_number`/`value_unit` | typed | Conditional | Giá trị typed; không dùng 0/empty cho unknown | Internal |
| `claim_version.value_date`/`value_timestamp` | date/timestamp_tz | Conditional | Mốc thời gian typed | Internal |
| `claim_version.scope_key` | string(300) | No | Phạm vi project/round/đối tượng áp dụng | Internal |
| `claim_version.valid_from/to` | timestamp_tz | No | Khoảng hiệu lực của giá trị, khác observed_at | Internal |
| `claim_version.source_reliability_snapshot` | enum/object bounded | Yes | Snapshot reliability/authority tại thời điểm claim | Internal |
| `claim_version.source_authority_snapshot` | enum/string | Yes | Chủ thể/thẩm quyền phát hành snapshot | Internal |
| `claim_version.content_version_id` | uuid FK | No | Provenance representation; có thể chỉ evidence span khi chưa có version | Restricted |
| `claim_version.version_state` | enum | Yes | proposed, active, superseded, rejected, disputed | Internal |
| `claim_project_subject`/`claim_event_subject`/`claim_round_subject` | typed FK | Yes theo subject | Liên kết subject explicit, versioned, có role/validity | Internal |
| `claim_legal_clause_subject.legal_clause_id` | uuid FK | No v0.2; Yes v0.4 | Delayed FK; v0.2 dùng legal_subject_key/evidence | Restricted |
| `claim_evidence.relation_type` | enum | Yes | supporting, conflicting, contextual, insufficient | Internal |
| `claim_evidence.claim_version_id`/`evidence_span_id` | uuid FK | Yes | Evidence phải cùng provenance chain/subject compatibility | Restricted |
| `verification.state` | enum | Yes | unverified, cross_checked, verified, officially_confirmed, conflicted, expired, rejected | Internal/Public label |
| `verification.rule_id` | string | No | Rule đã được phê duyệt | Internal |
| `verification.actor_type`/`actor_id` | enum/string | Yes | system_policy, user, reviewer, issuer_ref | Internal |
| `verification.decided_at` | timestamp_tz | Yes | Thời điểm quyết định | Internal |
| `verification.expires_at` | timestamp_tz | No | Hạn validity nếu có căn cứ | Internal |

### 7.2 ProjectRecord và child entities

| Entity.field | Type | Required | Definition / source | Classification |
|---|---|---|---|---|
| `project_record.project_id` | uuid | Yes | Stable candidate/canonical identity | Internal/Public projection |
| `project_record.record_scope` | enum | Yes | project, subproject, phase, building, block, site, unknown | Internal |
| `project_record.identity_state` | enum | Yes | candidate, pending_resolution, canonical, redirected, archived | Internal/Public label |
| `project_record.canonical_root_id` | uuid FK | No | Current root khi redirected | Internal |
| `project_record.official_verification_state` | enum | Yes | not_claimed, pending, confirmed, disputed | Public label; không suy từ role |
| `project_alias.alias_text` | text | Yes | Tên/mã gốc/biến thể | Public/Internal |
| `project_alias.normalized_alias` | text | Yes | Search/dedup normalized text | Internal |
| `project_alias.alias_type` | enum | Yes | official_name, local_name, abbreviation, former_name, code, source_name | Internal/Public |
| `project_alias.valid_from/to` | date/timestamp_tz | No | Lịch sử hiệu lực | Internal |
| `project_alias.is_preferred` | boolean | Yes | Preferred display trong scope/version | Public |
| `developer.developer_id` | uuid | Yes | Chủ đầu tư/nhà phát triển | Internal/Public |
| `developer.name` | string(500) | Yes | Tên theo nguồn/chuẩn | Public/Internal |
| `developer.normalized_name` | text | Yes | Search normalization | Internal |
| `developer.registration_ref` | string | No | Mã đăng ký nếu evidence có | Restricted |
| `location.location_id` | uuid | Yes | Location normalized identity | Internal/Public |
| `location.address_text` | text | Yes | Địa chỉ hiển thị/nguồn | Public/Internal |
| `location.province_code`/`district_code`/`ward_code` | string | Yes/province | Taxonomy code/version | Public/Internal |
| `location.latitude`/`longitude` | decimal | No | WGS84 coordinate | Public/Restricted tùy precision |
| `project_location.location_role` | enum | Yes | site, office, entrance, jurisdiction, mailing, historical | Public/Internal |
| `project_party.party_role` | enum | Yes | developer, investor, contractor, authority, operator, contact | Public/Internal |
| `project_party.valid_from/to` | date/timestamp_tz | No | Quan hệ theo thời gian | Internal |
| `project_resolution_proposal.resolution_state` | enum | Yes | proposed, accepted, rejected, needs_review, superseded | Internal |
| `project_resolution_proposal.risk_class` | enum | Yes | low, medium, high, critical | Internal |
| `project_resolution_proposal.feature_summary` | json_object_limited | Yes | Name/address/party/code signals có schema | Internal |
| `resolution_proposal_evidence.proposal_id`/`evidence_span_id` | uuid FK | Yes | Evidence typed cho proposal; không dùng evidence_ids list | Restricted |
| `resolution_candidate.match_role` | enum | Yes | primary, alternative, not_match | Internal |
| `resolution_candidate.rank_order` | integer | Yes | Thứ tự candidate | Internal |
| `project_link.link_type` | enum | Yes | merged_into, same_as, related_to, part_of, phase_of, building_of | Internal/Public relation |
| `project_link.state` | enum | Yes | proposed, active, reversed, conflict, expired | Internal |
| `project_link.effective_from/to` | timestamp_tz | No | Link history | Internal |
| `project_source_link.project_source_link_id` | uuid | Yes | Link SourceItem–ProjectRecord, độc lập Event/Claim | Internal |
| `project_source_link.project_id`/`source_item_id` | uuid FK | Yes | Many-to-many explicit relation | Internal |
| `project_source_link.mention_role` | enum | Yes | primary, secondary, context, quoted, conflicting, unknown | Internal |
| `project_source_link.link_state`/`display_policy` | enum | Yes | proposed, active, reversed, conflict; display: show, group, suppress_duplicate | Internal/Public |
| `project_source_link.evidence_span_id`/`verification_id`/`resolution_proposal_id` | uuid FK | No | Căn cứ/link decision nếu có | Restricted |
| `application_round_source_link.round_id`/`source_item_id` | uuid FK | Yes | Round–SourceItem explicit many-to-many | Internal |
| `application_round_source_link.mention_role`/`link_state` | enum | Yes | Role/state versioned; không suy ra từ project link | Internal |
| `project_profile_projection.display_name`/`project_code` | string | No | Read projection được chọn từ ClaimVersion | Public projection |
| `project_profile_projection.scale_sqm`/`unit_count`/`apartment_count` | decimal/integer | No | Quy mô, tổng số căn; null nếu chưa biết | Public projection |
| `project_profile_projection_claim.field_name`/`claim_version_id` | enum/uuid FK | Yes | Provenance typed cho từng field projection; không thay ClaimVersion | Internal |
| `project_price_projection.price_type` | enum | Yes | sale, rent, rent_to_own | Public projection |
| `project_price_projection.amount`/`currency_code`/`price_unit` | decimal/string/string | Yes | Giá trị và đơn vị: total, per_sqm, per_month... | Public projection |
| `project_price_projection.selected_claim_version_id` | uuid FK | Yes | ClaimVersion căn cứ | Internal/Public link |
| `construction_status_history.status` | enum | Yes | unknown, planned, approved, under_construction, suspended, completed, cancelled, disputed | Public label |
| `construction_status_history.source_recorded_at`/`correction_kind`/`supersedes_status_id` | timestamp_tz/enum/uuid FK | Conditional | Historical/correction/reopen, không ghi đè fact cũ | Internal |
| `project_legal_milestone.project_id` | uuid FK | Yes | Project scope của milestone | Internal/Public |
| `project_legal_milestone.milestone_type`/`applicability_state`/`milestone_state` | enum | Yes | Mốc cụ thể; applicability unknown/applicable/not_applicable; recorded/evidenced/verified/needs_review/corrected/superseded | Public/Internal |
| `project_legal_milestone.evidence_span_id`/`claim_version_id` | uuid FK | Conditional | Căn cứ v0.2; ít nhất một Claim/Evidence chain phù hợp, không cần LegalDocument/Clause | Restricted |
| `project_legal_milestone.verification_id`/`supersedes_milestone_id` | uuid FK | Conditional | Verification v0.2 và correction chain | Restricted |
| `project_legal_approval_state_history.approval_scope`/`approval_state` | enum/string | Yes | Scope cụ thể; unknown, under_review, supported, approved, partially_approved, disputed | Public label |
| `project_legal_approval_state_history.project_id`/`valid_from/to` | uuid FK/timestamp_tz | Yes/project+from | Project scope và hiệu lực của read state | Internal/Public |
| `project_legal_approval_state_history.basis_milestone_id`/`basis_claim_version_id` | uuid FK | Conditional | Căn cứ read state, không thay milestone | Internal |
| `application_round.round_code` | string(100) | Yes | Mã đợt trong project scope | Public/Internal |
| `application_round.title` | string(500) | Yes | Tên đợt | Public |
| `application_round.round_state` | enum | Yes | draft, announced, open, paused, closed, reopened, cancelled, archived | Public label |
| `application_round.open_at`/`close_at` | timestamp_tz | No | Thời gian mở/đóng nếu biết | Public |
| `application_round.source_evidence_id` | uuid FK | No | Evidence căn cứ | Restricted/Public link |
| `application_round_status_history.change_kind` | enum | Yes | initial, correction, extension, reopening, cancellation, late_ingestion | Internal |
| `application_round_status_history.supersedes_status_id`/`evidence_id`/`verification_id` | uuid FK | Conditional | Lịch sử status và căn cứ; không xóa close/open cũ | Restricted |

### 7.3 Event

| Entity.field | Type | Required | Definition / source | Classification |
|---|---|---|---|---|
| `event.event_id` | uuid | Yes | Event aggregate identity | Public/Internal |
| `event.project_id` | uuid FK | No | Project scope; candidate event có thể null tạm thời | Public/Internal |
| `event.event_type` | enum | Yes | announcement, construction, legal, application, change, other | Public |
| `event.identity_key` | hash/string | Yes | Deterministic grouping key theo policy | Internal |
| `event.lifecycle_state` | enum | Yes | proposed, active, disputed, reversed, archived | Internal/Public |
| `event_version.summary_text` | text | No | Summary có dẫn nguồn | Public/Internal |
| `event_version.occurrence_from/to` | timestamp_tz | No | Thời gian diễn biến, khác publish time | Public |
| `event_version.location_id` | uuid FK | No | Location scope | Public |
| `event_membership.source_item_id` | uuid FK | Yes | Source Item thành phần | Public/Internal |
| `event_membership.relation_role` | enum | Yes | primary, corroborating, conflicting, context | Internal |
| `event_membership.evidence_span_id` | uuid FK | No | Span chứng minh membership | Restricted |

## 8. Legal và Document Center

| Entity.field | Type | Required | Definition / source | Classification |
|---|---|---|---|---|
| `legal_document.legal_document_id` | uuid | Yes | Identity văn bản | Public/Internal |
| `legal_document.issuer_name` | string(500) | Yes | Cơ quan ban hành | Public |
| `legal_document.document_number` | string(200) | No | Số/ký hiệu nếu có | Public |
| `legal_document.document_type` | enum | Yes | law, decree, circular, decision, plan, notice, guidance, other | Public |
| `legal_document.jurisdiction` | string(200) | No | Phạm vi áp dụng/địa bàn | Public |
| `legal_version.version_label` | string(100) | Yes | Version/gốc/sửa đổi | Public |
| `legal_version.original_evidence_id` | uuid FK | Yes | Văn bản gốc/raw evidence | Restricted/Public link |
| `legal_version.issued_at` | timestamp_tz | No | Thời điểm ban hành | Public |
| `legal_version.effective_from/to` | timestamp_tz | No | Hiệu lực | Public |
| `legal_version.effectiveness_state` | enum | Yes | unknown, issued_not_effective, effective, suspended, expired, amended, superseded, annulled, disputed | Public label |
| `legal_version.extraction_state` | enum | Yes | not_started, extracted, ocr, partial, failed, reviewed | Internal |
| `legal_clause.clause_path` | string(200) | Yes | Điều/khoản/điểm path | Public |
| `legal_clause.text_original` | text | No | Text từ văn bản gốc/representation | Restricted/Public link |
| `legal_clause.text_extracted` | text | No | Extraction/OCR, không phải bản gốc | Internal/Public with label |
| `legal_clause.page_no` | integer | No | Trang/bằng chứng | Internal |
| `legal_relation.relation_type` | enum | Yes | amends, supplements, replaces, annuls, implements, references | Public |
| `legal_relation.evidence_id` | uuid FK | Yes | Evidence relation | Restricted |
| `legal_impact.impact_type` | enum | Yes | project, application_round, requirement, form, instruction, personal_tracker_candidate | Internal/Public warning |
| `legal_impact.project_id`/`round_id`/`requirement_reference_id` | uuid FK | Conditional | Explicit target; ít nhất một target hợp lệ, không dùng subject polymorphic | Internal |
| `legal_impact.analysis_layer` | enum | Yes | original, extracted, ai_interpreted, verified_conclusion | Public label |
| `legal_impact.impact_state` | enum | Yes | candidate, supported, needs_review, confirmed, rejected | Internal/Public |
| `document_requirement_reference.subject_scope` | enum | Yes | project, application_round, applicant_group, document_type, region | Public/Internal |
| `document_requirement_reference.subject_key` | string(300) | Yes | Stable contract key, not personal data by default | Internal |
| `document_requirement_reference.requirement_code` | string(100) | Yes | Mã yêu cầu | Public |
| `document_requirement_reference.requirement_state` | enum | Yes | added, changed, removed, unchanged, unknown | Public |
| `document_requirement_reference.interpretation_state` | enum | Yes | original, extracted, ai_interpreted, verified, needs_review | Public label |
| `document_requirement_reference.legal_clause_id` | uuid FK | Yes | Điều khoản căn cứ | Internal/Public link |
| `project_requirement_reference.requirement_reference_id`/`project_id` | uuid FK | Yes | Explicit requirement-to-project link | Internal/Public |
| `round_requirement_reference.requirement_reference_id`/`round_id` | uuid FK | Yes | Explicit requirement-to-round link | Internal/Public |
| `requirement_set.set_type` | enum | Yes | foundation, project_supplement, round_specific, region, other | Public |
| `requirement_set.version_no` | integer | Yes | Version requirement set | Public |
| `requirement_item.item_code` | string(100) | Yes | Mã item typed | Public |
| `requirement_item.item_type` | enum | Yes | document, form, declaration, evidence, instruction, note | Public |
| `requirement_item.mandatory_state` | enum | Yes | required, conditional, optional, unknown, not_applicable | Public |
| `requirement_item.sensitivity` | enum | Yes | public, personal, sensitive | Internal/Public label |
| `form.form_code`/`version_label` | string | Yes | Mã/phiên bản biểu mẫu | Public |
| `form.file_evidence_id` | uuid FK | No | File form nếu được phép lưu | Restricted/Public link |
| `instruction.content_text` | text | No | Hướng dẫn có source; tách AI interpretation | Public/Internal |
| `personal_application_tracker.user_id` | uuid FK | Yes | Chủ tracker | Personal |
| `personal_application_tracker.project_id`/`round_id` | uuid FK | Conditional | Scope của tracker | Personal |
| `personal_checklist_item.state` | enum | Yes | not_started, in_progress, ready, blocked, done, not_applicable | Personal |
| `personal_checklist_item.note` | text | No | Ghi chú riêng | Personal |
| `personal_checklist_item.due_date` | date | No | Hạn tự theo dõi | Personal |

## 9. Identity, Access và Notification

| Entity.field | Type | Required | Definition / source | Classification |
|---|---|---|---|---|
| `user.user_id` | uuid | Yes | Identity nội bộ | Personal/Internal |
| `user.external_subject` | string(300) | Yes, unique | Identity provider subject; không lưu credential | Personal/Restricted |
| `user.display_name` | string(300) | No | Tên hiển thị | Personal |
| `user.locale` | string(20) | Yes | Mặc định vi-VN | Internal |
| `user.account_state` | enum | Yes | active, suspended, deleted, pending | Restricted |
| `role.role_code` | string(100) | Yes, unique | Vai trò | Internal |
| `permission.permission_code` | string(150) | Yes, unique | Resource/action/scope permission | Internal |
| `role_permission.effect` | enum | Yes | allow, deny | Internal |
| `user_role.scope_key` | string(300) | No | Scope địa bàn/tài nguyên | Restricted |
| `watchlist.user_id` | uuid FK | Yes | Chủ watchlist | Personal |
| `watchlist.frequency` | enum | Yes | immediate, daily, weekly, manual | Personal |
| `watchlist.channel_policy` | json_object_limited | Yes | Kênh/tần suất schema-bounded | Personal |
| `watch_legal_document.legal_subject_key` | string(300) | Yes v0.3 | Subject key ổn định trước LegalDocument; không phải FK giả | Internal |
| `watch_legal_document.source_item_id` | uuid FK | No v0.3 | Căn cứ/entry source nếu có | Internal |
| `watch_legal_document.legal_document_id` | uuid FK | No v0.3; materialize v0.4 | Delayed relationship, không hard-FK trước Legal v0.4 | Internal |
| `watch_legal_document.link_state` | enum | Yes | proposed, active, unresolved, retired | Internal |
| `watch_project.watchlist_id`/`project_id` | uuid FK | Yes | Explicit project target | Personal/Internal |
| `watch_event.watchlist_id`/`event_id` | uuid FK | Yes | Explicit event target | Personal/Internal |
| `watch_region.watchlist_id`/`region_code` | uuid/string | Yes | Explicit region target | Personal/Internal |
| `watch_search_condition.watchlist_id`/`condition_schema_version` | uuid/string | Yes | Bounded typed search condition, không executable query tùy ý | Personal/Internal |
| `alert.alert_type` | enum | Yes | project_change, event, legal, round, source_health, system | Internal/Public |
| `alert.dedup_key` | hash/string | Yes | Key gộp cùng thay đổi | Internal |
| `alert.severity` | enum | Yes | info, warning, high, critical | Internal/Public |
| `alert.state` | enum | Yes | created, deduplicated, suppressed, acknowledged, closed | Internal |
| `alert.provenance_ref` | string/uuid | Yes | Source/event/legal/processing reference | Internal |
| `alert_occurrence.change_signature` | hash | Yes | Signature thay đổi | Internal |
| `notification_delivery.channel` | enum | Yes | in_app, email, webhook, other_approved | Personal/Restricted |
| `notification_delivery.delivery_state` | enum | Yes | pending, sending, sent, failed_retryable, failed_terminal, unknown_delivery, cancelled | Restricted |
| `notification_delivery.provider_ref` | string | No | ID external provider, không phải credential | Restricted |

## 10. Durable Execution, Review và Audit

| Entity.field | Type | Required | Definition / source | Classification |
|---|---|---|---|---|
| `logical_job.job_type` | enum | Yes | collection, parse, normalize, ai, resolve, merge, projection, alert, reconcile | Internal |
| `logical_job.idempotency_key` | string/hash | Yes, unique scope | Stable request identity | Internal |
| `logical_job.scope` | json_object_limited | Yes | Source/entry/item scope schema-bounded | Internal |
| `logical_job.priority` | enum | Yes | P0, P1, P2, normal | Internal |
| `logical_job.job_state` | enum | Yes | requested, queued, claimed, running, retry_waiting, partial, completed, cancelled, dead_letter | Internal |
| `execution.execution_key` | string/hash | Yes | Stable logical stage key; retry không đổi | Internal |
| `execution.attempt_no` | integer | Yes | Attempt sequence | Internal |
| `execution.execution_state` | enum | Yes | unclaimed, leased, running, completed, timed_out, cancelled, expired, stale | Persisted execution state; heartbeat/renewal là action trên running |
| `execution.external_attempt_ref` | string | No | API request/correlation ref | Restricted |
| `execution.deadline_at` | timestamp_tz | No | Execution deadline | Internal |
| `external_call_attempt.external_call_attempt_id` | uuid | Yes | Identity một lần gọi external | Restricted |
| `external_call_attempt.execution_id` | uuid FK | Yes | Execution sở hữu attempt | Internal |
| `external_call_attempt.call_kind` | enum | Yes | source_fetch, ai_inference, ocr, notification, backup | Internal |
| `external_call_attempt.provider`/`provider_request_key` | string/hash | Yes | Provider và idempotency/correlation key | Restricted |
| `external_call_attempt.timeout_at` | timestamp_tz | No | Deadline external call | Internal |
| `external_call_attempt.response_state` | enum | Yes | succeeded, failed, timeout, uncertain_delivery, cancelled, rate_limited | Restricted |
| `external_call_attempt.external_ref` | string | No | Provider response/request ID; không secret | Restricted |
| `external_call_attempt.cost_amount`/`currency` | decimal/string | No | Chi phí attempt nếu đo được | Restricted |
| `lease_scope.lease_scope_id`/`resource_scope_key` | uuid/string | Yes | Scope bảo vệ ổn định; mọi job cùng resource dùng chung | Internal |
| `lease_scope.current_execution_id`/`current_owner_id` | uuid/string | No | Owner hiện tại; cùng token/CAS khi protected write | Internal |
| `lease_scope.fencing_token` | integer | Yes | Tăng đơn điệu theo scope, không reset khi Execution mới | Internal |
| `lease_scope.lease_expires_at`/`record_version` | timestamp_tz/integer | Yes | Hạn lease và optimistic concurrency | Internal |
| `execution_lease.owner_id` | string | Yes | Worker/process owner | Internal |
| `execution_lease.fencing_token` | integer/hash | Yes | Token ngăn stale write | Internal |
| `execution_lease.lease_expires_at` | timestamp_tz | Yes | Hạn lease | Internal |
| `execution_lease.last_heartbeat_at` | timestamp_tz | Yes | Heartbeat gần nhất | Internal |
| `execution_lease.lease_state` | enum | Yes | active, expired, released, revoked, stale | Persisted lease state; fencing token bảo vệ mutation |
| `stage_transition.stage_name` | enum | Yes | parse/normalize/ai/... | Internal |
| `stage_transition.current_state` | enum | Yes | blocked, ready, running, succeeded, failed_retryable, needs_review, dead_letter | Persisted current stage state |
| `stage_transition.readiness_condition` | json_object_limited | Yes | Input/policy prerequisites | Internal |
| `stage_transition.input_refs`/`output_refs` | json_object_limited | Yes | Typed references | Internal |
| `stage_transition.record_version` | integer | Yes | CAS cho current stage projection | Internal |
| `stage_transition_history.stage_transition_id`/`sequence_no` | uuid/integer | Yes | Append-only lịch sử mọi transition; unique stage+sequence | Internal |
| `stage_transition_history.from_state`/`to_state`/`attempt_no` | enum/integer | Yes | State change và attempt | Internal |
| `stage_transition_history.actor_execution_id` | uuid FK | No | Execution gây transition | Internal |
| `consumer_receipt.consumer_name`/`message_key` | string/hash | Yes, unique pair | Idempotency receipt của consumer | Internal |
| `consumer_receipt.outbox_intent_id`/`consumer_state` | uuid FK/enum | No/Yes | Intent và processed/failed state | Internal |
| `consumer_receipt.result_ref`/`processed_at` | string/uuid/timestamp_tz | No/Yes | Kết quả side effect và thời điểm | Internal |
| `outbox_intent.intent_key` | string/hash | Yes, unique | Durable delivery identity | Internal |
| `outbox_intent.event_type` | string | Yes | Domain event/job intent | Internal |
| `outbox_intent.ordering_scope`/`sequence_no` | string/integer | Yes | Thứ tự logic của intent | Internal |
| `outbox_intent.depends_on_intent_id` | uuid FK | No | Dependency trước khi dispatch | Internal |
| `outbox_intent.delivery_state` | enum | Yes | pending, delivering, delivered, retry_waiting, failed | Internal |
| `outbox_intent.next_attempt_at` | timestamp_tz | No | Backoff schedule | Internal |
| `checkpoint_ledger.collection_cursor` | json_object_limited | No | Source cursor; not AI watermark | Internal |
| `checkpoint_ledger.processing_watermark` | string/time | No | Downstream processed marker | Internal |
| `checkpoint_ledger.coverage_state` | enum | Yes | covered, gap, partial, blocked | Internal |
| `checkpoint_item.stable_item_key` | string/hash | Yes | Source item/locator key | Internal |
| `checkpoint_item.disposition` | enum | Yes | observed, queued, failed_retryable, needs_review, dead_letter, not_found, blocked | Internal |
| `checkpoint_item.stage_ready_state` | enum | Yes | not_ready, ready, running, completed | Internal |
| `checkpoint_item.unresolved_gap` | boolean | Yes | Gap chưa được disposition; không được che khi advance | Internal |
| `checkpoint_item.current_observation_id`/`current_content_version_id` | uuid FK | No | Projection hiện tại của cùng stable item | Internal |
| `checkpoint_item_disposition.checkpoint_item_id`/`collection_run_id` | uuid FK | Yes | History của item qua nhiều run | Internal |
| `checkpoint_item_disposition.observation_id`/`content_version_id` | uuid FK | No | Identity/version quan sát tại disposition | Internal |
| `checkpoint_item_disposition.disposition`/`stage_state` | enum | Yes | Kết quả item và stage | Internal |
| `checkpoint_item_disposition.previous_disposition_id` | uuid FK | No | Chuỗi lịch sử correction/retry | Internal |
| `dlq_entry.error_code` | string(100) | Yes | Typed terminal failure | Internal |
| `dlq_entry.retry_eligibility` | enum | Yes | retryable, manual_only, permanent, unknown | Internal |
| `reconciliation_item.anomaly_type` | enum | Yes | orphan_blob, metadata_without_blob, missing_stage_intent, uncertain_delivery, coverage_gap | Internal |
| `reconciliation_item.state` | enum | Yes | open, repairing, resolved, quarantined, rejected | Internal |
| `review_task.task_type` | enum | Yes | source, project_resolution, claim, event, legal, merge, privacy, security, correction | Restricted |
| `review_task.risk_class` | enum | Yes | low, medium, high, critical | Restricted |
| `review_task.state` | enum | Yes | created, queued, assigned, in_review, awaiting_evidence, decided, escalated, expired, cancelled | Restricted |
| `review_task_project.review_task_id`/`project_id` | uuid FK | Yes | Explicit project review subject | Restricted |
| `review_task_claim.review_task_id`/`claim_id` | uuid FK | Yes | Explicit claim review subject | Restricted |
| `review_task_source.review_task_id`/`source_id`/`entry_point_id` | uuid FK | Yes/task+source | Explicit source/access review subject | Restricted |
| `review_task_event.review_task_id`/`event_id` | uuid FK | Yes | Explicit event review subject | Restricted |
| `review_task_legal.review_task_id`/`legal_version_id`/`legal_impact_id` | uuid FK | Yes/task + one legal target | Explicit legal review subject | Restricted |
| `review_task_merge.review_task_id`/`merge_operation_id` | uuid FK | Yes | Explicit merge/relink review subject | Restricted |
| `review_decision.decision` | enum | Yes | accept, reject, correct, split, merge, unmerge, defer | Restricted |
| `merge_operation.operation_type` | enum | Yes | merge, unmerge, relink, rebuild_projection | Internal |
| `merge_operation.context_type` | enum | Yes | project, event, claim_link, document_link | Internal |
| `merge_operation.source_project_id`/`target_project_id` | uuid FK | Conditional | Typed project source/target pair | Internal |
| `merge_operation.source_event_id`/`target_event_id` | uuid FK | Conditional | Typed event source/target pair | Internal |
| `merge_operation.state` | enum | Yes | requested, validated, running, partial, needs_review, completed, reversed, failed | Internal |
| `link_operation.link_kind` | enum | Yes | project_link, event_membership, claim_evidence, legal_impact, requirement_link | Internal |
| `project_link_operation.link_operation_id`/`project_link_id` | uuid FK | Yes | Explicit project link target | Internal |
| `project_source_link_operation.link_operation_id`/`project_source_link_id` | uuid FK | Yes | Explicit SourceItem–Project target; relink/reclassify/reverse | Internal |
| `application_round_source_link_operation.link_operation_id`/`round_source_link_id` | uuid FK | Yes | Explicit SourceItem–Round target | Internal |
| `event_membership_operation.link_operation_id`/`event_membership_id` | uuid FK | Yes | Explicit event membership target | Internal |
| `claim_evidence_operation.link_operation_id`/`claim_evidence_id` | uuid FK | Yes | Explicit claim evidence target | Internal |
| `claim_subject_operation.link_operation_id` + one typed subject FK | uuid FK | Yes | Project/Event/Round/Legal subject operation; exactly one child target | Internal |
| `legal_impact_operation.link_operation_id`/`legal_impact_id` | uuid FK | Yes | Explicit legal impact target | Internal |
| `requirement_reference_operation.link_operation_id` + one typed reference FK | uuid FK | Yes | Explicit requirement link target | Internal |
| `link_operation.result_state` | enum | Yes | pending, applied, skipped_review, failed, reversed | Internal |
| `audit_log.actor_type`/`actor_id` | enum/string | Yes/type | user, worker, policy, system | Restricted |
| `audit_log.operation` | enum/string | Yes | create, update, verify, merge, unmerge, access, export, purge, retry, pause | Restricted |
| `audit_log.aggregate_type`/`aggregate_id` | enum/uuid | Yes | Whitelist aggregate type + ID; không là business FK generic | Restricted |
| `audit_log.before_ref`/`after_ref` | string/uuid | No | Version/snapshot reference | Restricted |
| `audit_log.occurred_at` | timestamp_tz | Yes | Audit event time | Restricted |

## 11. Controlled vocabularies tối thiểu

Đây là nguồn định nghĩa chuẩn cho enum dùng trong bốn tài liệu domain. State diagram quy định transition, còn database catalog chỉ mapping persistence.

| Vocabulary | Giá trị định hướng | Ghi chú |
|---|---|---|
| `verification_state` | `unverified`, `cross_checked`, `verified`, `officially_confirmed`, `conflicted`, `expired`, `rejected` | Official chỉ do policy/evidence phù hợp |
| `project_verification_state` | `unverified`, `cross_checked`, `verified`, `officially_confirmed`, `conflicted`, `expired`, `rejected` | Chiều xác minh project; không đồng nghĩa `project_identity_state` |
| `claim_verification_state` | `unverified`, `cross_checked`, `verified`, `officially_confirmed`, `conflicted`, `expired`, `rejected` | Chiều xác minh claim/version |
| `qualification_decision_state` | `candidate`, `assessing`, `approved`, `rejected`, `needs_review` | SourceQualification; access/terms là field/action riêng |
| `source_access_state` | `unknown`, `accessible`, `access_limited`, `permission_lost`, `fetch_error`, `blocked`, `unavailable` | Không đồng nhất unavailable với deleted |
| `content_state` | `not_observed`, `observed`, `unchanged`, `changed`, `unavailable_or_deleted`, `deleted_confirmed` | Deleted cần evidence cơ chế nguồn |
| `availability_state` | `available`, `partial`, `raw_unavailable`, `purged` | Raw purge không xóa provenance |
| `classification` | `public`, `internal`, `restricted`, `personal`, `secret_excluded` | Secrets không vào repository/raw/log |
| `unknown_state` | `unknown`, `missing`, `conflicting`, `not_applicable` | Không dùng 0/empty thay thế |
| `risk_class` | `low`, `medium`, `high`, `critical` | Chỉ policy được phê duyệt quyết định routing |
| `source_lifecycle_state` | `candidate`, `assessing`, `active`, `paused`, `rejected`, `retired` | Source activation lifecycle |
| `project_identity_state` | `candidate`, `pending_resolution`, `canonical`, `redirected`, `archived` | Không đồng nghĩa official verification |
| `official_verification_label` | `not_claimed`, `pending`, `confirmed`, `disputed` | Read label của project; không thay `project_verification_state`/Claim Verification |
| `processing_stage_state` | `blocked`, `ready`, `running`, `succeeded`, `failed_retryable`, `needs_review`, `dead_letter` | Stage readiness/execution state |
| `execution_state` | `unclaimed`, `leased`, `running`, `completed`, `timed_out`, `cancelled`, `expired`, `stale` | Execution lifecycle; renewal không phải state |
| `lease_state` | `active`, `expired`, `released`, `revoked`, `stale` | Lease ownership lifecycle |
| `merge_operation_state` | `requested`, `validated`, `running`, `partial`, `needs_review`, `completed`, `reversed`, `failed` | Merge/unmerge/relink |
| `application_round_state` | `draft`, `announced`, `open`, `paused`, `closed`, `reopened`, `cancelled`, `archived` | Extension/correction là history operation |
| `legal_milestone_state` | `recorded`, `evidenced`, `verified`, `needs_review`, `corrected`, `superseded` | Mốc project, không phải hiệu lực văn bản |
| `project_approval_state` | `unknown`, `under_review`, `supported`, `approved`, `partially_approved`, `disputed` | Theo approval scope |
| `legal_effectiveness_state` | `unknown`, `issued_not_effective`, `effective`, `suspended`, `expired`, `amended`, `superseded`, `annulled`, `disputed` | Chỉ LegalVersion |
| `review_task_state` | `created`, `queued`, `assigned`, `in_review`, `awaiting_evidence`, `decided`, `escalated`, `expired`, `cancelled` | Bắt đầu v0.2; v0.1 dùng DLQ/Reconciliation |
| `alert_state` | `created`, `deduplicated`, `suppressed`, `acknowledged`, `closed` | Suppress không xóa change |
| `delivery_state` | `pending`, `sending`, `sent`, `failed_retryable`, `failed_terminal`, `unknown_delivery`, `cancelled` | Không exactly-once external |
| `source_item_link_state` | `proposed`, `active`, `reversed`, `conflict`, `expired` | ProjectSourceLink/RoundSourceLink |
| `display_policy` | `show`, `group`, `suppress_duplicate` | Chỉ projection/newsfeed, không purge data |
| `link_operation_result_state` | `pending`, `applied`, `skipped_review`, `failed`, `reversed` | State của từng typed link operation, khác `merge_operation_state` |
| `confidence` | optional signal only | Không tự chuyển verification state; không đặt threshold tùy tiện |

## 12. Data quality rules

1. Field được derive phải có `source_evidence_id`/`evidence_span_id` hoặc `derived_from_processing_run_id`.
2. AI interpretation luôn có `analysis_layer=ai_interpreted`; không ghi vào field `original`.
3. Official/verified label phải truy được Claim/Verification/Evidence và actor/policy.
4. Raw hash và normalized hash phải ghi rõ representation; normalized tương đương không tự merge source item.
5. `source_item_id`, `content_version_id`, `observation_id` nullable theo đúng stage; không tạo UUID giả để che missing identity.
6. `EvidenceSpan`, `RawEvidence`, `ContentVersion` và `NormalizedData` phải cùng provenance chain; ClaimEvidence chỉ nhận span tương thích với ClaimVersion subject/source link.
7. Observation→ContentVersion chỉ qua `observation_content_link` có processing run/audit; không sửa historical Observation.
8. Tọa độ, diện tích, tiền, thời gian và số lượng phải có unit/timezone/context khi applicable.
9. Các list trong `json_object_limited` phải có schema version, size limit và không chứa foreign key nghiệp vụ duy nhất.
10. PII không được dùng làm public search key nếu chưa có purpose/access policy.
11. Purge/raw unavailable phải làm UI hiển thị giới hạn truy cập; provenance tối thiểu giữ source/locator/time/hash/availability, không tuyên bố nội dung còn đọc được.
12. Mọi migration vocabulary phải giữ mapping cũ và audit version.

## 13. Phân kỳ data dictionary

| Phiên bản | Dictionary/schema bắt buộc |
|---|---|
| v0.1 | Source/EntryPoint/Policy/Qualification, Raw/SourceItem/Observation/ContentVersion, Collection/Processing tối thiểu, Normalized common fields, Job/Execution/Lease/Stage/Outbox/Checkpoint/DLQ/Reconciliation, User/Auth/Audit |
| v0.2 | AI/EvidenceSpan/Claim/Verification, Project/alias/location/party/resolution/link/status/round, ProjectLegalMilestone/ProjectLegalApprovalState bằng Claim/Evidence/Verification, Event/merge/review |
| v0.3 | Watchlist/Alert/Occurrence/Delivery/source health |
| v0.4 | Legal document/version/clause/relation/impact/RequirementReference; materialize delayed LegalDocument/LegalClause/watch links |
| v0.5 | RequirementSet/Item/Form/Instruction/PersonalTracker/Checklist |
| v1.0 | Retention/export/accessibility/operational metrics hoàn chỉnh theo phê duyệt |

Đây là data dictionary logic, không phải physical schema hoặc migration.
