# POC-05 Report — Durable Job Queue, Lease/Fencing & Checkpoint

## Kết luận

POC-05 **PASS có điều kiện** trong phạm vi experimental one-host workload trên Linux x86-64 của Codex Cloud, với Python 3.12.14, Docker 29.9.2 amd64 và PostgreSQL 19 thật trong container dedicated `noxh-poc05-postgres-1`.

- **12 tests PASS** trên host-native suite.
- **3/3 hard-crash scenarios PASS** bằng subprocess `os._exit(70)`.
- Migration `downgrade base -> upgrade head`: **PASS**.
- `uv lock --check`, compileall và `git diff --check`: PASS trong validation cuối của working tree.
- Docker test-image build: **BLOCKED** bởi certificate proxy khi pip tải `uv==0.9.17`; không coi host-native run là Docker-image acceptance.

POC-05 nối tiếp POC-03 và POC-04 theo Gate A của POC_PLAN. Không thêm broker, Redis, Kafka, scheduler production hoặc thay đổi semantics của POC-04.

## 1. Trạng thái trước khi thực hiện

- POC-01: 61 tests PASS theo báo cáo/re-run historical của repository.
- POC-03: 19 tests PASS theo báo cáo/re-run historical của repository.
- POC-04: independent review đã phát hiện và sửa watermark integrity issue; remediation suite hiện 28 tests PASS, crash matrix A–J 10/10 PASS trên PostgreSQL 19 container Linux x86-64 host-native. Docker test image của POC-04 vẫn bị BLOCKED bởi cùng certificate proxy.
- POC-05: chưa có implementation tại thời điểm pre-state; POC_PLAN xác định đây là milestone kế tiếp của Gate A và đã được triển khai trong lượt này.

## 2. Thiết kế và transaction boundary

```text
logical job + checkpoint item
            |
            v
claim transaction:
  lock lease_scope (FOR UPDATE SKIP LOCKED)
  insert execution + execution_lease
  CAS scope fencing token/current owner
  mark job/item running + history/event
            |
            v
handler -- heartbeat --> same scope/token validation
            |
            v
complete/fail/cancel transaction:
  validate scope + execution + lease + job
  protected mutation / disposition / checkpoint
  release lease
```

Scope row là ownership serialization point. Candidate query chỉ lock scope, sau đó lock logical job; nhờ vậy hai worker cạnh tranh trên cùng scope không thể cùng tạo active owner. Lease expiry/reaper dùng cùng lock order scope → execution → lease → job để tránh lease/scope deadlock. Fencing token được lưu ở scope, execution, lease, mutation và event.

## 3. Chức năng đã implement

- Idempotent enqueue theo `idempotency_key` và unique `(checkpoint_id, stable_item_key)`.
- `claim_next()` với `FOR UPDATE OF poc05_lease_scope SKIP LOCKED`, attempt counter, stable execution key và CAS fencing token.
- `heartbeat()` gia hạn lease atomically; stale heartbeat bị reject.
- `reap_expired()` chuyển execution hết hạn thành stale, đưa job về retry/dead-letter và mở scope.
- `complete()` ghi protected mutation unique theo logical job cùng execution/disposition/checkpoint/release transaction.
- `fail()` phân biệt retryable/dead-letter, giữ stable execution key.
- `cancel()` tạo disposition không retry và giữ unresolved gap.
- Fencing validation chặn stale worker ghi protected state, checkpoint hoặc heartbeat.
- Contiguous lexicographic checkpoint watermark; completion phía sau gap không advance watermark.
- Hard crash tests cho claim rollback, worker death sau claim commit và rollback sau protected mutation.
- Alembic baseline/queue migration, Docker Compose PostgreSQL 19, lockfile, CLI `migrate/reap`, README và recovery runbook.

## 4. Findings kỹ thuật trong quá trình triển khai

### 4.1 Join mapping làm sai lease scope — đã sửa

**Root cause:** `select(logical_job, checkpoint, lease_scope)` có nhiều cột cùng tên `id`. Mapping key cuối cùng làm `row["id"]` trỏ vào lease scope thay vì logical job, khiến insert execution dùng sai foreign key.

**Fix:** chọn các cột cần thiết bằng label riêng (`job_id`, `lease_scope_id`, ...), sau đó load scope/job rõ ràng bằng primary key. Regression được bao phủ bởi toàn bộ claim/retry/stale tests.

### 4.2 Race cùng checkpoint scope — đã sửa

**Root cause:** claim cũ chọn và lock job row nhưng không serialize lease scope; hai worker có thể cùng thấy scope rảnh trước khi CAS update.

**Fix:** khóa `poc05_lease_scope` bằng `FOR UPDATE SKIP LOCKED` trước khi insert execution; CAS thêm `current_execution_id IS NULL` và fencing token cũ, kiểm tra `rowcount`. Concurrent claim test xác nhận chỉ một owner.

### 4.3 Watermark có thể vượt unresolved gap — đã sửa

**Root cause:** cập nhật `last_stable_item_key` theo completion gần nhất sẽ cho phép item B vượt item A chưa xử lý.

**Fix:** watermark chỉ advance theo contiguous lexicographic prefix; `partial/unresolved_gap=true` giữ nguyên khi completion nằm sau gap. Regression `test_checkpoint_watermark_does_not_advance_past_unresolved_gap` xác nhận A/B resume đúng.

