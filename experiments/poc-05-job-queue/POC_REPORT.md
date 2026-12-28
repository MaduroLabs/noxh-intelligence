# POC-05 Report — Job Queue, Concurrent Claim, Lease/Fencing & Checkpoint

## 1. Phạm vi và quyết định dừng

POC-05 kiểm chứng thin slice PostgreSQL-backed queue trên PostgreSQL 19, SQLAlchemy Core, psycopg, Alembic, uv và Docker Compose. Không triển khai production scheduler/application, broker, Redis/Kafka/RabbitMQ, lease/fencing service phân tán, VPS hay live collection. Không thay đổi Product/Research/Architecture/Domain Baseline và không chạy Ubuntu x86-64.

Gate A đã chọn **implementation Mac local làm canonical** theo manual architecture decision đã phê duyệt. Remote delivery branch chỉ được giữ ancestry và các remediation POC-04 tương thích; remote POC-05 queue implementation không được giữ song song.

Technology decision chi tiết ở [`QUEUE_DECISION.md`](QUEUE_DECISION.md): chọn queue PostgreSQL tối thiểu để kiểm chứng invariant domain; không thêm Procrastinate vì nó không loại bỏ nhu cầu fencing/protected-state/provenance/watermark layer của NOXH.

## 2. Preflight

- HEAD trước khi làm: `cdf8139` — checkpoint POC-04 đã commit/push.
- Working tree sạch trước khi tạo workspace.
- `stash@{0} backup/mac-before-sync-20261217` được giữ nguyên, không apply.
- Không tìm thấy `AGENTS.md` trong repository.
- Đã đọc POC plan, tech stack proposal/evaluation, architecture/data pipeline/ADR, domain/database baseline và source/report/runbook POC-01/03/04.

### Gate A reconciliation preflight — 2026-12-28

- Integration branch: `sync/mac-remote-reconcile-20261228`, bắt đầu từ remote delivery HEAD `a2781f3`; commit `9de159e` đã có trong ancestry.
- POC-05 Mac canonical được đưa vào integration worktree mà không sửa workspace Mac gốc; recovery checkpoint `d9a556ef6c96e708d64f358d3e2cf4af8082b082` và các stash cũ được giữ nguyên.
- Remote POC-05 migrations `0001_poc03_baseline -> 0002_poc05_job_queue` có schema khác với Mac chain `0001_poc05_job_queue -> 0002_association_and_coverage -> 0003_association_resource_scope -> 0004_bridge_intent_cardinality`; không có automatic in-place migration giữa hai history.

## 3. Architecture và transaction boundary

### Durable identity

`logical_key` là SHA-256 digest bounded của namespace, source item, content hash, stage, processor version và normalizer version. Nó không chứa delivery attempt, entry point, mode, collection run hoặc observation timestamp. Vì vậy cùng content qua collection run/entry point/mode hợp lệ có thể reuse execution identity; provenance được lưu trong `job_association`, POC-04 bridge và checkpoint scope.

`execution` là attempt cụ thể. `lease_scope` là resource ownership scope riêng; `fencing_token` tăng monotonic theo scope và không reset khi retry. Stable item key dài không làm overflow key vì chỉ digest đi vào key bounded.

### Transaction boundary

1. `enqueue_job()` insert logical job idempotently, tạo lease scope/checkpoint scope và optional bridge tới POC-04 intent/outbox trong PostgreSQL transaction.
2. `claim_one()` dùng PostgreSQL `clock_timestamp()` tại boundary ownership, `FOR UPDATE SKIP LOCKED`, rồi lock resource scope; claim tạo execution + execution lease cùng transaction.
3. `heartbeat()` và protected consumer lock scope, kiểm tra owner/execution/token/expiry/cancellation trong cùng transaction.
4. Consumer recompute input hash từ actual immutable input, validate logical key, version và provenance trước khi ghi protected mutation.
5. Protected mutation, receipt, checkpoint item disposition và POC-04 ACK (nếu bridge hợp lệ) commit atomically.
6. Processing watermark update là boundary độc lập sau receipt nhưng vẫn kiểm tra current lease/fence. Crash sau receipt trước watermark để lại `watermark_pending` và có đường recovery.

Filesystem và database vẫn không có distributed transaction. Raw evidence policy của POC-04 giữ nguyên.

## 4. Findings / remediation

### Durable identity và idempotent enqueue

Root cause là enqueue cũ coi checkpoint disposition của lần gọi hiện tại như trạng thái mới và có thể reset item terminal về pending. Remediation dùng `job_association` cho nhiều provenance hợp lệ, immutable payload comparison không đưa entry/mode/run vào logical identity, rank latest-disposition và update checkpoint atomic trong transaction. Same-rank replay không resurrect gap; rank cũ không overwrite rank mới; association mới trên job đã thành công được đánh dấu succeeded theo receipt durable.

Regression: `test_idempotent_enqueue_and_bounded_identity`, `test_enqueue_after_success_does_not_resurrect_pending_or_regress_rank`, `test_cross_run_associations_reuse_one_receipt_without_new_pending_gap`; long stable key không overflow.

