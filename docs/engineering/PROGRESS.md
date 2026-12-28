# Engineering Progress

Updated: 2026-12-28

| Milestone | Status | Evidence / limitation |
|---|---|---|
| POC-01 | PASS | 63 tests PASS trên PostgreSQL 19 native ARM64; live source remains opt-in/blocked by policy |
| POC-03 | PASS historical | 19 tests PASS; migration is still experimental metadata-based DDL |
| POC-04 | PASS có điều kiện | 28 tests PASS trên source integrated, gồm 2 watermark integrity regressions từ remote commit `9de159e`; crash matrix A–J 10/10 historical |
| POC-05 | PASS có điều kiện | Canonical Mac implementation; 26 tests PASS trên PostgreSQL 19 native ARM64; critical race/crash/bridge subset 8 tests × 3 runs PASS |

## Dependency state

Gate A thin slice is now present end-to-end: collection/persistence → transactional outbox → fenced queue/checkpoint. Canonical POC-05 là implementation Mac; remote POC-04 watermark/association integrity remediation được giữ qua branch ancestry và đã chạy lại trong integration validation. Remote POC-05 implementation được supersede để tránh hai queue model cạnh tranh.

Gate A acceptance recommendation: **PASS có điều kiện / READY WITH NON-BLOCKING WARNINGS** trong phạm vi experimental. Bước tiếp theo sau independent review là 8.3 Technology Stack Baseline Finalization, sau đó Project Scaffolding; chưa bắt đầu trong checkpoint này.

## Current blockers

- Fresh Docker rebuild trên Docker Desktop bị treo ở digest/credential resolution sau khi resolve base digest; cached ARM64 images được dùng với integrated source đã kiểm chứng, nên fresh build vẫn là warning chưa giải quyết.
- Hai migration history POC-05 thử nghiệm không được coi là in-place compatible; populated downgrade bị chặn rõ ràng, không xóa/collapse data.
- Production immutable migrations, multi-host clocks, external broker and throughput/resource benchmarks remain out of scope.
