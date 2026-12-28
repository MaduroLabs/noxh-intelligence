# Recovery / reconciliation runbook — POC-05

Runbook dành cho dedicated synthetic database. Không dùng production database/volume, không tự xóa orphan raw và không tạo fake receipt/success.

## Gate A migration boundary

POC-05 canonical Mac dùng bốn revision `0001_poc05_job_queue` → `0002_association_and_coverage` → `0003_association_resource_scope` → `0004_bridge_intent_cardinality`. Remote delivery branch có migration lineage khác và không được migrate in-place tự động. Chỉ chạy lifecycle trên database disposable mới; giữ nguyên remote experimental volumes.

`upgrade head` và `downgrade base` chỉ an toàn với schema rỗng. Khi còn logical job, association, bridge hoặc resource scope rows, migration guard sẽ fail rõ ràng để tránh mất/collapse dữ liệu. Đặc biệt, nhiều association cùng `poc04_intent_id` không thể downgrade về unique intent cardinality; giữ nguyên head và mở manual review.

## 1. Dừng worker và xác nhận phạm vi

```bash
docker compose -f docker-compose.yml ps
docker compose -f docker-compose.yml run --rm test \
  uv run --locked alembic current
```

Xác nhận database `noxh_poc05`, user `poc05`, port/volume POC-05. Không dùng volume POC-01/03/04.

## 2. Reconcile trước khi replay

```bash
docker compose -f docker-compose.yml run --rm test \
  uv run --locked python -c \
  'from poc03_persistence.db import make_engine; from poc05_queue import reconcile; import os; print(reconcile(make_engine(os.environ["DATABASE_URL"])))'
```

Phân loại:

- `missing_outbox`: bridge trỏ tới POC-04 outbox không tồn tại; không tự insert outbox.
- `ack_without_receipt` / `succeeded_intent_without_receipt`: dừng replay mù; kiểm tra transaction và provenance.
- `receipt_mutation_incompatibility`: không tạo receipt bù, không tự sửa business state.
- `stale_covered_watermark`: covered marker mâu thuẫn với pending/failed/missing item; đưa về review/partial sau khi xác minh latest disposition.
- `missing_job_association` / `missing_checkpoint_association` / `late_association_unresolved` / `bridge_association_incompatibility`: association hoặc mapping durable không còn khớp logical job, scope, stage, provenance; không tự tạo association/receipt để lấp gap.
- `orphan_raw_blob`, `missing_raw_blob`, `corrupt_raw_blob`: giữ raw và phân loại; không silently restore hoặc xóa.
- Raw đã purge hợp lệ phải phân biệt với missing/corrupt; không phục hồi từ nguồn ngoài trong PoC.

## 3. Lease recovery

Worker mới gọi `claim_one()`. Claim/reclaim/heartbeat/fencing dùng PostgreSQL `clock_timestamp()` sau khi acquire canonical locks; đánh dấu lease hết hạn là `expired`, execution cũ là `stale`, giữ fencing token và đưa job đủ điều kiện về `retry_waiting`. Worker cũ không được heartbeat/mutate/checkpoint bằng token cũ, kể cả transaction của nó đã bắt đầu trước expiry nhưng chỉ validate sau khi chờ row lock.

Retryable failure dùng `fail_claim(..., retryable=True)` và giữ failure history. Immutable payload conflict dùng `retryable=False`, vào `dead_letter`/`needs_review`, không retry mặc định.

## 4. Processing watermark

`advance_processing_watermark()` chỉ ghi `covered` khi toàn bộ checkpoint item hiện tại là `succeeded`. Thiếu item không phải bằng chứng complete. Nếu consumer receipt đã commit nhưng watermark chưa cập nhật, worker recovery reclaim job ở `watermark_pending`, trả `duplicate_noop`, rồi advance marker monotonic. Collection checkpoint không bị rollback theo processing watermark.

Marker/rank phải lấy từ `durable_coverage_basis()` của locked checkpoint scope; caller không được đưa marker tùy ý. Historical replay chỉ được cập nhật disposition khi rank cho phép; latest successful disposition không bị resurrect bởi intent cũ. Một logical job có thể có nhiều `job_association`, nhưng receipt provenance phải thuộc một association hợp lệ của cùng job.

### Late association sau terminal success

Khi association mới trỏ tới logical job đã `succeeded` hoặc `watermark_pending`, gọi `recover_terminal_association()` hoặc để `enqueue_job()` chạy resolver trong transaction. Resolver chỉ reuse compatible durable receipt, kiểm tra execution/input hash/processor/provenance và POC-04 intent/outbox mapping, ACK đúng bridge association rồi finalize checkpoint scope mới. Không claim lại job terminal, không reset protected success về pending, không tạo receipt/mutation giả. Nếu thiếu hoặc corrupt receipt, association vẫn unresolved để reconcile/recovery xử lý sau khi nguyên nhân được sửa.

## 5. Giới hạn

Chưa có scheduler production, lease renewal daemon, fencing ownership engine phân tán, concurrent checkpoint fencing hay DLQ operator. Fresh Docker rebuild còn bị giới hạn bởi Docker Desktop digest/credential resolution; cached ARM64 image validation không thay thế fresh-build reproducibility. Đây là thin slice để independent review; không gọi là exactly-once transport hoặc production readiness.