### 4.4 Integrity khi scope chỉ vào execution/lease không đầy đủ — đã sửa

`_expire_scope_owner()` fail closed bằng `InvariantViolation` thay vì âm thầm xóa owner pointer. `_load_owned_rows()` kiểm tra association giữa claim, checkpoint, job, execution, lease và scope trước mọi protected operation.

## 5. Failure/recovery evidence

Chi tiết ở [`FAILURE_INJECTION_MATRIX.md`](FAILURE_INJECTION_MATRIX.md) và [`RECOVERY_RUNBOOK.md`](RECOVERY_RUNBOOK.md).

| Scenario | Kết quả |
|---|---|
| Crash trước claim commit | Không có ghost lease; claim recovery token 1 | PASS |
| Crash sau claim commit | Reaper đánh stale; worker mới claim token 2 | PASS |
| Crash sau protected mutation trước commit | Mutation rollback; recovery commit đúng một mutation | PASS |
| Stale completion sau reclaim | `StaleExecutionError`; protected mutation count = 1 | PASS |
| Stale heartbeat sau reclaim | `StaleExecutionError`; không gia hạn lease cũ | PASS |

## 6. Verification matrix

| Hạng mục | Trạng thái | Evidence |
|---|---|---|
| Unit/integration queue tests | PASS | `12 passed` trên PostgreSQL 19 thật |
| Concurrent claim | PASS | 2 thread cùng scope, 1 execution/owner |
| Lease heartbeat/expiry/reclaim | PASS | renewal + reaper + fencing tests |
| Retry/idempotency | PASS | stable execution key, attempt 1→2, unique protected mutation |
| Stale write protection | PASS | stale complete/heartbeat bị reject |
| Checkpoint gap/watermark | PASS | failed/cancelled giữ partial; contiguous prefix mới covered |
| Hard crash recovery | PASS | 3/3 subprocess scenarios |
| Migration upgrade/downgrade | PASS | `base -> head` round-trip test |
| Dependency lock | PASS | `uv lock --check` |
| Static compile | PASS | `python -m compileall` |
| Formatting diff | PASS | `git diff --check` |
| Docker test-image | BLOCKED | TLS/certificate proxy khi pip tải uv |
| ARM64 POC-05 Docker run | NOT RUN | Không có native ARM64 runner trong phiên này |
| Throughput/p95/p99/resource benchmark | NOT RUN | Ngoài phạm vi thin slice |

## 7. Acceptance criteria theo POC_PLAN

| Criterion | Kết quả và evidence |
|---|---|
| Tối đa một owner/token hợp lệ | **PASS** — scope lock + concurrent test; stale owner bị reject |
| Token tăng đơn điệu | **PASS** — retry/reclaim assertions token 1→2 và schema nonnegative/positive checks |
| Stale write bị reject | **PASS** — stale completion/heartbeat tạo `StaleExecutionError`, không mutation |
| Retry giữ stable key | **PASS** — cùng `execution_key`, attempt tăng, protected mutation unique |
| Checkpoint không skip failed/gap | **PASS** — failed/cancelled unresolved; B không advance qua A |
| Resume được sau crash/restart | **PASS** — 3 hard-crash scenarios, reaper và replacement worker commit được |

## 8. Migration/compatibility/limits

- POC-05 reuse POC-03 source/entry-point schema và path dependency; không sửa POC-03 semantics.
- POC-04 không bị thay đổi source code trong milestone này; POC-04 regression vẫn PASS sau khi thêm POC-05.
- Migration hiện là draft dùng live SQLAlchemy metadata `create_all/drop_all`; cần chuyển thành immutable DDL khi scaffold production.
- Lexicographic stable-key ordering là assumption của thin slice; production source adapter cần cung cấp cursor/order contract rõ ràng.
- Chưa kiểm chứng multi-host clock skew thực, network partition, broker durability, backpressure, scheduler fairness dài hạn, benchmark resource, ARM64 Docker image hoặc production authentication.
- PostgreSQL trust auth/synthetic data chỉ dành cho local PoC; không dùng production.

## 9. Files chính

- `src/poc05_job_queue/core.py`, `schema.py`, `config.py`, `db.py`, `cli.py`
- `migrations/versions/0001_poc03_baseline.py`, `0002_poc05_job_queue.py`
- `tests/test_queue.py`, `tests/test_crash_recovery.py`, `tests/crash_worker.py`, `tests/test_z_migration.py`
- `pyproject.toml`, `uv.lock`, `Dockerfile`, `docker-compose.yml`, `fixtures/manifest.json`
- `README.md`, `FAILURE_INJECTION_MATRIX.md`, `RECOVERY_RUNBOOK.md`

## 10. Trạng thái milestone

POC-05 đạt **PASS có điều kiện** cho Gate A experimental acceptance trên Linux x86-64 host-native. Acceptance Docker-image/x86-64 và native ARM64 chưa được tuyên bố do blocker môi trường; production readiness chưa thuộc milestone. Milestone kế tiếp theo roadmap là **POC-02 — PDF parsing, OCR tiếng Việt và parser isolation**, sau đó POC-08/09/10 theo Gate B/C và POC-06/07 theo dependency sản phẩm.
