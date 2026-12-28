# POC-04 Report — Transactional Outbox, Crash Recovery & Idempotent Consumer

## Kết luận

POC-04 experimental vertical slice **PASS có điều kiện trên MacBook Air M3 ARM64** với Docker native ARM64, Python 3.12, PostgreSQL 19 thật, volume dedicated và hard-crash subprocess tests.

- POC-01 final regression: **63 tests PASS**.
- POC-03 regression: **19 tests PASS**.
- POC-04 remediation suite: **28 tests PASS**; crash matrix **A–J: 10/10 PASS**.
- Alembic downgrade `head -> base -> head`: **PASS**.
- `uv lock --check`: **PASS**.
- `git diff --check`: **PASS**.

Đây là bằng chứng experimental, không phải production application, exactly-once transport hay benchmark VPS. Kết quả Linux x86-64 bên dưới là historical evidence; Gate A reconciliation hiện tại chạy lại source integrated trên Docker cached images `linux/arm64`, không suy diễn thành Linux x86-64 validation. Fresh Docker rebuild hiện bị **BLOCKED** ở Docker Desktop digest/credential resolution sau khi resolve base digest; không gọi đây là fresh-build PASS. Không live collect, không gọi API có phí hoặc dùng broker ngoài.

## Gate A reconciliation update — 2026-12-28

- Remote commit `9de159e` đã có trong ancestry của integration branch, vì vậy không cherry-pick lặp. Hai regression watermark mới (`tampered scope association` và `success without durable outbox`) được giữ nguyên và chạy lại; POC-04 integrated suite đạt **28/28 PASS** trên PostgreSQL 19 native ARM64.
- Các validation path observation/source-item/content-version/link, association integrity, outbox delivery, consumer receipt và protected mutation vẫn là POC-04 contract; chúng tương thích với bridge canonical của POC-05 Mac.
- Không thay đổi migration history POC-04 trong reconciliation. POC-05 giữ migration chain riêng; các giới hạn migration POC-04 historical bên dưới vẫn còn hiệu lực.

## 1. Lịch sử preflight và phạm vi

| Mốc | POC-01 | POC-03 | Ghi chú |
|---|---:|---:|---|
| Ubuntu remediation | 45 | 19 | Historical checkpoint; không chạy lại trong remediation này |
| Mac handoff | 49 | 19 | Historical theo baseline report |
| Mac POC-01 final targeted remediation | 61 | 19 | Regression hiện tại của POC-01/03 |
| POC-04 trước remediation này | 10 | — | Historical baseline của POC-04 |
| POC-04 final remediation historical | 26 | — | Mac ARM64; kết quả trước independent review |
| POC-04 independent review remediation | 28 | 10/10 | Historical Codex Cloud Linux x86-64 host; PostgreSQL 19 container |
| Gate A integrated ARM64 regression | 63 | 19 | Docker cached ARM64 images + PostgreSQL 19; POC-04 source integrated |

Các kết quả historical và current được phân biệt theo platform. Cloud x86-64 là host-native test run; Docker test-image build chưa hoàn tất do lỗi certificate của môi trường.

## 2. Architecture và transaction boundary

POC-04 reuse `noxh-poc-01-collection` cho `LocalFilesystemRawEvidenceStore` và `noxh-poc-03-persistence` cho Source/Observation/RawEvidence/ContentVersion/NormalizedData qua path dependency. Không copy toàn bộ collection hoặc persistence code.

```text
filesystem raw write
        |
        v
PostgreSQL transaction:
  RawEvidence + Observation + ContentVersion/link
  + processing_intent + intent_observation + outbox_message
        |
        v
outbox scanner -> consumer transaction:
  NormalizedData mutation + consumer_receipt + intent success
        |
        v
separate processing watermark update
```

