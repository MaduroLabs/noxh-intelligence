# POC-01 — Source Collection HTML/PDF

POC này kiểm chứng vertical slice thu thập HTML/PDF ở mức experimental: Source Registry → Collection Run → listing/detail/PDF → raw filesystem → Observation → parse/normalize → Source Item/Content Version → provenance. Đây không phải production application và không hoàn thành POC-02, POC-04 hoặc POC-05.

## Kết luận

Local synthetic fixture suite và remediation regression chạy PASS trên PostgreSQL thật trong Docker Linux ARM64 từ MacBook Air ARM64 (báo cáo lịch sử) và Docker Linux x86-64 trên Ubuntu (recovery/remediation validation). Official Hanoi sources đã được xác định URL/content candidate nhưng live collection vẫn bị khóa: điều khoản thu thập và quyền automated access chưa được xác minh trực tiếp. Kết quả Ubuntu dùng recovered/reconstructed fixtures, không tuyên bố byte-identical với toàn bộ fixture Mac chưa commit.

Hai policy được giữ trong registry:

- `GOV-HN-01`: [Cổng thông tin điện tử Hà Nội](https://hanoi.gov.vn/), candidate HTML listing/detail/PDF.
- `GOV-HN-03`: [Tệp dữ liệu công khai Hà Nội](https://datafiles.hanoi.gov.vn/), candidate PDF detail.

`live_opt_in` của cả hai policy là `false`. Không Facebook scraping, không vượt hạn chế truy cập, không gọi API có phí.

## Runtime và dependency

- Historical Mac environment: macOS 26.5.1 ARM64, Docker Engine 28.2.2, Compose 2.36.2.
- Remediation validation environment: Ubuntu Linux x86-64, 8 CPU, 7.5 GiB RAM, Docker Engine 29.1.3, Compose 2.40.3.
- Runtime trong image: Python 3.12.x (`python:3.12-slim-bookworm`), không dùng Python host 3.14.
- `uv` 0.9.17 chạy trong image; host không cần cài uv.
- PostgreSQL validation image: `postgres:19`; Ubuntu remediation dùng fresh dedicated volumes, không migrate volume cũ.
- Dependency chính trong lock: SQLAlchemy 2.0.59, psycopg 3.3.10, Alembic 1.20.1, HTTPX 0.28.1, lxml 5.4.0, pypdf 6.21.4, pytest 9.2.0.
- Persistence được tái sử dụng bằng path dependency tới [`../poc-03-persistence`](../poc-03-persistence), không copy schema/service.
- Không thêm Playwright, Tesseract hoặc OpenAI SDK.

## Chạy lại trên macOS ARM64

```bash
cd experiments/poc-01-collection
docker compose build test
docker compose run --rm test pytest
docker compose stop postgres
```

Compose dùng database dedicated `noxh_poc03`, user `poc03`, volume riêng `noxh-poc01-pgdata-v19-ubuntu-x86-r2` cho Ubuntu remediation và port loopback `127.0.0.1:55433`. Pytest kế thừa safety guard POC-03; `TRUNCATE`/Alembic chỉ được phép khi có `POC03_ALLOW_DESTRUCTIVE_TEST_DB=1` và đúng database/user/endpoint. Không dùng `docker compose down -v`; không xóa volume PoC hoặc volume dự án khác.

Dockerfile dùng `uv sync --locked`; test command dùng `uv run --locked`. Sau khi đổi code, build lại image vì source được copy vào image, không bind-mount workspace.

## Tái lập trên Ubuntu Linux x86-64

Dùng cùng runbook. Có thể kiểm tra:

```bash
uname -m
docker version --format 'server={{.Server.Version}} arch={{.Server.Arch}}'
```

Recovery/remediation validation Ubuntu x86-64 đã PASS trên PostgreSQL thật và image offline. Để tái lập build image từ repository root, đặt 30 wheel vào wheelhouse rồi chạy `./recovery/build-offline-test-images.sh`; script dùng cached base image, build-system cố định `setuptools==80.9.0`/`wheel==0.45.1`, `--network none` và `--pull=false`. Không cần cài uv, PostgreSQL native hoặc Python 3.12 trên host.

## Contract và security boundary

`contracts.py` định nghĩa Source Adapter, capability, listing item, fetch/parse/provenance result, failure classification và item disposition. `GenericHTMLSourceAdapter` chỉ xử lý contract chung; website-specific policy nằm trong registry, không hard-code website vào collection core.

HTTP boundary kiểm tra scheme, userinfo, source/fetcher host allowlist, DNS/IP, private/shared/loopback/link-local/metadata và IPv4-mapped IPv6, từng redirect hop, bounded streaming cho cả response lỗi, resource budget, total deadline, request budget, rate limit và redacted error detail. Network backend resolve lần cuối ngay trước TCP connect rồi connect tới IP được policy cho phép; test có cả DNS private/rebinding case. Local loopback chỉ mở với `allow_local_test=True` trong fixture test.

Parser chạy process `spawn`, lxml `no_network=True`, loại script/style/template, giới hạn thời gian/bộ nhớ/output, kiểm tra max pages trước extraction và pypdf `strict=False` trong boundary. Child crash/EOF và resource exhaustion trở thành typed failure. Đây là thin slice isolation cần cho POC-01, không phải tuyên bố hoàn tất POC-02. TLS policy nâng cao và sandbox chống parser exploit vẫn cần review riêng.

## Raw evidence và identity

`LocalFilesystemRawEvidenceStore` giữ nguyên bytes, SHA-256, stable reference, atomic write + fsync file/directory, quota, per-artifact limit, single-writer file lock cho quota/concurrent write, không overwrite bytes khác, retry idempotent, path traversal protection, purge state, corrupt/missing/orphan reconciliation. PostgreSQL metadata và filesystem không được coi là distributed transaction; crash giữa hai hệ thống cần reconciliation tiếp theo.

Content signatures tách biệt:

- raw hash: SHA-256 bytes lưu trên filesystem/metadata;
- source content hash: signature của visible HTML normalized text + links, hoặc PDF normalized text + page count;
- normalized hash: SHA-256 normalized text;
- parser/normalizer version: `lxml-html-v1`, `pypdf-text-v1`, `unicode-nfc-whitespace-v1`, và `poc01-normalizer-v1`.

Whitespace/layout HTML và parser version không mặc định tạo ContentVersion mới trong policy thử nghiệm. A→B→A tạo/reuse ContentVersion theo source signature; native ID giữ Source Item identity khi URL thay đổi. Reprocessing không sửa ContentVersion identity.

## Giới hạn

Chưa đo live source, byte identity của original Mac fixtures với recovery reconstruction, production VPS 4 GB, throughput/p95/p99, durable scheduling, outbox, checkpoint fencing, leases, OCR cho PDF scan, physical blob restore hoặc production parser sandbox. `POSTGRES_HOST_AUTH_METHOD=trust` chỉ dùng cho database loopback của PoC.

Chi tiết root cause, remediation, test results, giới hạn còn lại và file thay đổi ở [`POC_REPORT.md`](POC_REPORT.md); fixture inventory và remediation scenarios ở [`fixtures/manifest.json`](fixtures/manifest.json).
