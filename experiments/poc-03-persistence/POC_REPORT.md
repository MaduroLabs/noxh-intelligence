# POC-03 Report — PostgreSQL Persistence & Identity

**Kết luận remediation:** Data Integrity `PASS` trên PostgreSQL thật trong fresh dedicated database ở cả Docker Linux ARM64 từ macOS ARM64 (báo cáo gốc) và Docker Linux x86-64 trên Ubuntu (recovery checkpoint). Kết luận tổng thể vẫn `pass có điều kiện`, không phải production benchmark.

## 1. Checkpoint khôi phục

- Repository: `/Volumes/Transcend/noxh-intelligence`
- Branch: `main`
- `HEAD` trước remediation: `1e0ed62 test: restore collection PoC and verify offline x86-64 builds`; các thay đổi remediation hiện tại chưa commit và không push.
- Git status trước remediation: recovered source/documentation còn uncommitted; không reset hoặc overwrite dirty worktree.
- Baseline đã đọc: `docs/product/`, `docs/research/`, `docs/architecture/`, `docs/domain/`, `docs/engineering/`.
- POC-03 ban đầu có 14 test function gồm 13 identity/provenance scenario và 1 migration scenario. Remediation giữ nguyên 14 scenario gốc, thêm regression/guard/lifecycle coverage; final suite hiện có 19 test pass.
- Recovery checkpoint Ubuntu dùng source đã khôi phục trước POC-01 remediation; không đại diện cho toàn bộ working tree Mac chưa commit.

Phạm vi được giữ ở POC-03. Các bảng/boundary thuộc outbox, checkpoint, lease/fencing, DLQ, backup/restore, parser isolation và resource benchmark không được tuyên bố đã hoàn thành; chúng thuộc PoC khác hoặc phần mở rộng sau.

## 1A. Ubuntu Linux x86-64 recovery validation

- Host: Ubuntu Linux x86-64, 8 CPU, 7.5 GiB RAM, khoảng 117 GiB disk trống; Docker Engine 29.1.3 và Compose 2.40.3.
- Build dùng cached `python:3.12-slim-bookworm`, `--network none`, `--pull=false`, `--platform linux/amd64`; 30 wheel offline gồm `uv==0.9.17`, runtime lock union và build-system `setuptools==80.9.0`/`wheel==0.45.1`.
- Local POC-03 package build offline thành công bằng legacy setuptools backend; installed metadata đối chiếu với lockfile đạt 20/20 package, không đổi `uv.lock`.
- Test image: `noxh-poc03-test-offline:latest`; PostgreSQL image `postgres:19`; fresh dedicated volume `noxh-poc03-pgdata-v19-ubuntu-x86-r2`.
- Integration/migration suite trên PostgreSQL thật: **19 passed**; Alembic revision sau test là `0001_initial`.
- `fixtures/manifest.json` là synthetic scenario manifest của recovery source; không có live collection hoặc external raw fixture bytes.

## 2. Công việc đã hoàn thành