### Concurrent claim, lease và fencing

Finding root cause là các đường claim/expire/guard có thể acquire row theo thứ tự khác nhau và `_db_now()` dùng transaction-start timestamp. Remediation document và áp dụng canonical ordering: `logical_job -> job_association -> lease_scope -> execution -> execution_lease -> checkpoint_scope -> checkpoint_item -> POC-04 bridge -> protected_state -> consumer_receipt -> protected_mutation`. `_guard()` đối chiếu toàn bộ quan hệ durable, gọi PostgreSQL `clock_timestamp()` sau lock acquisition, kiểm tra cả scope/lease expiry và positive lease duration.

Regression: subprocess concurrent claim, expiry/reclaim, stale heartbeat, tampered Claim, shared scope, cancellation, retry, renewal/reclaim race, hard-crash recovery và `test_stale_guard_rejects_after_lock_wait_using_fresh_postgres_clock` với hai PostgreSQL connections. Stale owner không ghi protected state/checkpoint; lease đã hết hạn trong lúc chờ row lock bị reject.

### Late association của terminal logical job

Root cause là logical job đã `succeeded` không còn claimable, trong khi association/bridge POC-04 mới có thể cần provenance và checkpoint scope mới. Remediation reuse compatible durable receipt, cho phép nhiều `job_association` và nhiều bridge theo association bằng migration immutable `0004_bridge_intent_cardinality.py`, validate bridge qua `poc04_intent_observation`, ACK đúng association rồi finalize scope mới. Không tạo protected mutation hoặc fake receipt; nếu receipt không hợp lệ, association giữ unresolved để recovery qua `recover_terminal_association()`.

Regression: `test_late_real_poc04_association_reuses_receipt_and_finalizes_new_scope` dùng intent/outbox POC-04 thật; actual giữ đúng 1 receipt và 1 protected mutation, ACK bridge mới hợp lệ và covered marker của scope mới.

### Checkpoint semantics

Root cause là `advance_processing_watermark()` có thể finalize job sau claim dù chưa có receipt, và marker caller có thể không dựa trên coverage rows. Remediation bắt buộc compatible receipt + protected mutation, serialize scope/item, tính marker/rank từ `durable_coverage_basis()`, giữ job `watermark_pending` khi scope chưa covered và không cho rank/marker regress. Collection checkpoint độc lập.

Regression: direct advance chưa consume (`MissingReceiptError`), pending sau covered marker, ACK trước watermark, old replay, A/B fairness, nhiều unresolved job restart và concurrent queue coverage.

### Failure recovery

Failure history nằm trong `poc05_failure_record`. Retryable error vào `retry_waiting`; immutable conflict vào `dead_letter`/`needs_review`, không retry mặc định. Một item lỗi không làm scanner starvation item khác. Job identity giữ nguyên qua retry, execution attempt và token tăng.

### Consumer integrity và POC-04 integration

Root cause là duplicate path tin `Claim`/provenance hiện tại và chỉ kiểm tra receipt theo logical key. Remediation validate envelope trực tiếp với durable job, execution, association hợp lệ, recompute immutable input hash, versions, protected mutation/output và POC-04 intent/outbox mapping trước mutation/ACK. Receipt của association cũ được reuse khi association mới cùng logical job tương thích; payload/provenance không hợp lệ bị reject. `enqueue_job(Connection, ...)` giữ transaction caller sở hữu và rollback toàn bộ intent/bridge.

### Reconciliation

Reconciler giờ association-aware: kiểm tra primary job association, checkpoint item có association đúng scope/stage/stable item, bridge job/association/mapping key, missing outbox, ACK không receipt, succeeded intent không receipt, receipt/mutation incompatibility và stale covered watermark. Kiểm tra association dùng `EXISTS`, không giả định chỉ có một collection run trong scope. Regression `test_reconcile_handles_multiple_collection_run_associations_with_exists` xác nhận nhiều provenance hợp lệ không crash và không tạo false-positive; association/intent thật sự thiếu vẫn bị phát hiện. Raw findings được nhận từ raw store nếu được cung cấp; raw purged được giữ khác với missing/corrupt. Không fake evidence, fake receipt, fake success hoặc silently delete raw.

### Hard-crash coverage

Finding là một case cũ insert `protected_state` trực tiếp nên chưa chứng minh rollback của consumer thực tế. Remediation thêm subprocess `os._exit(70)` ngay sau protected mutation và trước receipt trong `consume()`. Actual: transaction rollback không để lại protected state, protected mutation, receipt, checkpoint success hoặc POC-04 ACK; sau expire/reclaim chỉ một logical mutation và một receipt được commit.

## 5. Actual validation

