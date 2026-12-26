# Failure Injection Matrix — POC-04 final remediation

Các boundary quan trọng được inject trong subprocess bằng `os._exit(70)`. Process cha chỉ ghi PASS sau khi process con chết và PostgreSQL/filesystem được kiểm tra. Không dùng exception đơn thuần để thay cho hard-crash evidence.

| ID | Boundary | Durable state trước crash | Durable state sau crash | Recovery action | Expected invariant | Actual Mac ARM64 |
|---|---|---|---|---|---|---|
| A | Trước raw write | Chưa có raw/metadata | Không có raw/DB metadata | Không replay | Không tạo evidence giả | PASS |
| B | Sau raw write, trước metadata transaction | Raw filesystem đang được ghi | Raw sidecar/blob có, RawEvidence không có | Reconcile, giữ orphan chờ policy | Không tự tạo metadata hoặc xóa raw | PASS |
| C | Trong metadata transaction | Raw durable, DB transaction mở | Rollback toàn bộ RawEvidence, Observation, intent, outbox, receipt; raw vẫn orphan | Reconcile rồi replay explicit | Không partial DB metadata/intent/outbox | PASS |
| D | Sau metadata/outbox commit, trước dispatch | Child đã commit intent/outbox | Cùng intent pending; process child đã chết | Scanner dispatch | Committed intent không mất | PASS |
| E | Sau dispatch state commit, trước consumer handoff | Outbox pending | Outbox dispatched, chưa receipt | Redeliver | Dispatch duplicate là bình thường | PASS |
| F | Trước consumer mutation | Outbox dispatched | Không mutation/receipt; intent chưa success | Redeliver | Failure không bị coi là success | PASS |
| G | Sau mutation, trước receipt/transaction commit | Consumer transaction mở | Mutation và receipt cùng rollback | Redeliver | Không mutation không receipt | PASS |
| H | Sau consumer commit, trước outbox ACK | Mutation + receipt commit pending ACK | Receipt/mutation có, outbox dispatched | Duplicate no-op rồi ACK | Không duplicate protected mutation | PASS |
| I | Sau processing success, trước watermark update | Receipt/mutation có, watermark chưa update | Receipt/mutation có, watermark absent; outbox dispatched | Reconcile/replay, update watermark | Watermark không vượt gap | PASS |
| J | Restart khi còn nhiều unresolved downstream | Hai intent pending; child claim một intent | Một dispatched không receipt, một pending | Restart scanner drain cả hai | Không starvation, cả hai có durable receipt | PASS |

Kết quả historical trên Mac ARM64: **10/10 scenarios PASS**. Suite được chạy lại trên Codex Cloud Linux x86-64 host trong PostgreSQL 19 container và vẫn **10/10 PASS**; Docker test image chưa build được do certificate môi trường. `os._exit()` chỉ dùng trong test subprocess; không triển khai crash hook trong production application.

Scenarios E/F/G đều assert recovery result `processed`, đúng `intent_id` có đúng một durable `consumer_receipt`, đúng một protected `NormalizedData` mutation và outbox state `acked`; hard-crash subprocess vẫn giữ nguyên boundary injection.