Filesystem và PostgreSQL không có distributed transaction. Raw write trước DB transaction có thể để lại orphan; reconciliation chỉ phân loại và giữ evidence. Crash trong DB transaction rollback toàn bộ RawEvidence/Observation/ContentVersion/link/intent/association/outbox.

## 3. Findings và remediation

### 3.1 Stable execution identity — P1

**Root cause:** logical execution key trước đó trộn provenance của Observation/collection run vào protected processing identity và không có mapping đầy đủ cho cùng content qua nhiều Observation. Điều này tạo xung đột giả khi replay, HTTP 304, A → B → A, đổi URL nhưng giữ native ID hoặc đổi entry point/mode.

**Remediation:**

- `logical_execution_key` v2 là hash bounded của namespace, source, stable item identity, ContentVersion, stage, processor và normalizer version; không chứa delivery attempt, Observation ID, collection run, entry point hoặc mode.
- `intent_observation` giữ association cho từng Observation/run/entry point/mode/stage/content link; lịch sử Observation không bị gộp mất.
- `stage_key` được lưu trên association để watermark scope không đọc nhầm stage khác.
- Replay cùng logical Observation giữ timestamp immutable gốc; Observation mới chỉ được tạo khi observation key mới.
- Raw storage fixture namespace theo source; DB lookup ràng buộc `source_id` và raw hash.
- Stable item key có thể dài; execution key vẫn hash bounded, không overflow.

**Regression:** same-run replay; cross-run unchanged content; A → B → A; URL đổi cùng native ID; nhiều entry point/mode; long stable item key; POC-01 HTTP 304/conditional representation suites.

### 3.2 Processing watermark — P1

**Root cause:** watermark trước đó có thể suy diễn coverage từ row lịch sử hoặc thiếu intent, không biểu diễn rõ latest disposition theo source/entry point/mode/stage/stable item.

**Remediation:**

- Resolution group theo stable source-item identity và chọn association/latest disposition mới nhất trong scope.
- Pending, failed, unresolved, thiếu receipt hoặc thiếu intent đều giữ `partial`/`unresolved_gap=true`; thiếu intent không phải bằng chứng complete.
- `last_observation_at` và completed intent marker lấy từ association mới nhất, còn `last_completed_at` giữ execution completion timestamp độc lập; hai ordering này không bị đồng nhất. Replay intent cũ không regress watermark.
- Consumer commit trước watermark update vẫn có đường recovery: reconciliation phát hiện `ack_without_watermark`, replay/advance cập nhật lại watermark.
- Collection checkpoint của POC-01 vẫn độc lập với processing watermark POC-04.
- Failure history giữ nguyên; retry thành công đóng các record retryable `open -> resolved`, immutable conflict giữ `needs_review`.

**Regression:** pending sau covered watermark; ACK nhưng watermark chưa update; old intent replay; historical A failure → A success → run B; missing intent; stale covered watermark.

### 3.3 Failure recovery và fairness — P1/P2

**Root cause:** scanner có nguy cơ lặp mãi item lỗi đầu tiên và không phân biệt lỗi có thể retry với immutable payload conflict.

**Remediation:**

- `retry_eligible_at` và attempt metadata chỉ cho retry lỗi retryable.
- `pending`/`dispatched`/failed-eligible được scanner chọn theo thứ tự; failed không retryable bị defer tới review/reconciliation.
- `IncompatiblePayloadError`/`ValueError` tạo failure `needs_review`, không mặc định retry.
- Item A permanently failing không chặn item B; failure history không bị xóa.
- Không thêm scheduler production, lease, fencing hoặc concurrent ownership engine.

**Regression:** A immutable conflict không retry, B vẫn processed/acked; transient failure được retry và failure disposition chuyển resolved.

### 3.4 Consumer integrity — P1/P2

Consumer validate trước business mutation:

- envelope phải khớp durable outbox và intent identity;
- recompute `input_hash` từ normalized input thực tế;
- kiểm tra source/entry/run/mode/stable item/Observation/ContentVersion/link/stage/processor/normalizer;
- kiểm tra provenance chain Observation → content link → ContentVersion/source item;
- payload tampered giữ hash cũ bị reject trước `NormalizedData` mutation;
- `NormalizedData` mutation, consumer receipt và intent success commit cùng transaction;
- duplicate delivery trả `duplicate_noop`, payload incompatible bị reject.

### 3.5 Reconciliation — P1/P2

Reconciler hiện phát hiện:

- orphan raw blob/metadata;
- missing/corrupt raw theo hash/size;
- raw purged hợp lệ không bị quy thành missing/corrupt; DB/file lifecycle mismatch có finding riêng `raw_purged_lifecycle_mismatch`;
- succeeded Observation thiếu processing intent;
- processing intent thiếu outbox;
- committed pending/failed intent chưa dispatch;
- dispatched không có receipt;
- ACK không có receipt;
- succeeded intent không có receipt;
- receipt/protected mutation incompatibility;
- stale covered watermark, unresolved checkpoint gap và ACK/receipt nhưng thiếu watermark.

Recovery không tự tạo fake evidence/receipt/success, không silently restore purged raw và không tự xóa orphan.

### 3.6 Independent technical review — P1

Review đối kháng trên checkout `cdf8139` phát hiện watermark path có thể tạo `covered` giả nếu `intent_observation` bị sửa lệch scope/provenance hoặc nếu `poc04_outbox_message` bị mất sau khi consumer đã commit. Implementation cũ chỉ kiểm tra `intent_state=succeeded` và sự tồn tại của receipt; không kiểm tra association với Observation/ContentVersion/link, outbox delivery state hoặc protected mutation.

**Root cause:** điều kiện coverage trong `_scope_resolution()` quá yếu và `advance_processing_watermark()` sử dụng trực tiếp scope của association mà không preflight chain.

**Remediation:**

- Xác minh association khớp Observation, CollectionRun/mode, Source Item, ContentVersion và ObservationContentLink; vẫn cho phép replay association hợp lệ từ entry point/run khác.
- Chỉ coi item hoàn tất khi intent không còn gap, outbox còn durable ở `dispatched`/`acked`, receipt immutable khớp và `NormalizedData` khớp payload/content version.
- Từ chối advance khi association bị tamper; missing outbox tạo `partial/unresolved`, không tạo `covered`.
- Thêm regression tests cho tampered scope association và success không còn outbox.

Kết quả sau remediation: **28 tests PASS**, bao gồm toàn bộ crash matrix và 2 regression mới. Independent review đạt **PASS có điều kiện** trong phạm vi experimental; các giới hạn migration/production được nêu ở mục 7 vẫn còn hiệu lực.

## 4. Crash matrix expected/actual

Chi tiết ở [`FAILURE_INJECTION_MATRIX.md`](FAILURE_INJECTION_MATRIX.md). Boundary quan trọng dùng `os._exit(70)` trong subprocess; process cha đọc durable state sau khi process con chết.

| Scenario | Expected invariant | Actual |
|---|---|---|
| A trước raw write | Không raw/DB metadata | PASS |
| B sau raw write trước metadata | Raw orphan phát hiện, không tự tạo metadata | PASS |
| C trong metadata transaction | Rollback toàn bộ RawEvidence/Observation/intent/outbox/receipt | PASS |
| D sau metadata/outbox commit trước dispatch | Child sở hữu commit; intent pending không mất | PASS |
| E sau dispatch trước consumer handoff | Redelivery tiếp tục được | PASS |
| F trước consumer mutation | Không giả vờ success | PASS |
| G sau mutation trước receipt/commit | Mutation và receipt cùng rollback | PASS |
| H sau consumer commit trước ACK | Duplicate no-op, protected mutation không lặp | PASS |
| I trước watermark update | Receipt durable nhưng watermark absent; replay recovery | PASS |
| J restart với nhiều unresolved intents | Scanner drain cả hai intent, không lặp một scenario E | PASS |

