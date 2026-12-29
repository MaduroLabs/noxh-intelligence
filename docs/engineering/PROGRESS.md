# Engineering Progress

Updated: 2026-12-29

| Milestone | Status | Evidence / limitation |
|---|---|---|
| POC-01 | PASS | 63 tests PASS trên PostgreSQL 19 native ARM64; live source remains opt-in/blocked by policy |
| POC-03 | PASS historical | 19 tests PASS; migration is still experimental metadata-based DDL |
| POC-04 | PASS có điều kiện | 28 tests PASS trên source integrated, gồm 2 watermark integrity regressions từ remote commit `9de159e`; crash matrix A–J 10/10 historical |
| POC-05 | PASS có điều kiện | Canonical Mac implementation; 26 tests PASS trên PostgreSQL 19 native ARM64; critical race/crash/bridge subset 8 tests × 3 runs PASS |
| Task 8.3 Technology Stack Baseline | COMPLETE — documentation only | [`TECH_STACK_BASELINE.md`](TECH_STACK_BASELINE.md) records the primary v0.1 stack, platform matrix, pinning/license/security policy, alternatives and switching triggers, reconciled Gate A limitations, exact verification commands and unresolved owner decisions |

## Dependency state

Gate A thin slice is now present end-to-end: collection/persistence → transactional outbox → fenced queue/checkpoint. Canonical POC-05 là implementation Mac; remote POC-04 watermark/association integrity remediation được giữ qua branch ancestry và đã chạy lại trong integration validation. Remote POC-05 implementation được supersede để tránh hai queue model cạnh tranh.

Gate A acceptance recommendation: **PASS có điều kiện / READY WITH NON-BLOCKING WARNINGS** trong phạm vi experimental. Bước tiếp theo sau independent review là 8.3 Technology Stack Baseline Finalization, sau đó Project Scaffolding; chưa bắt đầu trong checkpoint này.

Task 8.3 đã hoàn tất ở phạm vi tài liệu. Baseline chọn hướng Python/FastAPI/PostgreSQL-backed execution/local raw adapter với lockfile policy và giữ rõ các phần deferred/conditional/rejected. Exact runtime pins, provider/auth/backup/hosting/OCR/AI decisions vẫn là owner decision unresolved. Project Scaffolding và POC-02 chưa bắt đầu.

Documentation verification cho Task 8.3: `git diff --check` PASS; không cài dependencies, không provision infrastructure, không chạy live collection hoặc API có phí.

Independent artifact review sau execution MyDot bị phân loại `UNKNOWN` (2026-12-29): **PASS trong phạm vi documentation-only**. Cả `TECH_STACK_BASELINE.md` và thay đổi trong tài liệu này đã được đối chiếu với acceptance criteria 8.3, Architecture/Domain decisions và Gate A reports; các giới hạn cached Docker, cross-architecture, parser/OCR, backup/restore, resource benchmark, provider và migration vẫn được giữ rõ. Không phát hiện secret, PII, nội dung không liên quan hoặc claim production-readiness không có điều kiện. Owner approval cho baseline là **PENDING tại thời điểm review** và được ghi nhận **ACCEPTED for planning purposes** trong commit tiếp theo; review artifact này không reconcile hay đánh dấu thành công execution MyDot trước đó.

Owner acceptance (2026-12-29): **ACCEPTED for planning purposes** trong phạm vi documentation-only. Artifact acceptance vẫn tách biệt với execution MyDot lịch sử bị phân loại `UNKNOWN`; execution đó không được reconcile hay đánh dấu thành công bởi quyết định này. Tất cả 11 nhóm owner decision trong baseline vẫn là **PENDING** và phải được phê duyệt riêng trước các bước triển khai, provisioning, dữ liệu thật hoặc thay đổi vận hành. Project Scaffolding chưa bắt đầu.

## Current blockers

- Fresh Docker rebuild trên Docker Desktop bị treo ở digest/credential resolution sau khi resolve base digest; cached ARM64 images được dùng với integrated source đã kiểm chứng, nên fresh build vẫn là warning chưa giải quyết.
- Hai migration history POC-05 thử nghiệm không được coi là in-place compatible; populated downgrade bị chặn rõ ràng, không xóa/collapse data.
- Production immutable migrations, multi-host clocks, external broker and throughput/resource benchmarks remain out of scope.