| Hạng mục | Actual |
|---|---|
| Host | Docker Desktop trên Mac ARM64; source integrated được chép vào container tạm từ cached image |
| Docker client/server | Docker Desktop 4.42.0 / Engine 28.2.2; server `linux/arm64` |
| Database | PostgreSQL 19 thật; fresh dedicated Gate A containers/volumes, tách khỏi volumes cũ |
| POC-05 | **26 PASS** |
| POC-01 regression | **63 PASS** |
| POC-03 regression | **19 PASS** |
| POC-04 regression | **28 PASS**, gồm 2 remote watermark integrity regressions |
| Hard crash/race | Full POC-05 gồm 3 hard-crash subprocess cases, renewal/reclaim race và bridge/reconciliation PASS; 8 critical race/crash/bridge tests lặp **3/3 lần PASS** |
| Migration | Fresh POC-05 database: `head -> base -> head` PASS; populated schema với 2 associations cùng intent bị downgrade chặn rõ ràng, dữ liệu và head được giữ nguyên |
| Lockfile | `uv lock --check` PASS cho POC-01/03/04/05; `compileall` Python 3.12 PASS; không thêm dependency |
| Fresh Docker rebuild | **BLOCKED** ở Docker Desktop digest/credential resolution; cached images đã xác minh ARM64 và source integrated được chép vào container trước khi test |
| Formatting | `git diff --check`: PASS |
| Live collection/API trả phí | Không chạy |
| Ubuntu x86-64 | Chưa kiểm chứng |

Mốc lịch sử không bị thay thế: POC-01 Ubuntu remediation 45, Mac handoff 49, mốc final remediation trước POC-05 được báo cáo 61; regression hiện tại thực tế là 63. POC-03 historical Mac 19 và POC-04 final 26 giữ nguyên.

## 6. Metrics / observations

- Lost durable jobs/intents trong assertions: 0.
- Accepted stale writes: 0.
- Duplicate protected mutation: 0; duplicate delivery/no-op có quan sát.
- Double ownership: 0.
- Permanent failure starvation: 0 trong fixture A/B.
- Hard-crash recovery success/failure: 3/0 cho ba POC-05 hard-crash subprocess cases; renewal/reclaim race PASS; critical subset 24 executions (8 × 3) PASS.
- Outbox lag, recovery latency, CPU, RSS và DB/raw growth: chưa đo độc lập; không suy diễn thành VPS benchmark.

## 7. Migration và giới hạn còn lại

Canonical Mac chain gồm `0001_poc05_job_queue.py`, `0002_association_and_coverage.py`, `0003_association_resource_scope.py` và `0004_bridge_intent_cardinality.py`, dùng immutable versioned DDL và `poc05_alembic_version` riêng. Fresh empty database đã `head -> base -> head` thành công. Với populated schema, downgrade `0004` kiểm tra duplicate `poc04_intent_id`; nếu một intent có nhiều association thì fail rõ ràng. Các guard ở `0001`–`0003` cũng refuse destructive downgrade khi còn rows. Không tự động migrate in-place từ remote chain `0001_poc03_baseline -> 0002_poc05_job_queue`; remote experimental volumes không bị đụng tới. POC-04 prerequisite vẫn có technical debt migration 0001/0002 phụ thuộc live metadata và downgrade 0003 compatibility no-op; POC-05 không mở rộng debt đó. Production scaffolding sau này phải dùng immutable versioned DDL cho mọi layer.

Các giới hạn còn lại: chưa có scheduler production, broker, lease renewal daemon, fencing/concurrent ownership engine phân tán, automatic orphan cleanup, parser sandbox, OCR, live source/API, VPS benchmark hoặc Ubuntu x86-64 validation.

## 8. Danh sách file thay đổi

- `experiments/poc-05-job-queue/README.md`
- `experiments/poc-05-job-queue/POC_REPORT.md`
- `experiments/poc-05-job-queue/QUEUE_DECISION.md`
- `experiments/poc-05-job-queue/CONCURRENCY_MATRIX.md`
- `experiments/poc-05-job-queue/FAILURE_INJECTION_MATRIX.md`
- `experiments/poc-05-job-queue/RECOVERY_RUNBOOK.md`
- `experiments/poc-05-job-queue/FIXTURE_MANIFEST.md`
- `experiments/poc-05-job-queue/pyproject.toml`, `uv.lock`, `Dockerfile`, `docker-compose.yml`, `alembic.ini`
- `experiments/poc-05-job-queue/migrations/`
- `experiments/poc-05-job-queue/src/poc05_queue/`
- `experiments/poc-05-job-queue/tests/`

Remote acceptance comparison: 12 remote POC-05 scenarios đều **Already covered** bởi canonical Mac tests (claim exclusivity/fencing, idempotent enqueue, concurrent scope claim, retry identity/token, stale reclaim, heartbeat, checkpoint gap/no-skip, migration roundtrip và ba crash scenarios). Không có remote POC-05 scenario cần port độc lập; các remote POC-04 watermark scenarios được **Ported/retained through ancestry** và đã chạy trong 28-test suite. Remote queue code được **Superseded** vì khác semantic model, không phải vì test count.

Integration branch này được chuẩn bị cho commit/push sau khi staged-scope review hoàn tất; không merge vào `main` trong checkpoint này.