Kết quả crash matrix: **10/10 PASS**.

## 5. Automated validation và metrics

| Hạng mục | Actual |
|---|---|
| Historical host/runtime | MacBook Air M3 ARM64; Python 3.12; Docker native ARM64 |
| Current host/runtime | Codex Cloud Linux x86-64; Python 3.12.14; Docker server `29.9.2` amd64 |
| Current database | PostgreSQL 19 thật trong container; dedicated port `55434` |
| Fresh Docker test-image build | **BLOCKED**: Docker Desktop treo ở digest/credential resolution sau khi resolve base digest; không gọi cached-image validation là fresh-build PASS |
| Dedicated DB guard | Parsed URL; database `noxh_poc04`, user `poc04`, explicit opt-in |
| POC-01 | 63 PASS |
| POC-03 | 19 PASS |
| POC-04 | 28 PASS |
| Migration | `downgrade base` rồi `upgrade head`: PASS |
| Lockfile | `uv lock --check`: PASS cho POC-01/03/04/05; integrated source được chép vào Python 3.12 ARM64 containers |
| Live collection | Không chạy |
| Lost durable intent | 0 trong crash/atomicity assertions |
| Duplicate protected mutation | 0 trong duplicate/crash assertions |
| Duplicate consumer no-op | Quan sát được trong H/I và replay tests |
| Permanent failure starvation | 0; B processed sau A `needs_review` |
| Recovery success/failure | 10/0 crash scenarios |
| Recovery latency, outbox lag, CPU/RSS, DB/raw growth | Chưa đo độc lập; không suy diễn production benchmark |

## 6. Quyết định công nghệ

PostgreSQL 19 + SQLAlchemy Core + psycopg cung cấp transaction/constraint thật và reuse POC-03. Alembic reuse POC-03 baseline rồi tạo POC-04 tables. `uv.lock` và Docker Compose phục vụ native ARM64 reproducibility. Không thêm broker vì PoC chỉ chứng minh durable intent, at-least-once handoff và idempotent consumer.

## 7. Giới hạn còn lại

- Final POC-04 test suite đã chạy trên Linux x86-64 host với PostgreSQL thật; Docker test-image build còn BLOCKED bởi certificate môi trường nên chưa có Docker-image acceptance cho x86-64.
- Chưa có broker, distributed queue, production scheduler hoặc production-scale concurrent checkpoint ownership trong phạm vi POC-04.
- Filesystem/DB không có distributed transaction; raw restore policy và orphan cleanup automation chưa có.
- Không có production parser sandbox/OCR/live collection/API có phí/VPS benchmark.
- PostgreSQL trust authentication và synthetic fixtures chỉ phù hợp PoC loopback.
- Migration technical debt được ghi nhận: 0001/0002 hiện phụ thuộc live SQLAlchemy metadata (`create_all`/`drop_all`), còn downgrade 0003 là compatibility no-op vì schema compatibility đã được đưa vào base experimental metadata. Đây chỉ là giới hạn migration của PoC; production scaffolding sau này phải dùng immutable versioned migration DDL.

## 8. Danh sách file thay đổi

POC-01 preflight: `experiments/poc-01-collection/src/poc01_collection/pipeline.py`, `tests/conftest.py`, `tests/test_collection_pipeline.py`, `POC_REPORT.md`.

POC-04 remediation: `src/poc04_outbox/core.py`, `tests/test_reconciliation_checkpoint.py`, `POC_REPORT.md`.

POC-04 remediation kết thúc ở independent review acceptance; POC-05 đã được triển khai sau đó tại [`../poc-05-job-queue/`](../poc-05-job-queue/) theo dependency của Gate A. POC-05 có report và evidence riêng; nội dung POC-04 ở đây không mở rộng phạm vi sang queue/lease production.
