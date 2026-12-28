# Queue technology decision

Ngày đánh giá: 2026-12-19. Phạm vi: thin slice experimental trên PostgreSQL hiện có của POC-03/04.

## Kết luận

Chọn **PostgreSQL-backed queue do POC-05 triển khai tối thiểu bằng SQLAlchemy Core + psycopg**. Không thêm Procrastinate vào dependency.

Lý do chính: yêu cầu acceptance không chỉ là task scheduling. Nó yêu cầu một fencing token monotonic theo protected resource, validation token cùng protected mutation, provenance validation, processing watermark không vượt unresolved gap và reconciliation giữa POC-04 intent/outbox với consumer state. Những invariant này phải nằm trong transaction và constraint của schema domain hiện tại. Thêm queue library vẫn cần một lớp protected-state/fencing riêng, làm tăng hai state model trong cùng thin slice.

## So sánh build vs buy

| Tiêu chí | PostgreSQL queue POC-05 | Procrastinate |
|---|---|---|
| Transactional enqueue | Có: `enqueue_job()` chạy trong transaction caller; job identity unique | Có: tài liệu chính thức hỗ trợ defer trên external DB connection trong transaction do caller quản lý |
| Durable jobs/restart | Có, schema prefixed và migration immutable | Có, PostgreSQL lưu task/job state |
| Concurrent claim | Có: `FOR UPDATE SKIP LOCKED` trên durable job và row lock trên resource scope | Có: worker/job manager dùng PostgreSQL locking; API có queue/lock semantics |
| Lease/heartbeat/retry | Lease expiry và heartbeat DB-clock; retry state/failure history do PoC05 sở hữu | Có retry strategy, worker heartbeat và stalled-job recovery |
| Fencing theo protected resource | Có, token monotonic `poc05_lease_scope` | Không dùng trực tiếp thay cho contract fencing/protected mutation của NOXH; vẫn phải xây lớp kiểm tra riêng |
| Atomic protected mutation | Có: current owner/token/expiry được lock và kiểm tra trong cùng transaction | Task completion không tự biểu diễn Observation provenance, protected mutation hay POC-04 watermark |
| Checkpoint semantics | Có collection marker độc lập với processing watermark và unresolved gap | Cần lớp domain riêng bên ngoài task status |
| Operational complexity | Thấp cho PoC; tăng mạnh nếu tiến tới production scheduler | Giảm boilerplate worker/retry nhưng thêm dependency/schema/model và integration layer |

Procrastinate hiện mô tả mình là PostgreSQL task queue cho Python, dùng PostgreSQL để lưu task definitions, manage locks/dispatch và hỗ trợ retry; quickstart cũng yêu cầu apply schema riêng. Tài liệu external-connection có pattern transactional deferral. Xem [repository chính thức](https://github.com/procrastinate-org/procrastinate), [API reference](https://procrastinate.readthedocs.io/en/main/reference.html), [external connection](https://procrastinate.readthedocs.io/en/main/howto/production/external_connection.html) và [stalled-job recovery](https://github.com/procrastinate-org/procrastinate/blob/main/docs/howto/production/retry_stalled_jobs.md?plain=true).

## Quyết định kỹ thuật

- Không dùng queue library chỉ để tuyên bố exactly-once hoặc fencing.
- Giữ `logical_key` ổn định qua retry; `execution` là attempt và lease token là ownership epoch.
- Dùng PostgreSQL row locking/CAS trước khi cân nhắc production scheduler hay broker.
- Nếu sau này dùng Procrastinate cho dispatch, cần giữ POC-05 fencing/protected-state validation và watermark ở domain layer; không coi API lock của thư viện là thay thế.

## Kết quả remediation targeted

Không đổi lựa chọn công nghệ. PostgreSQL queue vẫn là thin slice phù hợp vì remediation cần association-aware checkpoint, durable receipt validation và canonical lock ordering trong cùng domain transaction. Đây không phải quyết định triển khai production scheduler; Procrastinate vẫn chỉ là phương án cần đánh giá lại nếu sau này tách dispatch khỏi protected-state layer.

## Gate A canonicalization — 2026-12-28

Manual architecture decision chọn implementation Mac local làm canonical. Remote delivery branch được giữ ancestry và POC-04 watermark/observation/association/outbox/receipt/protected-mutation validation từ `9de159e` được retain; remote POC-05 queue implementation bị supersede vì có logical identity, association và migration model khác, không được giữ song song.

Canonical semantics cần bảo toàn gồm stable domain identity/cross-run reuse, stable execution key, association-aware provenance, lock order `logical_job -> job_association -> lease_scope -> execution -> execution_lease -> checkpoint_scope -> checkpoint_item -> bridge -> protected_state -> consumer_receipt -> protected_mutation`, PostgreSQL `clock_timestamp()`, lease renewal/fencing/stale rejection, retry/DLQ/cancellation/needs_review, durable receipt/protected mutation, collection checkpoint độc lập processing watermark, late association và reconciliation.

Migration boundary là explicit: Mac dùng bốn revision `0001_poc05_job_queue` đến `0004_bridge_intent_cardinality`; remote dùng history khác bắt đầu từ POC-03 baseline. Không tuyên bố automatic in-place compatibility. Downgrade populated schema fail rõ ràng thay vì xóa hoặc collapse association/bridge data.