- Sửa `uuid_column` để truyền được positional SQLAlchemy constraints; lỗi import trước đó làm test collection fail.
- Gia cố schema bằng composite FK/unique key để `source_id` phải nhất quán với entry point, collection run, source item và raw evidence.
- Thêm check raw purge: `purged` phải có `purged_at`, trạng thái khác không được giả tạo `purged_at`.
- Làm canonical URL ở entry point và chuẩn hóa native ID trước khi tạo identity.
- Làm observation idempotency kiểm tra toàn bộ payload bất biến, không silently đổi observation cũ.
- Làm normalized data retry idempotent; cùng observation + normalizer version + payload trả cùng ID, payload khác bị reject.
- Bắt buộc Source Item đã nằm trong observation chain trước khi link Content Version.
- Evidence raw phải đúng raw artifact của observation; normalized/content version phải cùng provenance chain. Khi một Observation có cả association `observed` và `derived`/`relinked` cho cùng ContentVersion, anchor phải dùng explicit link hoặc link của NormalizedData; content-only anchor mơ hồ bị reject.
- EvidenceAnchor retry cùng semantic location và immutable payload trả lại anchor ID cũ; payload khác tại cùng location bị reject, nên processing retry không append duplicate anchor.
- Raw availability transition ghi audit; purge vẫn giữ anchor/provenance và biểu diễn raw là unavailable qua state.
- Sửa Compose cho layout `PGDATA` của PostgreSQL 18+; dùng volume POC riêng `noxh-poc03-pgdata-v19-r4` và bỏ bind-mount test để chạy được khi Transcend chưa được Docker Desktop File Sharing.
- Thêm `.dockerignore`, dùng `uv.lock` với `uv sync --locked`, README tái lập và manifest 14 scenario synthetic.
- Tách `source_item_id_snapshot` bất biến khỏi association `observation.source_item_id`; replay original ObservationInput sau delayed linking trả lại ID cũ, còn payload snapshot khác bị reject.
- Thêm composite association FK cho Observation→CollectionRun/EntryPoint, ObservationContentLink→Observation/ContentVersion/SourceItem, NormalizedData→ContentLink và EvidenceAnchor→Raw/Content/Normalized chain.
- Thêm partial unique index bảo đảm một active `observed` ContentVersion trên mỗi Observation; `derived`/`relinked` là association semantics riêng và bắt buộc `link_reason`, không được tạo association correction mơ hồ.
- `mark_raw_availability()` dùng row lock, transition matrix, no-op cùng state, giữ nguyên `purged_at`, cấm purge→available và ghi audit atomic trong caller transaction.
- `create_normalized_data()` preflight compatibility và dùng savepoint cho link + normalized insert; caller vẫn sở hữu outer transaction.
- Thêm safety guard yêu cầu explicit dedicated database opt-in trước upgrade/downgrade/truncate.
- Dùng volume fresh `noxh-poc03-pgdata-v19-r4` cho integration remediation; các volume cũ không bị migrate hoặc xóa.

## 3. Đối chiếu 14 scenario

| ID | Scenario | Kết quả | Invariant chính |
|---|---|---|---|
| POC03-01 | Nhiều observation của A | PASS | Một Content Version, nhiều Observation/link |
| POC03-02 | A→B→A | PASS | Version A cũ được dùng lại, Observation mới vẫn tồn tại |
| POC03-03 | Retry cùng observation key | PASS | Không duplicate, payload retry khác bị reject |
| POC03-04 | Native ID, URL đổi | PASS | Source Item identity ổn định theo native ID |
| POC03-05 | Cùng nội dung ở hai source | PASS | Không chia sẻ Source Item cross-source |
| POC03-06 | Raw hash khác, normalized tương đương | PASS | Raw/Content Version tách khỏi normalized layer |
| POC03-07 | Parser/normalizer đổi | PASS | Content Version không đổi; incompatible retry với ContentVersion khác bị reject và không để lại link |
| POC03-08 | Fetch failure trước identity | PASS | Giữ source/entry/run/locator; không tạo item/raw giả |
| POC03-09 | Resolve identity trễ | PASS | Replay ObservationInput gốc trả lại ID cũ; link được audit; không rewrite `observed_at` |
| POC03-10 | Concurrent Source Item insert | PASS | Unique business identity chỉ còn một row |
| POC03-11 | Cross-source provenance | PASS | Service và composite FK PostgreSQL đều reject |
| POC03-12 | Raw purge | PASS | Metadata/anchor/audit còn; availability là `purged` |
| POC03-13 | Transaction rollback | PASS | Không còn structured metadata sau rollback |
| POC03-14 | Migration upgrade/downgrade/upgrade | PASS | Alembic tạo lại schema lõi; 14 bảng public ở head |

Chi tiết machine-readable ở [`fixtures/manifest.json`](fixtures/manifest.json). Final command trên PostgreSQL thật: `19 passed` (fresh volume `r4`), không warning.

## 4. Invariant đã chứng minh

Đã chứng minh trong phạm vi POC-03: identity Source Item không phụ thuộc observation time; Content Version A→B→A; retry original ObservationInput sau delayed linking không duplicate/không xóa resolved link; payload snapshot thực sự khác bị reject; native ID giữ identity khi URL đổi; cross-source không trộn identity; fetch failure không tạo UUID giả; raw hash/source content hash/normalized hash là các lớp riêng; raw purge không tạo provenance giả; raw lifecycle retry/concurrent transition không duplicate audit; evidence anchor không cross chain và không chọn nhầm association khi observed/derived cùng tồn tại; normalized retry incompatible không để lại link mutation nhờ savepoint; transaction rollback nhiều bảng không để partial metadata; database FK/check/unique/partial unique constraint hoạt động trên PostgreSQL.

