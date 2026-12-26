# Failure Injection Matrix — POC-05

Các boundary quan trọng được inject bằng subprocess và `os._exit(70)`. Process cha chỉ ghi PASS sau khi kiểm tra durable state bằng PostgreSQL thật và hoàn tất recovery.

| ID | Boundary | Expected invariant | Recovery | Actual Cloud x86-64 |
|---|---|---|---|---|
| A | Process chết sau claim mutation nhưng trước transaction commit | Không có ghost execution/lease; token chưa tăng | Claim lại từ queue | PASS |
| B | Process chết sau claim transaction commit | Lease cũ còn durable; worker mới không dùng token cũ | Expire lease, `reap_expired`, claim lại token mới | PASS |
| C | Process chết sau protected mutation nhưng trước complete commit | Protected mutation, job completion, receipt/disposition và release cùng rollback | Expire lease, claim lại, commit đúng một mutation | PASS |

Các assertion chung:

- Không có protected mutation duplicate.
- Execution stale không thể complete hoặc heartbeat sau fencing token mới.
- Retry giữ `execution_key` ổn định và attempt tăng đúng.
- Checkpoint vẫn `partial/unresolved` khi có failure/cancel; chỉ chuyển `covered` sau contiguous prefix hoàn tất.

Kết quả suite: **3/3 crash scenarios PASS**, nằm trong tổng **12 tests PASS** trên PostgreSQL 19 container. Đây là hard-crash evidence của host-native test run; Docker test image bị BLOCKED bởi certificate proxy khi cài `uv`.
