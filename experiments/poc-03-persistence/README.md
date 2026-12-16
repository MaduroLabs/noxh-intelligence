# POC-03 — PostgreSQL Persistence & Identity

PoC này kiểm chứng persistence tối thiểu cho `Source`, `SourceEntryPoint`, `RawEvidence`, `SourceItem`, `ContentVersion`, `Observation`, `NormalizedData`, `EvidenceAnchor`, `ProcessingRun` và `AuditLog` bằng PostgreSQL thật.

Phạm vi chỉ là POC-03. Không bao gồm POC-01, POC-04 hoặc POC-05; do đó không tuyên bố đã có đầy đủ outbox, checkpoint, lease/fencing, DLQ hay benchmark production.

## Runtime và dependency

- Python trong image: 3.12.x; `pyproject.toml` giữ `>=3.12,<3.13`.
- Host Python 3.14 không được dùng để chạy PoC và không làm thay đổi runtime.
- `uv` được cài trong image (`0.9.17`), không cần cài uv trên host.
- PostgreSQL Compose candidate: `postgres:19`, chạy ARM64 trên Mac và x86-64 trên Ubuntu recovery checkpoint.
- Dependency được khóa trong `uv.lock`; Dockerfile dùng `uv sync --locked`.

## Chạy trên macOS ARM64

Yêu cầu Docker Desktop đang chạy và Docker Engine có tối thiểu khoảng 2 CPU/2 GB cho PoC này.

```bash
cd experiments/poc-03-persistence
docker compose build test
docker compose up -d postgres
docker compose run --rm test pytest
```

Service `test` chạy code đã được copy vào image, không bind-mount workspace. Cách này vẫn hoạt động khi workspace nằm trên ổ ngoài chưa được Docker Desktop share; sau khi sửa code cần chạy lại `docker compose build test`.

PostgreSQL chỉ bind vào `127.0.0.1:55432`. Volume final remediation hiện tại trên Mac ARM64 là `noxh-poc03-pgdata-v19-arm64-final-r1` và thuộc PoC-03; được giữ lại khi chạy `docker compose down`. Các volume recovery/Ubuntu cũ được giữ nguyên, không migrate âm thầm. Không dùng `docker compose down -v` nếu chưa muốn xóa dữ liệu PoC.

Để xem trạng thái:

```bash
docker compose ps
docker compose logs --no-color postgres
```

## Chạy trên Ubuntu Linux x86-64

Dùng compose để chạy PostgreSQL riêng trong thư mục PoC. Recovery checkpoint Ubuntu x86-64 đã đạt 19/19 tests trên fresh volume. Offline test-image build tái lập từ repository root bằng `./recovery/build-offline-test-images.sh`; script yêu cầu wheelhouse và cached `python:3.12-slim-bookworm`, sau đó build với `--network none`.

Nếu cần xác nhận architecture trước khi chạy:

```bash
uname -m
docker version --format 'server={{.Server.Version}} arch={{.Server.Arch}}'
```

Không cần cài uv hoặc PostgreSQL native trên host.

## Migration và test

Pytest session fixture chạy Alembic `upgrade head`. Scenario `POC03-14` thực hiện `downgrade base → upgrade head` và kiểm tra các bảng lõi. 14 scenario được liệt kê trong [`fixtures/manifest.json`](fixtures/manifest.json), không suy ra coverage chỉ từ tổng số test.

Các thao tác destructive (`upgrade`, `downgrade`, `TRUNCATE CASCADE`) chỉ chạy khi có đủ cấu hình dedicated test database: `POC03_TEST_DATABASE_URL`, database/user cố định `noxh_poc03`/`poc03`, và `POC03_ALLOW_DESTRUCTIVE_TEST_DB=1`. Guard không nhận database khác dù hostname giống nhau.

Bộ test sử dụng dữ liệu synthetic inline, không có PII/credential. Các lớp identity được kiểm chứng gồm:

1. Source Item: `source_id + native_id`, fallback canonical URL.
2. Content Version: `source_item_id + source_content_hash`; A→B→A tái sử dụng A.
3. Observation: `observation_key` ổn định theo lần quan sát; retry không nhân bản.
4. Provenance: content/raw/normalized evidence phải cùng observation chain.

## Giới hạn

- `raw_evidence` trong PoC chỉ lưu metadata/hash/storage key; raw blob adapter thật chưa thuộc POC này.
- `metadata.create_all/drop_all` được dùng bên trong migration draft của PoC; đây chưa phải migration policy production.
- Khi initial migration/schema của PoC chưa phát hành thay đổi, dùng volume/database dedicated mới (đổi suffix volume như `-r2`); không áp dụng schema mới âm thầm lên volume cũ đã có Alembic revision.
- Chưa kiểm chứng multi-arch manifest build, VPS 4 GB, throughput, p95/p99, backup/restore, parser isolation, outbox, checkpoint hoặc lease/fencing.
- `POSTGRES_HOST_AUTH_METHOD=trust` chỉ dành cho database local PoC bind loopback; không dùng cho production.
- `postgres:19` là candidate được đo trong PoC, không phải PostgreSQL major đã được baseline chốt cho production.