Chưa chứng minh: checkpoint không skip gap, stale worker/fencing, transactional outbox/consumer receipt, AI policy gate, merge/unmerge, claim conflict, backup/restore và resource target VPS. Đây là giới hạn phạm vi, không phải assertion bị làm yếu.

## 5. Runtime/dependency/image đã đo trên Mac ARM64

| Thành phần | Kết quả thực tế |
|---|---|
| Host OS | macOS 26.5.1 |
| Host architecture | `arm64` |
| Host Python | 3.14.3; không dùng để chạy PoC |
| Docker Engine | 28.2.2, server Linux/ARM64 |
| Docker Compose | 2.36.2-desktop.1 |
| Image runtime | `python:3.12-slim-bookworm`, digest build context `sha256:44cf1793…` |
| Python trong image | 3.12.16 |
| uv trong image | 0.9.17 |
| PostgreSQL | 19.0 Debian, `aarch64-unknown-linux-gnu`, 64-bit |
| Test image | `noxh-poc03-test`, Linux/ARM64, final digest `sha256:74d8643f08a09b851dbf69b9cb7614225a3ba63a9e2f729d315cdcd68863113a`, size khoảng 101.8 MB |
| PostgreSQL image | `postgres:19`, Linux/ARM64, image ID `sha256:4ea94de574c17f0372722806c949757050fbb1cd7648410fe45d6bba275cc00e`, size khoảng 168.4 MB |
| Lockfile | `uv lock --check` PASS; 20 packages resolved |

Dependency chính trong lockfile: Alembic 1.20.1, SQLAlchemy 2.0.59, psycopg 3.3.10, Pydantic 2.14.4, pytest 9.2.0. Đây là version resolve tại ngày chạy PoC, không phải baseline production lock ngoài phạm vi POC.

## 5A. Ubuntu x86-64 image và dependency validation

| Thành phần | Kết quả recovery checkpoint |
|---|---|
| Runtime image | `python:3.12-slim-bookworm`, Python 3.12.16, `uv==0.9.17` |
| Test image | `noxh-poc03-test-offline:latest`, image ID `sha256:fb7ea3aca7c017bd4cbc8407e91c475ae574aa8e23540f0543d0eb390d10d57a` |
| Wheelhouse | 30/30 artifact filename/version/tag/ZIP/SHA-256 PASS; no network trong build |
| Build-system | `setuptools==80.9.0`, `wheel==0.45.1`; local sdist/wheel build PASS |
| Lock validation | `uv lock --check --offline` PASS; installed-vs-lock 20/20 PASS |
| PostgreSQL | `postgres:19`, fresh volume `noxh-poc03-pgdata-v19-ubuntu-x86-r2` |
| Tests | **19 passed in 0.70s**, migration revision `0001_initial` |

Đây là validation của recovered source trên Ubuntu x86-64, không phải tuyên bố rằng các image/fixture byte của Mac ARM64 đã được khôi phục nguyên dạng.

## 6. Migration và resource observations

- `alembic upgrade head`: PASS.
- `alembic downgrade base`: PASS trong scenario POC03-14.
- `alembic upgrade head` sau downgrade: PASS; revision `0001_initial (head)`.
- Schema sau migration: 14 bảng trong `public`.
- Schema sau migration: toàn bộ 13 POC tables + `alembic_version`; expected composite FK/check/partial unique inventory pass.
- PostgreSQL container snapshot sau final remediation suite: CPU `3.58%`; RSS `46.57 MiB / 7.654 GiB` Docker limit (`0.59%`); network `226 kB / 134 kB`; block I/O `438 kB / 78.5 MB`. Đây không phải benchmark workload remediation.
- Đây là một snapshot của dataset synthetic nhỏ và database idle/near-idle. Không suy ra throughput, p95/p99, chi phí, OOM headroom hoặc benchmark VPS 2 vCPU/4 GB.

## 7. Failure scenarios và xử lý

