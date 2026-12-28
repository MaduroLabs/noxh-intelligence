# POC-05 — Job Queue, Concurrent Claim, Lease/Fencing & Checkpoint

Thin slice thực nghiệm cho NOXH Intelligence. Workspace này không phải production scheduler, không có broker ngoài, không live collect và không thay đổi Product/Research/Architecture/Domain Baseline.

## Kết quả hiện tại

- MacBook Air M3 ARM64; Docker Desktop Linux/ARM64; PostgreSQL 19.
- Gate A dùng các container/volume dedicated mới, tách khỏi `noxh-poc05-pgdata-v19-arm64-r1` và mọi volume remote cũ.
- POC-05: 26 tests PASS, gồm fresh PostgreSQL lease-clock lock-wait validation, late POC-04 association recovery, reconciliation cardinality, hard-crash trong consumer transaction, lease recovery và subprocess renewal/reclaim race assertions.
- Regression trên source integrated: POC-01 63 PASS, POC-03 19 PASS, POC-04 28 PASS; hai watermark regression remote được giữ qua ancestry.
- Alembic POC-05 empty database `head -> base -> head`: PASS; populated downgrade có nhiều association cùng intent bị refuse rõ ràng, không collapse data.
- `uv lock --check`, Python 3.12 `compileall` và `git diff --check`: PASS.
- Chưa kiểm chứng Ubuntu x86-64; không tuyên bố production readiness.

## Canonicalization sau synchronization

Manual architecture decision chọn implementation Mac local làm canonical. Remote POC-05 implementation không được giữ song song vì migration lineage và semantic model khác; remote POC-04 watermark/observation/source-item/content-version/association/outbox/receipt/protected-mutation remediation đã có trong branch ancestry và tương thích với bridge canonical.

Fresh Docker rebuild của integration context bị giới hạn ở Docker Desktop digest/credential resolution. Validation dùng cached images đã xác minh `linux/arm64`, chép source integrated vào container trước khi chạy; không gọi đây là fresh-build PASS.

## Kiến trúc đã kiểm chứng

PostgreSQL là durable boundary duy nhất của queue:

```text
idempotent enqueue
        |
        v
logical_job -> FOR UPDATE SKIP LOCKED -> execution + execution_lease
        |                                      |
        |                                      v
        +-> checkpoint_item / scope <- protected mutation + receipt
        |
        +-> optional POC-04 intent/outbox bridge
```

- `logical_key` là digest bounded của source item + content hash + stage + processor versions; delivery attempt không nằm trong identity.
- `lease_scope.fencing_token` monotonic theo protected resource scope, không reset khi retry.
- Canonical lock ordering: `logical_job -> job_association -> lease_scope -> execution -> execution_lease -> checkpoint_scope -> checkpoint_item -> POC-04 bridge -> protected_state -> consumer_receipt -> protected_mutation`.
- Claim, token, owner và lease expiry được kiểm tra trong cùng PostgreSQL transaction với protected mutation.
- Lease expiry/heartbeat/fencing dùng `SELECT clock_timestamp()` từ PostgreSQL sau khi acquire lock; application clock skew không quyết định ownership.
- Consumer recompute hash từ immutable input thực tế, kiểm tra provenance/version/identity trước mutation.
- Receipt và protected mutation commit atomically; duplicate delivery trả `duplicate_noop`.
- Collection checkpoint và processing watermark là hai marker độc lập. Watermark chỉ `covered` khi mọi checkpoint item đã `succeeded`; pending/failed/dead-letter/missing item giữ `partial`.
- `job_association` cho phép một logical job có nhiều provenance/entry-point/mode hợp lệ; enqueue cùng rank không resurrect gap và replay cũ không regress disposition.
- Duplicate receipt chỉ được no-op sau khi đối chiếu durable job, execution, association provenance, immutable input, processor versions, protected mutation và POC-04 bridge.

## Chạy trên Docker ARM64

Docker Desktop cần cho phép share workspace path. Dùng volume riêng của compose này, không trỏ vào volume POC khác.

```bash
docker compose -f docker-compose.yml up -d postgres
docker compose -f docker-compose.yml run --rm test uv run --locked pytest
```

Migration:

```bash
docker compose -f docker-compose.yml run --rm test \
  uv run --locked alembic upgrade head
docker compose -f docker-compose.yml run --rm test \
  uv run --locked alembic downgrade base
docker compose -f docker-compose.yml run --rm test \
  uv run --locked alembic upgrade head
```

POC-04 là prerequisite schema layer khi chạy test tích hợp; POC-05 dùng `poc05_alembic_version` riêng và chỉ sở hữu migration prefixed `poc05_*`. POC-04 migration history không được copy hoặc refactor tại đây.

Migrations `0002_association_and_coverage.py`, `0003_association_resource_scope.py` và `0004_bridge_intent_cardinality.py` là immutable versioned DDL cho association cardinality, deterministic bridge mapping, resource scope ở association level và nhiều POC-05 association cùng một POC-04 intent. Technical debt live-metadata của POC-04 không được mở rộng trong POC-05.

## Giới hạn

Không có production scheduler, lease renewal service, fencing engine phân tán, concurrent checkpoint ownership, DLQ operator workflow, external broker hoặc benchmark VPS. Filesystem/DB vẫn không có distributed transaction. Raw evidence reconciliation chỉ phân loại, không tự xóa hoặc tự khôi phục bytes.
