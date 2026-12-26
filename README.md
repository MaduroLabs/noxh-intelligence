# noxh-intelligence

NOXH Intelligence là hệ thống project-centric theo dõi thông tin nhà ở xã hội, ưu tiên provenance, raw evidence, idempotency và recovery trước khi mở rộng AI/source coverage.

## Trạng thái kỹ thuật

- POC-01: collection HTML/PDF thin slice — historical PASS.
- POC-03: PostgreSQL persistence/identity/provenance — historical PASS.
- POC-04: transactional outbox/crash recovery — independent review PASS có điều kiện sau remediation.
- POC-05: durable job queue, lease/fencing/checkpoint — PASS có điều kiện trên Linux x86-64 host-native với PostgreSQL 19 thật; xem [`experiments/poc-05-job-queue/POC_REPORT.md`](experiments/poc-05-job-queue/POC_REPORT.md).

Roadmap và dependency nằm ở [`docs/engineering/POC_PLAN.md`](docs/engineering/POC_PLAN.md). Không có live collection, credentials hoặc production infrastructure trong repository.