1. Compose cũ mount `/var/lib/postgresql/data` với `postgres:19`; container fail vì image PostgreSQL 18+ yêu cầu major-specific PGDATA. Đã đổi sang mount parent `/var/lib/postgresql` và volume `-v19`; container ARM64 healthy.
2. `uuid_column` nhận `ForeignKey` positional nhưng helper chỉ nhận keyword; test collection fail. Đã sửa helper và test pass.
3. Docker Desktop từ chối bind-mount Transcend vì path chưa được File Sharing. Không đổi cấu hình global; đã bỏ bind-mount test, dùng source trong image và rebuild sau sửa code.
4. Regression test delayed-link ban đầu fail đúng P1 với payload conflict. Sau khi thêm snapshot association, test pass.
5. Schema remediation không được áp dụng lên các volume cũ `noxh-poc03-pgdata-v19`/`noxh-poc03-pgdata-v19-r2`/`noxh-poc03-pgdata-v19-r3`; Compose dùng fresh `noxh-poc03-pgdata-v19-r4`. Các volume cũ được giữ lại để tránh migration âm thầm.
6. Test database guard reject thiếu opt-in và database name khác, trước khi bất kỳ migration/truncate operation nào.

## 8. Mac ARM64 so với Ubuntu x86-64

**Original Mac ARM64:** build/run/test được ghi nhận trong báo cáo lịch sử với Docker Linux ARM64, volume `noxh-poc03-pgdata-v19-r4` và synthetic database scenarios.

**Ubuntu x86-64 remediation validation:** build/run/test thực tế trên recovered source với offline wheelhouse, image `noxh-poc03-test-offline:latest`, volume `noxh-poc03-pgdata-v19-ubuntu-x86-r2` và 19/19 test PASS. POC-03 vẫn không tuyên bố hoàn thành checkpoint fencing, outbox, raw restore hoặc production parser isolation.

Hai kết quả chứng minh cùng contract chạy trên hai kiến trúc. Ubuntu recovery không chứng minh original Mac working tree hoặc fixture bytes chưa được upload đã được phục hồi byte-for-byte; không có live data trong bất kỳ kết quả nào.

## 9. Baseline, blocker và giới hạn còn lại

Không phát hiện mâu thuẫn cần sửa trong Product/Research/Architecture/Domain Baseline; không chỉnh baseline. Baseline vẫn mô tả physical v0.1 rộng hơn POC-03, gồm source policy/qualification, collection ledger, checkpoint, durable execution/delivery và recovery. Các phần đó chưa được kéo vào POC này để không biến POC-03 thành POC-04/05.

Blocker để gọi đây là production-ready: chưa có raw filesystem adapter thật, physical blob deletion/restore, backup/restore drill, retention policy hoàn chỉnh, outbox/checkpoint/lease, parser isolation và resource benchmark. `trust` authentication chỉ phù hợp local PoC loopback; không dùng production. `postgres:19` là candidate đã đo, chưa phải quyết định major production. Raw purge mới kiểm chứng metadata/state/audit, không tuyên bố đã xóa blob vật lý.

## 10. Files thay đổi

- [`README.md`](README.md) — runbook Mac/Ubuntu và giới hạn.
- [`POC_REPORT.md`](POC_REPORT.md) — báo cáo này.
- [`uv.lock`](uv.lock) — lockfile sinh bằng uv trong container.
- [`fixtures/manifest.json`](fixtures/manifest.json) — 14 synthetic scenarios.
- [`Dockerfile`](Dockerfile), [`docker-compose.yml`](docker-compose.yml), [`.dockerignore`](.dockerignore), [`alembic.ini`](alembic.ini) — runtime/migration/container reproducibility.
- [`src/poc03_persistence/schema.py`](src/poc03_persistence/schema.py) — constraints/FK/checks.
- [`src/poc03_persistence/service.py`](src/poc03_persistence/service.py) — identity/provenance/idempotency/audit enforcement.
- [`tests/test_identity_and_provenance.py`](tests/test_identity_and_provenance.py) — assertions cho database constraint, normalized retry và purge audit.
- [`src/poc03_persistence/test_safety.py`](src/poc03_persistence/test_safety.py), [`tests/test_safety.py`](tests/test_safety.py) — dedicated database destructive-operation guard và unit coverage.
- [`tests/conftest.py`](tests/conftest.py), [`.env.example`](.env.example) — explicit test database opt-in/configuration.
- Ubuntu offline recovery: `recovery/offline-docker/poc03-test.Dockerfile`, `recovery/build-offline-test-images.sh`, `recovery/OFFLINE_BUILD_RUNBOOK.md`.

Không có commit hoặc push được thực hiện.
