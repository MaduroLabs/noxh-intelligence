# POC-01 Report — Source Collection HTML/PDF

**Kết luận:** PASS có điều kiện cho experimental collection vertical slice sau remediation trên Ubuntu Linux x86-64 với Docker, PostgreSQL thật và reconstructed synthetic fixtures. Các P1 finding về attachment identity/coverage, idempotency, source policy gate, HTTP/resource limits, conditional processing, raw storage integrity và parser/provenance đã được sửa và regression coverage được bổ sung. Báo cáo Mac là kết quả lịch sử; không tuyên bố recovery fixtures byte-identical với toàn bộ working tree Mac. Live official-source collection vẫn bị khóa.

## 1. Checkpoint và baseline

- Repository: `/Volumes/Transcend/noxh-intelligence`, branch `main`.
- Checkpoint khôi phục: POC-03 đã PASS technology feasibility/experimental persistence; POC-03 remediation cùng hai integration finding được chạy lại trước khi POC-01 reuse persistence.
- Recovery checkpoint này được khôi phục từ uploaded source trước POC-01 remediation; không đại diện cho toàn bộ working tree Mac chưa commit.
- Baseline đã đối chiếu: `docs/research/SOURCE_REGISTRY.md`, `docs/research/COLLECTION_STRATEGY.md`, `docs/architecture/DATA_PIPELINE.md`, toàn bộ `docs/domain/`, `docs/engineering/POC_PLAN.md` và `experiments/poc-03-persistence/POC_REPORT.md`.
- Không thay đổi Product/Research/Architecture/Domain Baseline.
- Không commit và không push.

Phạm vi dừng ở POC-01. Không tuyên bố hoàn thành POC-02, POC-04/05, durable scheduling, outbox, lease/fencing, OCR, production application hoặc benchmark VPS 4 GB.

## 1A. Ubuntu Linux x86-64 recovery validation

- Host: Ubuntu Linux x86-64, 8 CPU, 7.5 GiB RAM, khoảng 117 GiB disk trống; Docker Engine 29.1.3 và Compose 2.40.3.
- Build dùng cached `python:3.12-slim-bookworm`, `--network none`, `--pull=false`, `--platform linux/amd64`; 30 wheel offline gồm `uv==0.9.17`, runtime lock union và build-system `setuptools==80.9.0`/`wheel==0.45.1`.
- Local POC-01 package được build offline bằng legacy setuptools backend; installed metadata đối chiếu với lockfile đạt 29/29 package, không đổi `uv.lock`.
- Remediation test image: `noxh-poc01-test-offline:latest`; PostgreSQL image `postgres:19`; fresh dedicated volume `noxh-poc01-pgdata-v19-ubuntu-x86-r2`.
- POC-01 recovery baseline: 23 tests passed. POC-01 remediation suite hiện có 45 regression/integration tests trên PostgreSQL thật; POC-03 dependency suite chạy riêng trên fresh volume `noxh-poc03-pgdata-v19-ubuntu-x86-r2` với 19 tests passed; migration revision là `0001_initial`.
- Không live collection, không gọi API có phí và không dùng network ngoài trong build/install.

## 1B. Fixture provenance: original Mac và recovery reconstruction

- `recovery/original-poc01-manifest.json` giữ các digest của bộ synthetic fixture trên Mac ARM64.
- Bốn HTML fixture hiện tại được đánh dấu `reconstructed: true` trong `fixtures/manifest.json`; chúng được tái tạo từ uploaded test contracts, có SHA-256 mới và không được tuyên bố là byte-identical với original Mac.
- Hai PDF fixture được tạo trong test từ deterministic recipes của `tests/support.py`, không lưu raw PDF trong repository. Digest Mac được ghi lại để tham chiếu; recovery checkpoint không tuyên bố byte identity của các PDF đó.
- Vì vậy kết quả Ubuntu chứng minh source/contracts và recovery fixtures chạy đúng, không chứng minh toàn bộ uncommitted Mac working tree hoặc original Mac fixture bytes đã được phục hồi nguyên dạng.

## 2. Official source candidates và capability

