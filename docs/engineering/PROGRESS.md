# Engineering Progress

Updated: 2026-12-26

| Milestone | Status | Evidence / limitation |
|---|---|---|
| POC-01 | PASS historical | 61 tests PASS; live source remains opt-in/blocked by policy |
| POC-03 | PASS historical | 19 tests PASS; migration is still experimental metadata-based DDL |
| POC-04 | PASS có điều kiện | 28 tests PASS, crash matrix 10/10; independent review fixed watermark integrity; Docker test-image x86-64 blocked by TLS certificate |
| POC-05 | PASS có điều kiện | 12 tests, 3 hard-crash scenarios, migration round-trip PASS on PostgreSQL 19 host-native Linux x86-64; Docker image/ARM64 not run |

## Dependency state

Gate A thin slice is now present end-to-end: collection/persistence → transactional outbox → fenced queue/checkpoint. POC-05 reuses POC-03 contracts and does not alter POC-04 semantics.

Next roadmap milestone is POC-02 (PDF parsing, Vietnamese OCR and parser isolation). POC-08/09/10 remain required before production data/staging/production resource claims; POC-06 and POC-07 remain source-priority/intelligence milestones under their documented gates.

## Current blockers

- The Cloud environment cannot build the test image because pip cannot validate the proxy certificate while fetching `uv==0.9.17`; host-native PostgreSQL evidence is recorded separately and is not substituted for image acceptance.
- POC-05 has no native ARM64 run in this session.
- Production immutable migrations, multi-host clocks, external broker and throughput/resource benchmarks remain out of scope.
