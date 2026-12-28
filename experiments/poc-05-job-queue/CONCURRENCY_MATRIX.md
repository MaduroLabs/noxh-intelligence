# POC-05 concurrency / recovery matrix

Kết quả dưới đây là synthetic tests trên source canonical Mac integrated branch, Docker cached image `linux/arm64`, PostgreSQL 19 thật và fresh dedicated volumes. Không phải benchmark production.

Canonical lock ordering đã được áp dụng và ghi trong source/runbook: `logical_job -> job_association -> lease_scope -> execution -> execution_lease -> checkpoint_scope -> checkpoint_item -> POC-04 bridge -> protected_state -> consumer_receipt -> protected_mutation`. Các đường claim, heartbeat, reclaim, consume, failure, cancellation và checkpoint không tự chọn thứ tự khác.

| # | Scenario | Durable invariant / actual result |
|---:|---|---|
| 1 | Hai worker claim cùng job | PASS — hai subprocess chỉ có một `Claim`, một owner/token |
| 2 | A hết lease, B reclaim | PASS — B nhận token lớn hơn; A bị stale |
| 3 | A chạy sau B reclaim | PASS — mutation/checkpoint của A bị reject; B commit được |
| 4 | Heartbeat stale A | PASS — DB-clock expiry và fencing reject heartbeat |
| 5 | Renew/reclaim ownership conflict | PASS — heartbeat subprocess bị reject đồng thời reclaimer subprocess nhận owner hợp lệ |
| 6 | Hai job cùng protected scope | PASS — stale token không overwrite protected state |
| 7 | Worker chết sau claim | PASS — `os._exit(70)`, expire và reclaim không làm mất job |
| 8 | Worker chết trong protected transaction | PASS — subprocess hard crash rollback transaction, không có protected row |
| 9 | Retry | PASS — logical job identity giữ nguyên, attempt tăng và token monotonic |
| 10 | Cancellation | PASS — cancellation request khiến consumer reject trước business mutation |
| 11 | Pending/failed không bị watermark bỏ qua | PASS — processing watermark giữ `partial`; collection checkpoint vẫn độc lập |
| 12 | Historical replay | PASS — marker rank cũ không regress current processing watermark |
| 13 | Item A lỗi không chặn B | PASS — A dead-letter, B vẫn claim/process; watermark vẫn giữ gap nếu cùng scope |
| 14 | Application clock skew | PASS — API ownership không nhận local timestamp; dùng PostgreSQL `clock_timestamp()` sau lock |
| 15 | Restart nhiều unresolved jobs | PASS — crash/reclaim B rồi A, cả hai được drain; không lặp một scenario duy nhất |
| 16 | Migration/lockfile | PASS — immutable DDL downgrade/upgrade và locked sync đã chạy |

### Counters observed

- Lost durable job: 0 trong assertions.
- Accepted stale write: 0.
- Duplicate protected mutation: 0; duplicate receipt/no-op đã quan sát.
- Double ownership: 0.
- Hard-crash recovery: 3/3 POC-05 subprocess scenarios PASS; renewal/reclaim race subprocess: PASS.
- Association/receipt integrity: 3 targeted tests PASS; cross-run association reuse giữ 1 receipt và 1 protected mutation.
- Fresh lease clock: hai PostgreSQL connections, transaction chờ row lock qua expiry bị `StaleLeaseError`; không chấp nhận stale owner.
- Late terminal association: POC-04 intent/outbox thật được bridge/ACK theo association mới; receipt và protected mutation vẫn lần lượt là 1; scope mới covered.
- Reconciliation cardinality: nhiều collection-run association hợp lệ trong cùng scope dùng `EXISTS`, không crash/false-positive.
- Direct watermark sau claim chưa consume: reject `MissingReceiptError`, job vẫn recoverable; không fake success.
- Recovery latency, CPU/RSS, queue lag và DB/raw growth: chưa đo độc lập; không suy diễn thành production benchmark.

Gate A repeatability: nhóm 8 critical tests gồm concurrent claim, expiry/fencing, stale-after-lock-wait, renewal/reclaim race, real consumer hard crash, bridge ACK, late association và reconciliation đã chạy 3 lần liên tiếp; **24/24 executions PASS**, không quan sát flakiness. Fresh Docker rebuild không hoàn tất vì digest/credential resolution; điều này tách biệt với cached-image source validation.