| Registry key | URL/capability candidate | Kiểm chứng trong checkpoint | Quyết định |
|---|---|---|---|
| `GOV-HN-01` | [hanoi.gov.vn](https://hanoi.gov.vn/) — HTML listing/detail, PDF attachment candidate | URL/content official candidate đã được research/open/search kiểm tra; chưa chạy direct automated smoke; terms/automation permission chưa xác minh trực tiếp | Giữ trong registry, `live_opt_in=false`, dùng synthetic fixture |
| `GOV-HN-03` | [datafiles.hanoi.gov.vn](https://datafiles.hanoi.gov.vn/) — public PDF detail candidate | Có public PDF URL candidate; chưa thiết lập cadence/crawler permission; chưa chạy direct automated smoke | Giữ trong registry, `live_opt_in=false`, dùng synthetic fixture |

`SourcePolicy` tách `permission_state`, `terms_state`, allowlist host và capability. Không coi public URL là mặc nhiên được phép crawl. Không gọi Facebook và không tìm cách vượt chặn truy cập.

## 3. Implementation và vertical slice

Persistence POC-03 được tái sử dụng bằng path dependency `noxh-poc-03-persistence` trong `pyproject.toml`/`uv.lock`; POC-01 không copy schema/service. Ledger/checkpoint tối thiểu của POC-01 nằm ở hai bảng `poc01_collection_*`, được tạo sau Alembic head của POC-03.

Các thành phần chính:

- `contracts.py`: Source Adapter, capability, listing/detail/PDF/manual contract, provenance, failure classification và disposition.
- `registry.py`: chỉ chứa policy/capability của candidate source; collection core không hard-code website.
- `adapter.py`: generic HTML listing/detail/attachment/manual adapter.
- `fetcher.py` và `security.py`: HTTP boundary, redirect/timeout/size/rate/ETag và DNS/IP policy.
- `parser.py`: lxml HTML và pypdf trong process `spawn`, parser timeout/memory boundary, page-level provenance.
- `raw_store.py`: local filesystem RawEvidenceStore.
- `pipeline.py`: listing → detail → raw → Observation → parse/normalize → SourceItem/ContentVersion → EvidenceAnchor; failure vẫn vào ledger/Observation khi đã có đủ provenance.
- `ledger.py`: item disposition và minimal cursor/checkpoint, không tuyên bố durable checkpoint/fencing.

Vertical fixture flow thực tế đã chứng minh: listing 3 links với 1 duplicate pagination → 2 unique native IDs → 2 HTML detail → 1 PDF attachment → 3 raw artifacts → 3 ContentVersion → 3 normalized records → 4 evidence anchors.

## 3A. POC-01 remediation — root cause và implementation

| Finding | Root cause | Remediation đã thực hiện | Regression coverage |
|---|---|---|---|
| Observation identity collision | Deterministic key không chứa `stable_item_key`, nên hai item khác nhau có thể đụng key khi raw hash giống nhau | Observation namespace v2 dùng canonical JSON serialization của source, run, stable item key và logical identity; retry cùng logical item vẫn giữ nguyên key | Same HTML bytes, same PDF bytes, same listing bytes, same-item replay |
| Attachment identity/partial failure | PDF được persist bằng parent `ListingItem`; attachment failure không vào ledger/checkpoint đúng cách | Mỗi attachment có stable key/hash và Source Item/Observation riêng; ledger giữ parent key/parent observation; parent success tách khỏi attachment coverage; failure, scan, item/request budget đều là unresolved; checkpoint không covered khi còn gap và giữ gap cũ chưa xử lý | Multi-PDF success/failure, scan raw retention, item/request budget, prior-gap preservation |
| End-to-end idempotency | Observation key bị truncate và `observed_at` lấy theo invocation; anchor service insert mù | Namespace + SHA-256 trên full logical identity, timestamp cố định theo collection run; fetch/processing phase tách biệt; POC-03 EvidenceAnchor retry trả lại ID cũ và reject payload khác | Same-run replay, fetch-failure retry, no duplicate Observation/ContentVersion/NormalizedData/EvidenceAnchor |
| Source policy enforcement | Policy metadata tồn tại nhưng adapter không gate operation trước network | Fail-closed `authorize()` theo mode/capability/permission/terms/live opt-in; source host allowlist kiểm tra trong adapter và ngay trước attachment fetch; synthetic/local chỉ nhận transport local; request/attachment budgets | Official unapproved source tạo zero outbound request; attachment host gate; request-budget collection test |
| HTTP security/resource limits | HTTP error dùng unbounded `aread()`, thiếu total deadline và typed boundary errors; IP policy bỏ qua shared/mapped variants | Bounded streaming cho mọi status và decompressed bytes, total deadline, typed invalid URL/DNS/protocol/redirect/budget errors; reject non-global/shared/IPv4-mapped addresses; giữ URL Host/SNI khi pinned socket | Oversized 4xx/5xx, slow stream, invalid redirect, DNS rebinding, forbidden IP variants, protocol/budget failures |
| Conditional GET/304 | Validator được publish trước khi parse/storage/attachment hoàn tất; 304 không kiểm tra representation; validator chỉ sống trong pipeline memory | Validator chỉ publish sau processing/attachment complete; ledger + raw store được kiểm tra để restore representation ở run mới; 304 thiếu representation là unresolved; parser/storage/attachment failure buộc retry 200; attachment gap ngăn 304 shortcut | 200→parser failure, 200→storage failure, missing 304 representation, unresolved attachment, cross-run 304 |
| Historical gap resurrection | Checkpoint quét mọi unresolved row lịch sử và dùng set resolved của run hiện tại, nên gap đã giải quyết có thể quay lại | Chọn latest ledger disposition theo source, entry point, mode và stable item key; giữ nguyên các row lịch sử để audit | A fail→A success→B success; A failure mới xuất hiện lại |
| PDF scan detection | `normalized_text` của PDF nhiều trang trắng chứa newline separator nên `bool(normalized_text)` là sai | Scan dựa trên `any(extractable_page_text)`, separator không được coi là text | Multi-page blank/image-only; mixed blank/text pages; page offsets |
| Adapter typed failure | `urlsplit()` có thể raise trực tiếp; `collect_item()` chưa bắt `AdapterFailure` từ `fetch_detail()`; redirect chỉ kiểm tra fetcher policy | Malformed/blocked locator được chuyển thành typed item failure và ghi ledger; source allowlist được gắn vào fetcher và kiểm tra trước mỗi redirect hop | Malformed locator, source mismatch, external redirect hop |
| Raw storage integrity | Concurrent quota/write race và retry không verify blob thực tế; metadata content type bị hard-code | Single-writer file lock cho PoC, hash/size/content-type verification, typed corrupt/missing/purged/orphan state, no silent restore; POC-03 raw metadata nhận content type thực tế | Concurrent identical/incompatible write, corrupt retry, missing/purged, listing evidence traceability |
| Parser/provenance | PDF offset không tính separator; max pages kiểm tra sau extraction; parser/resource failures không typed đầy đủ | Offset khớp substring page text với separator; page/output budget trước/giữa extraction; spawn EOF/crash/resource limit typed; HTML parsed document reused for attachment discovery; parser/normalizer signature tách biệt | Page substring/hash, max pages/output budget, malformed/scan/child boundary tests |

Không triển khai production checkpoint/fencing, durable outbox/scheduler hoặc parser security sandbox. Đây là remediation trong phạm vi POC-01; các phần đó vẫn thuộc POC-04/POC-02 hoặc production hardening.

## 4. HTTP collection security

Đã kiểm chứng bằng local `ThreadingHTTPServer` và unit/integration tests:

- chỉ HTTP/HTTPS, chặn URL userinfo và host/port ngoài source/fetcher policy;
- allowlist hostname, DNS resolution và chặn loopback/private/shared/link-local/reserved/multicast/unspecified cùng IPv4-mapped variants cho external policy;
- kiểm tra redirect từng hop; redirect tới localhost bị reject;
- HTTP timeout, total deadline, bounded streaming cho mọi status (kể cả error body), typed status/protocol/DNS failures và request budget;
- rate limiter, item/attachment budget và max depth contract;
- ETag/HTTP 304 conditional request;
- lỗi trả về không chứa credential và URL log dùng redaction;
- Content-Type được kiểm tra cùng file signature trước parser; PDF thiếu `%PDF-` và HTML/PDF mismatch bị reject;
- parser không nhận lệnh trong nội dung HTML như instruction; script/style/template bị loại và lxml dùng `no_network=True`;
- network backend resolve lần cuối ngay trước TCP connect rồi connect vào IP đã qua policy. Regression test mô phỏng DNS trả private ở boundary và bị reject.
- crawl depth và item budget là policy runtime: detail ở depth 1, PDF attachment ở depth 2, `max_items` giới hạn listing và duplicate stable key bị loại.

Local loopback chỉ được phép khi `URLSecurityPolicy(allow_local_test=True)` do test fixture tạo; external registry không bật cờ này. HTTPX 0.28 không public `network_backend`, nên code dùng `httpcore.AsyncConnectionPool` locked trong image để gắn backend; compatibility này đã được kiểm tra với version lock và vẫn là coupling experimental phải review lại khi nâng HTTPX.

Giới hạn còn lại: chưa có kernel/connector pinning nâng cao, TLS certificate policy riêng, egress firewall và full sandbox chống parser exploit. Đây là thin slice POC-01, không phải POC-02 hoàn chỉnh.

## 5. Raw Evidence

`LocalFilesystemRawEvidenceStore` đã kiểm chứng:

- giữ nguyên raw bytes và SHA-256;
- stable storage reference dựa trên hash của stable key, không dùng path input trực tiếp;
- atomic temporary write, `fsync` file và directory trước khi hoàn tất;
- per-artifact limit, aggregate quota, single-writer file lock và path traversal protection;
- retry cùng bytes là no-op; bytes khác tại cùng stable reference bị reject;
- phân biệt metadata tồn tại với blob tồn tại;
- `reconcile()` phân biệt corrupt metadata/blob, missing blob và orphan blob;
- purge giữ metadata `purged`, xóa blob local, retry purge idempotent và `read()` không giả vờ còn bytes.

PDF malformed/scan được raw-store trước khi parser trả failure; vì vậy item lỗi vẫn có raw provenance khi fetch thành công. Filesystem và PostgreSQL không được coi là distributed transaction. Crash giữa hai phase, recovery/restore và physical deletion audit đầy đủ được để lại cho POC-04.

## 6. HTML/PDF parsing, normalization và identity

- HTML: metadata, tiếng Việt Unicode, relative URL, attachment discovery, duplicate listing và native ID.
- PDF: text extraction, metadata, page number/character range/quote hash.
- Malformed PDF: `MALFORMED`; PDF scan không có text: `SCAN_DETECTED`, không tự OCR.
- Raw hash, source content hash và normalized hash là các field/layer riêng.
- HTML source signature = normalized visible text + sorted absolute links; PDF source signature = normalized text + page count.
- Normalizer/parser versions được ghi rõ: `lxml-html-v1`, `pypdf-text-v1`, `unicode-nfc-whitespace-v1`, `poc01-normalizer-v1`.
- Whitespace/layout variation không mặc định tạo ContentVersion mới; native ID ổn định khi URL thay đổi; nội dung A→B→A tạo/reuse đúng version; reprocessing không sửa ContentVersion identity.
- Identity/provenance association reuse `observed` link explicit. Nếu POC-03 có cả `observed` và `derived`/`relinked`, EvidenceAnchor dùng explicit link hoặc association của NormalizedData, không tự chọn link đầu tiên. Association derived/relinked bắt buộc reason.

## 7. Automated test results

Recovery baseline trên Mac/Ubuntu trước remediation là 23 tests. Lệnh remediation cuối được chạy trong rebuilt offline image trên Docker Linux x86-64, PostgreSQL `postgres:19` thật, fresh dedicated volume và local fixture server:

```text
45 passed
```

Coverage theo nhóm:

| Nhóm | Nội dung | Kết quả |
|---|---|---:|
| HTTP/security/fetch | scheme, allowlist, userinfo, DNS private/rebinding, forbidden IP variants, redirect, bounded success/error body, total deadline, protocol/DNS/budget, 403/429/5xx, ETag/304, rate limit, timeout, socket boundary | 16 PASS |
| Raw store | hash/bytes/stable ref, idempotency, overwrite conflict, traversal, quota, purge, corrupt/missing/orphan, concurrent identical/incompatible write | 7 PASS |
| Parser | HTML metadata/Unicode/relative PDF/prompt-as-data, PDF pages/offsets, ToUnicode, scan, malformed/signature mismatch, page/output limits | 6 PASS |
| Pipeline/PostgreSQL | vertical slice, policy gate, attachment identity/partial coverage, failure retry/idempotency, conditional processing, item/request budget, prior-gap preservation, raw scan, crawl depth, manual A→B→A/native identity | 16 PASS |
| **Tổng** |  | **45 PASS / 0 FAIL** |

POC-03 regression/migration suite cuối: `19 passed` trên PostgreSQL thật, fresh dedicated volume `noxh-poc03-pgdata-v19-ubuntu-x86-r2`.

Ubuntu x86-64 recovery baseline: POC-01 `23 passed in 24.34s`; final remediation: `45 passed`; POC-03 `19 passed`. Mỗi PoC dùng volume fresh riêng và image rebuilt từ source hiện tại.

### 7A. Current Mac ARM64 handoff validation

Ngày 2026-12-17, Docker Desktop trên MacBook Air ARM64 dùng workflow build thông thường với `python:3.12-slim-bookworm` và `postgres:19` native ARM64. POC-01 chạy `49 passed` trên volume fresh `noxh-poc01-pgdata-v19-arm64-remediation-r1`; POC-03 chạy độc lập `19 passed` trên volume fresh `noxh-poc03-pgdata-v19-arm64-remediation-r1`. Không dùng wheelhouse x86-64, không migrate các volume cũ và không live collect.

Một lần thử chạy POC-03 migration suite trong database POC-01 bị PostgreSQL từ chối khi downgrade vì bảng ledger POC-01 còn FK tới `observation`. Đây là xác nhận isolation boundary giữa hai PoC; validation chính thức dùng database/volume riêng cho từng PoC, không dùng `CASCADE` để che dependency.

Các failure trong vòng sửa được ghi nhận:

1. HTTPX 0.28 không nhận `network_backend`: thay transport bằng locked httpcore pool và pinned DNS backend.
2. Parser process spawn cold start có lúc vượt 5 giây trong image fresh: tăng default timeout lên 10 giây nhưng vẫn giữ timeout hữu hạn; test timeout HTTP vẫn độc lập.
3. PDF raw failure pre-store ban đầu làm success path tạo hai stable raw keys: truyền lại cùng `RawArtifact`/metadata vào persistence, tránh duplicate và vẫn giữ raw scan/malformed.
4. Retry pipeline ban đầu tạo duplicate EvidenceAnchor: POC-03 service nay kiểm tra semantic location + immutable payload và trả lại anchor ID cũ.

Không làm yếu assertion/constraint để pass.

### 7B. Final targeted remediation — Mac ARM64

Sau independent targeted review, final remediation được build và chạy lại trên cùng Docker Desktop native ARM64. POC-01 đạt **61 passed** trên fresh volume `noxh-poc01-pgdata-v19-arm64-final-r1`; POC-03 đạt **19 passed** độc lập trên fresh volume `noxh-poc03-pgdata-v19-arm64-final-r1`. Final POC-03 suite bao gồm migration upgrade/downgrade/upgrade. Lockfiles và dependency versions không thay đổi; `git diff --check` PASS.

Regression coverage mới gồm: observation collision giữa HTML/PDF/listing bytes giống nhau; same-locator cache theo stable item; newer failure không resurrect validator; corrupt attachment chặn HTTP 304 shortcut; historical gap A→success→B→new failure; multi-page blank/mixed-text PDF scan; malformed locator, source mismatch và external redirect hop typed failure. Kết quả này chỉ xác minh Mac ARM64; không tuyên bố final targeted remediation đã chạy trên Ubuntu x86-64.

POC-04 integration preflight chạy lại sau final targeted remediation: validator cache đã bind với effective resource URL/redirect destination, nên cùng native ID nhưng URL đổi không gửi validator cũ; HTTP 304 tạo current-run Observation deterministic và link lại representation gốc mà không tạo duplicate RawEvidence/ContentVersion. Hai regression này nằm trong **61 passed** nói trên. Đây chỉ là preflight cho POC-04, không thay đổi phạm vi POC-01 thành production collection.

## 8. Resource observations

Mac ARM64 resource values below are historical. Ubuntu remediation test run used 8 CPU, 7.5 GiB RAM and Docker Engine 29.1.3; its exact post-run stats were not treated as a production benchmark:

- Original Mac ARM64 report: POC-01 full suite 23 tests/53.48 giây; POC-03 full suite 19 tests/8.06 giây.
- Ubuntu x86-64 recovery baseline: POC-01 23 tests/24.34 giây; POC-03 19 tests/0.72 giây.
- Ubuntu x86-64 remediation: POC-01 45 tests; POC-03 19 tests. Đây là test-run observations, không phải benchmark production.
- Vertical fixture flow: 4 HTTP response (listing + 2 detail + 1 PDF), tổng response bytes xác định từ fixture là khoảng 2,287 bytes; raw blobs thành công khoảng 1,803 bytes trước metadata sidecars.
- POC-01 PostgreSQL snapshot: CPU `0.05%`, RSS `35.04 MiB / 7.654 GiB` (`0.45%`), network `125 kB / 75.1 kB`, block I/O `995 kB / 3.44 MB`.
- POC-03 PostgreSQL snapshot: CPU `3.58%`, RSS `46.57 MiB / 7.654 GiB` (`0.59%`), network `226 kB / 134 kB`, block I/O `438 kB / 78.5 MB`.
- PostgreSQL data directory snapshot sau test là khoảng `65 MB` cho mỗi dedicated volume; chưa có pre-test baseline tách riêng nên không gọi đây là database growth attributable của workload.
- Ubuntu remediation images: POC-01 `amd64/linux`, image ID `sha256:3a4f3f477821…`, khoảng `148.5 MB`; POC-03 `amd64/linux`, image ID `sha256:be7104eb6160…`, khoảng `136.6 MB`.
- PostgreSQL remediation image: `postgres:19`, `amd64/linux`; Mac ARM64 image facts above are historical and are not reused as Ubuntu evidence.
- Peak memory của parser process và CPU per fetch/parse/normalize chưa có profiler riêng; Docker stats chỉ là snapshot sau test, không phải benchmark.

Không suy diễn các số liệu trên thành throughput, p95/p99, OOM headroom, chi phí hoặc benchmark production VPS 4 GB.

## 9. Blocker và giới hạn

- Live official source: capability chỉ ở mức candidate/registry; `live_checked=false`, live smoke opt-in không chạy do terms/automated permission chưa verified.
- Original Mac fixture bytes chưa được khôi phục byte-for-byte; recovery HTML/PDF provenance được ghi riêng ở mục 1B.
- Chưa có OCR cho scan PDF; disposition là needs review/fallback.
- Chưa có production parser sandbox, egress firewall, connector-level DNS pinning nâng cao, scheduling/outbox/lease/checkpoint fencing, raw restore hoặc distributed transaction recovery.
- Không physical blob deletion claim ngoài local purge test; không production application; không VPS provision.

## 9A. POC-01 findings/giới hạn còn chưa remediation

Các finding P1 trong bảng remediation đã được xử lý trong phạm vi experimental code và có regression coverage. POC-01 vẫn chưa đạt production security/operations vì các giới hạn sau:

- Official-source live collection vẫn chưa chạy; `live_opt_in=false`, terms và automated-access permission chưa được xác minh trực tiếp.
- Original Mac fixture bytes chưa được chứng minh byte-identical với reconstructed recovery fixtures; generated PDF digests vẫn là reference cần xác minh riêng.
- Scan PDF chưa có OCR/fallback production; parser sandbox, egress firewall và TLS certificate policy nâng cao chưa hoàn thiện.
- Durable scheduling, outbox, checkpoint fencing, lease/retry orchestration, raw restore/distributed recovery và production resource benchmark chưa được triển khai.
- Không có finding nào trong danh sách trên được che bằng cách làm yếu assertion hoặc đổi dependency trong checkpoint này.

## 10. Files thay đổi

- `README.md`, `POC_REPORT.md`, `pyproject.toml`, `uv.lock`, `Dockerfile`, `docker-compose.yml`, `.env.example`, `.dockerignore`, `.gitignore`.
- `src/poc01_collection/contracts.py`, `registry.py`, `adapter.py`, `security.py`, `fetcher.py`, `parser.py`, `raw_store.py`, `ledger.py`, `pipeline.py`.
- `fixtures/listing.html`, `detail-a.html`, `detail-b.html`, `detail-scan.html`, `fixtures/manifest.json`.
- `tests/conftest.py`, `support.py`, `test_security_and_fetch.py`, `test_raw_store.py`, `test_parser.py`, `test_collection_pipeline.py`.
- POC-03 regression files: `src/poc03_persistence/schema.py`, `service.py`, `tests/test_identity_and_provenance.py`, `tests/test_z_migration.py`, `fixtures/manifest.json`, `README.md`, `POC_REPORT.md`, `docker-compose.yml`.
- Ubuntu offline recovery: `recovery/offline-docker/poc01-test.Dockerfile`, `recovery/offline-docker/poc03-test.Dockerfile`, `recovery/build-offline-test-images.sh`, `recovery/OFFLINE_BUILD_RUNBOOK.md`.

Không commit, không push. Hai PostgreSQL container sẽ được stop sau review checks; các volume POC-01/POC-03 và volume dự án khác không bị xóa.
