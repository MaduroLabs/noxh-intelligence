# noxh-intelligence

NOXH Intelligence là hệ thống project-centric theo dõi thông tin nhà ở xã hội, ưu tiên provenance, raw evidence, idempotency và recovery trước khi mở rộng AI/source coverage.

## Trạng thái kỹ thuật

- POC-01: collection HTML/PDF thin slice — historical PASS.
- POC-03: PostgreSQL persistence/identity/provenance — historical PASS.
- POC-04: transactional outbox/crash recovery — 28 tests PASS, gồm watermark/association integrity remediation.
- POC-05: durable job queue, lease/fencing/checkpoint — canonical Mac implementation; 26 tests PASS trên PostgreSQL 19 native ARM64; xem [`experiments/poc-05-job-queue/POC_REPORT.md`](experiments/poc-05-job-queue/POC_REPORT.md).

## Gate A integration checkpoint

Gate A đã được reconcile trên nhánh integration riêng. POC-05 giữ implementation Mac làm canonical vì đã bao phủ stable domain identity, cross-run reuse, association-aware provenance, fencing/lease, protected mutation, POC-04 bridge, checkpoint/watermark và reconciliation. Remote delivery branch được giữ ancestry và các remediation POC-04 watermark integrity của commit `9de159e` đã được xác nhận tương thích.

Remote POC-05 queue implementation không được giữ song song. Hai migration history thử nghiệm không tương thích nên không có automatic in-place migration giữa remote schema và canonical Mac schema; migration downgrade có populated data sẽ fail rõ ràng để bảo toàn dữ liệu.

Validation hiện tại dùng Docker cached images đã xác minh `linux/arm64` và PostgreSQL 19, với source integrated được chép vào container. Fresh Docker rebuild bị giới hạn ở bước Docker Desktop resolve digest/credential; đây là non-blocking reproducibility warning, không được ghi nhận là build PASS.

Roadmap và dependency nằm ở [`docs/engineering/POC_PLAN.md`](docs/engineering/POC_PLAN.md). Không có live collection, credentials hoặc production infrastructure trong repository.
