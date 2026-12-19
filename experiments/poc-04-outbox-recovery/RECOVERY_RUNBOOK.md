# Recovery / Reconciliation Runbook — POC-04

Runbook dành cho synthetic experimental database. Không xóa raw orphan, không restore bytes từ nguồn ngoài, không tạo fake Observation/receipt/success và không silently xóa raw purged.

## 1. Dừng dispatcher và kiểm tra phạm vi

Giữ nguyên PostgreSQL volume và raw root. Xác nhận database dedicated `noxh_poc04`, user `poc04`, volume `noxh-poc04-pgdata-v19-arm64-r1`. Không dùng database POC-01/03.

```bash
docker compose ps
docker compose run --rm test uv run --locked alembic current
```

## 2. Reconcile trước khi replay

```bash
docker compose run --rm test uv run --locked \
  python -m poc04_outbox.cli reconcile --raw-root /tmp/noxh-poc04-raw
```

Phân loại finding:

- `orphan_raw_metadata` / `orphan_raw_blob`: raw chưa có metadata DB tương ứng; giữ lại, chờ policy owner.
- `missing_raw_blob` / `corrupt_raw_blob`: RawEvidence còn nhưng bytes không verify; không giả vờ available, không silently restore.
- `raw_purged_lifecycle_mismatch`: filesystem có purge marker nhưng DB row chưa phản ánh lifecycle; review và cập nhật theo policy rõ ràng, không coi là missing/corrupt.
- `metadata_missing_intent`: Observation succeeded thiếu intent; chỉ tạo intent sau khi xác minh provenance/input immutable.
- `missing_outbox`: intent durable nhưng outbox mất; dừng và review transaction/integrity, không tự tạo message nếu chưa xác minh idempotency.
- `committed_intent_undispatched`: scanner có thể replay `pending` hoặc failed có `retry_eligible_at`.
- `dispatched_without_receipt`: redeliver; receipt constraint quyết định duplicate no-op.
- `ack_without_receipt` / `succeeded_intent_without_receipt`: không ACK/success thủ công; kiểm tra consumer transaction và protected mutation.
- `receipt_mutation_incompatibility`: dừng và review DB chain; không tạo receipt bù.
- `ack_without_watermark` / `stale_covered_watermark` / `unresolved_checkpoint_gap`: giữ watermark partial hoặc advance lại sau khi latest disposition đã xác minh.

## 3. Retry và replay an toàn

Dispatcher giao lại message `dispatched` hoặc failed có `retry_eligible_at <= now`. Lỗi `IncompatiblePayloadError`/immutable conflict là `needs_review`, không retry mặc định và không được để starvation item khác. Lỗi retryable giữ failure history `open`; khi consumer success, history chuyển `resolved` trong cùng transaction với receipt/mutation.

Cùng `idempotency_key` và immutable input hash sẽ trả compatible/no-op; payload khác bị reject trước business mutation. Không đánh dấu outbox `acked` thủ công trước khi consumer receipt và protected mutation durable.

## 4. Checkpoint / watermark

`poc01_collection_checkpoint` là collection state; `poc04_processing_watermark` chỉ `covered` khi mọi stable item trong scope có latest disposition thành công, receipt durable và không còn pending/failed/unresolved/missing-intent. `ack_without_watermark` là đường recovery khi consumer commit nhưng checkpoint update bị crash.

Replay intent cũ không được regress `last_completed_at`/completed intent marker. Failure history vẫn giữ để audit; latest successful disposition không resurrect gap đã resolved.

## 5. Giới hạn thao tác

Không triển khai broker, production scheduler, lease renewal, fencing, concurrent ownership, automatic orphan deletion, fake evidence restoration hoặc POC-05. Ghi lại finding counts, replay count, unresolved count và thời gian bắt đầu/kết thúc của mỗi lần review. Không gọi đây là exactly-once transport hay production readiness.

Migration technical debt: 0001/0002 dùng live SQLAlchemy metadata cho experimental `create_all`/`drop_all`; downgrade 0003 là compatibility no-op. Không dùng mẫu này làm production migration strategy; production scaffolding phải có immutable versioned DDL.
