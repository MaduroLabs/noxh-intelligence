# POC-04 — Transactional Outbox, Crash Recovery & Idempotent Consumer

Đây là experimental workspace cho POC-04, dùng Python 3.12, PostgreSQL 19, SQLAlchemy Core, psycopg, Alembic, uv, Docker Compose và pytest. Workspace chỉ reuse package/contracts đã kiểm chứng của POC-01/03 qua path dependency; không copy toàn bộ collection hoặc persistence code.

## Phạm vi

- Raw artifact được ghi vào filesystem trước, sau đó RawEvidence/Observation/ContentVersion/processing intent/outbox được commit atomically trong PostgreSQL.
- Outbox scanner dùng at-least-once delivery; `pending`, `dispatched`, `failed`, `acked` là delivery state riêng với consumer receipt/processing state.
- Consumer parse/normalize dùng PostgreSQL constraint và transaction thực tế. Business mutation là `normalized_data` của POC-03; receipt chỉ commit cùng mutation khi thành công.
- Reconciliation phát hiện orphan/missing/corrupt raw, lifecycle purge mismatch, metadata thiếu intent, missing outbox, intent chưa dispatch, dispatch/ACK thiếu receipt, receipt/mutation inconsistency và stale/unresolved processing watermark.
- Logical execution là content-scoped bounded key; `intent_observation` giữ provenance theo Observation/run/entry point/mode/stage để replay không làm mất lịch sử.
- Collection checkpoint của POC-01 không bị sửa; `poc04_processing_watermark` là scope riêng.

Không có broker ngoài, Redis/Kafka/RabbitMQ, AI provider, lease/fencing, scheduler production, OCR hoặc live collection. POC-05 được triển khai ở workspace experiment riêng theo POC_PLAN.

## Chạy trên Mac ARM64

Docker daemon phải là native ARM64. Compose dùng volume mới `noxh-poc04-pgdata-v19-arm64-r1`; không dùng volume POC-01/POC-03 hoặc volume Ubuntu.

```bash
cd /Volumes/Transcend/noxh-intelligence/experiments/poc-04-outbox-recovery
docker compose up -d postgres
docker compose build test
docker compose run --rm test uv run --locked pytest -q
docker compose run --rm test uv run --locked alembic upgrade head
docker compose run --rm test uv run --locked python -m poc04_outbox.cli reconcile --raw-root /tmp/noxh-poc04-raw
```

Không chạy `docker compose down -v`: volume là evidence của PoC và không được xóa trong acceptance review.

Kết quả remediation historical: POC-04 **26 tests PASS**, crash matrix **A–J 10/10 PASS** trên Docker native ARM64. Independent review remediation trên Codex Cloud Linux x86-64 đạt **28 tests PASS**, gồm 2 regression watermark mới, với PostgreSQL 19 thật trong container. Docker test-image build hiện **BLOCKED** bởi certificate proxy khi pip tải `uv`; host-native suite là evidence x86-64, không phải Docker-image acceptance. POC-01/03 final regression lịch sử lần lượt **61/19 PASS**.

## Cấu trúc chính

- `src/poc04_outbox/schema.py`: schema experimental cho intent, outbox, receipt, failure, reconciliation và processing watermark.
- `src/poc04_outbox/core.py`: transaction boundary, dispatcher, idempotent consumer, watermark và reconciliation.
- `migrations/`: Alembic baseline reuse POC-03 rồi tạo POC-04 tables.
- `tests/crash_worker.py`, `tests/test_crash_matrix.py`: hard process termination matrix A–J.
- `FAILURE_INJECTION_MATRIX.md`: expected/actual/recovery record.
- `RECOVERY_RUNBOOK.md`: thao tác recovery/reconciliation thủ công.
- `POC_REPORT.md`: kết quả acceptance bằng tiếng Việt.
