# POC-05 Recovery Runbook

Runbook này dành cho experimental one-host queue. Không thao tác trên database production.

## 1. Xác nhận scope và lease

```sql
SELECT scope_key, fencing_token, current_execution_id,
       current_owner_id, lease_expires_at, record_version
FROM poc05_lease_scope
WHERE scope_key = :scope_key;

SELECT execution_id, owner_id, fencing_token, lease_state,
       lease_expires_at, last_heartbeat_at
FROM poc05_execution_lease
WHERE lease_scope_id = (
  SELECT id FROM poc05_lease_scope WHERE scope_key = :scope_key
)
ORDER BY created_at DESC;
```

Không xóa lease hoặc sửa fencing token thủ công. Worker mới phải đi qua `JobQueue.claim_next()` để token monotonic và state transition được ghi atomically.

## 2. Reap lease hết hạn

```bash
cd experiments/poc-05-job-queue
DATABASE_URL='postgresql+psycopg://poc05@127.0.0.1:55435/noxh_poc05' \
uv run --locked python -m poc05_job_queue.cli reap
```

Reaper chỉ xử lý lease `active` đã hết hạn. Nó khóa scope trước, đánh execution cũ thành `stale`, đưa job về `retry_waiting` hoặc `dead_letter` theo attempt budget, ghi disposition/event, rồi release scope trong một transaction.

## 3. Resume worker

Worker gọi `claim_next(owner_id=...)`, xử lý payload, heartbeat nếu handler lâu, rồi gọi đúng một trong `complete`, `fail` hoặc `cancel`. Không gọi protected mutation trước khi claim hợp lệ và không tự dùng fencing token cũ sau `StaleExecutionError`.

## 4. Xử lý stale rejection

`StaleExecutionError` là expected safety outcome, không retry nguyên mutation bằng claim cũ. Đọc `poc05_lease_event.event_type='stale_rejected'`, bỏ claim cũ và để worker claim lại job nếu job còn retryable.

## 5. Kiểm tra checkpoint sau recovery

```sql
SELECT scope_key, last_stable_item_key, coverage_state,
       unresolved_gap, last_completed_job_id, updated_at
FROM poc05_checkpoint
WHERE scope_key = :scope_key;

SELECT stable_item_key, current_disposition, unresolved_gap,
       last_fencing_token
FROM poc05_checkpoint_item
WHERE checkpoint_id = (
  SELECT id FROM poc05_checkpoint WHERE scope_key = :scope_key
)
ORDER BY stable_item_key;
```

`last_stable_item_key` không được vượt item đầu tiên chưa `completed`. `needs_review` và `cancelled` giữ `unresolved_gap=true`; operator phải quyết định re-enqueue bằng idempotency key mới hoặc mở remediation policy, không sửa watermark bằng tay.

## 6. Migration rollback

Chỉ dùng trên dedicated PoC database:

```bash
uv run --locked alembic downgrade base
uv run --locked alembic upgrade head
```

Sau rollback phải chạy full test suite. Migration hiện là draft dùng metadata `create_all/drop_all`, không dùng làm production rollback procedure.
