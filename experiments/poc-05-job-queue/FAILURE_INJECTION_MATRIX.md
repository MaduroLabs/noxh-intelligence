# Failure injection matrix

POC-05 không thay thế crash matrix POC-04. Các boundary filesystem/metadata/outbox của POC-04 vẫn giữ kết quả historical **A–J 10/10 PASS**. POC-05 bổ sung hard process termination cho claim/protected transaction và recovery của processing watermark.

| Boundary | Expected | Actual |
|---|---|---|
| A. Trước raw write | Không tạo job/protected state | Thuộc POC-04; không chạy lại tại POC-05 |
| B. Sau raw write trước metadata | Chỉ có orphan raw, không fake metadata | Thuộc POC-04; không chạy lại tại POC-05 |
| C. Trong metadata transaction | DB rollback toàn bộ | POC-04 A–J historical: PASS |
| D. Sau intent/outbox commit trước dispatch | Durable intent vẫn replayable | POC-04 A–J historical: PASS |
| E. Sau dispatch trước handoff | Redelivery không mất intent | POC-04 A–J historical: PASS |
| F. Trước consumer mutation | Không receipt/success giả | POC-05 tampered/cancel tests: PASS |
| G. Sau protected mutation trước receipt commit | Protected transaction rollback; protected state, mutation, receipt, checkpoint và ACK không để partial state | POC-05 real `consume()` subprocess `os._exit(70)`: PASS; sau reclaim chỉ 1 mutation/receipt |
| H. Sau consumer commit trước ACK | Receipt/mutation duplicate-safe | POC-04 H historical; POC-05 duplicate no-op: PASS |
| I. Sau ACK trước watermark update | Receipt durable, watermark chưa covered; recovery replay | POC-05 restart test: PASS |
| J. Restart với nhiều unresolved jobs | Resume mọi job đủ điều kiện, không starvation | POC-05 multi-job restart: PASS |

Hard crash được thực hiện trong process con thật; không thay bằng exception rồi coi là process recovery. POC-05 có cả crash sau claim, crash trong transaction protected legacy fixture và crash ngay trong transaction `consume()`; case consumer là acceptance path chính.

Lease boundary regression dùng hai PostgreSQL connections: transaction bắt đầu trước expiry nhưng bị block sau row lock không được dùng timestamp cũ để giữ ownership; `clock_timestamp()` sau lock reject stale owner. Late association không được xem là crash recovery shortcut: nếu receipt/bridge provenance không compatible thì giữ unresolved, không ACK giả, không tạo mutation giả.

Gate A integrated validation trên PostgreSQL 19 native ARM64 giữ các kết quả trên: full POC-05 **26/26 PASS**, POC-04 watermark/association regressions **28/28 PASS**, và nhóm critical race/crash/bridge **8 tests × 3 runs PASS**. Không có P0/P1 integrity finding còn mở trong phạm vi experimental; scheduler/broker/distributed ownership và performance vẫn ngoài phạm vi.
