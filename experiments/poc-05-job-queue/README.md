# POC-05 — Durable Job Queue, Lease/Fencing & Checkpoint

POC-05 kiểm chứng queue durable trong PostgreSQL cho one-host workload: claim cạnh tranh, lease heartbeat/expiry, fencing token tăng đơn điệu, retry/cancel, stale-worker rejection và checkpoint không vượt qua unresolved gap. Đây là experimental slice nối tiếp POC-03 persistence và POC-04 transactional recovery; chưa phải production scheduler hay distributed broker.

## Kết luận hiện tại

- **PASS trên Linux x86-64 của Codex Cloud**: 12 test host-native, PostgreSQL 19 thật trong container dedicated.
- `FOR UPDATE OF ... SKIP LOCKED` khóa `poc05_lease_scope` như ownership serialization point; CAS kiểm tra fencing token trước khi commit claim.
- Protected mutation, execution state, disposition, checkpoint và release lease nằm trong cùng transaction khi complete/fail/cancel.
- Hard-crash tests dùng `os._exit(70)` cho crash trước claim commit, sau claim commit và sau protected mutation trước commit.
- `head -> base -> head` migration round-trip: PASS.
- Docker test-image build trong environment hiện tại: **BLOCKED** vì pip không xác thực certificate proxy khi tải `uv==0.9.17`; không gọi host-native PASS là Docker-image PASS.

## Phạm vi và invariants

1. Một `lease_scope` chỉ có tối đa một `current_execution_id` hợp lệ.
2. Mỗi claim cấp fencing token lớn hơn token trước đó; stale execution phải vượt qua cả scope, execution, lease và job validation mới được mutate.
3. `poc05_protected_mutation` unique theo logical job, nên retry/stale replay không nhân bản protected write.
4. `last_stable_item_key` là contiguous lexicographic watermark. Completion phía sau gap không được advance watermark; chỉ khi prefix hoàn tất mới chuyển `covered`.
5. Lease hết hạn được reaper chuyển thành `stale`/`failed_retryable` hoặc `needs_review`, sau đó scope có thể được claim lại.

## Chạy lại

Yêu cầu Docker và `uv` trên host, hoặc dùng test image khi build được:

```bash
cd experiments/poc-05-job-queue
docker compose up -d postgres
docker compose build test
docker compose run --rm test uv run --locked pytest -q
```

Host-native fallback dùng đúng PostgreSQL container dedicated:

```bash
cd experiments/poc-05-job-queue
uv sync --locked --group dev
POC05_TEST_DATABASE_URL='postgresql+psycopg://poc05@127.0.0.1:55435/noxh_poc05' \
POC05_ALLOW_DESTRUCTIVE_TEST_DB=1 \
DATABASE_URL='postgresql+psycopg://poc05@127.0.0.1:55435/noxh_poc05' \
uv run --locked pytest -q
```

Test guard chỉ cho phép database `noxh_poc05`, user `poc05`, endpoint loopback/compose và explicit `POC05_ALLOW_DESTRUCTIVE_TEST_DB=1`. Không dùng database production hoặc volume của POC khác. Không chạy `docker compose down -v` trong acceptance review.

## Cấu trúc

- `src/poc05_job_queue/schema.py`: checkpoint, logical job, lease scope, execution, disposition, protected mutation và lease event.
- `src/poc05_job_queue/core.py`: transaction boundary, claim/reap/heartbeat/complete/fail/cancel, fencing validation và watermark.
- `migrations/`: POC-03 baseline và POC-05 schema revision.
- `tests/test_queue.py`: concurrency, retry, heartbeat, stale write, cancel và watermark gap.
- `tests/test_crash_recovery.py`, `tests/crash_worker.py`: hard process crash recovery.
- `tests/test_z_migration.py`: downgrade/upgrade round-trip.
- `FAILURE_INJECTION_MATRIX.md`: actual crash evidence.
- `RECOVERY_RUNBOOK.md`: thao tác reaper và resume an toàn.
- `POC_REPORT.md`: acceptance report bằng tiếng Việt.

## Giới hạn

- Chỉ kiểm chứng one-host PostgreSQL; chưa có external broker, multi-host clock discipline, scheduler production, backpressure, metrics exporter hoặc benchmark throughput/p95/p99.
- `stable_item_key` trong slice này có thứ tự lexicographic append-only để định nghĩa contiguous watermark; contract production cần chốt ordering riêng nếu source có cursor tự nhiên.
- Migration draft vẫn gọi SQLAlchemy `metadata.create_all/drop_all`; production scaffolding phải chuyển sang immutable DDL migrations.
- `POSTGRES_HOST_AUTH_METHOD=trust` và synthetic fixtures chỉ dành cho loopback PoC.
- ARM64 Docker-image run chưa được thực hiện trong phiên này; evidence hiện tại là historical POC-01/03/04 ARM64 và current POC-05 host-native x86-64.
