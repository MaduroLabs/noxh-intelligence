# Offline Docker build runbook cho các PoC

Runbook này dùng cho Ubuntu Linux x86-64 khi registry/proxy không được sử dụng. Nó giữ nguyên lockfile, không vô hiệu hóa TLS và không thay đổi proxy hệ thống.

## Chuẩn bị

1. Đặt wheel vào `recovery/docker-artifacts/linux-x86_64/`.
2. Xác minh filename, version, tag, ZIP CRC/metadata và SHA-256 theo cả hai `uv.lock` trước khi build.
3. Dùng image base đã có trong cache (`python:3.12-slim-bookworm`) và build với:

```text
docker build --network none --platform linux/amd64 ...
```

Không dùng `--no-cache` nếu mục tiêu là tận dụng cache hiện có.

Workflow đã được lưu thành cấu hình có thể chạy lại:

```text
./recovery/build-offline-test-images.sh
```

Script kiểm tra wheelhouse có đúng 30 wheel, yêu cầu base image đã có trong cache, rồi dùng `recovery/offline-docker/poc03-test.Dockerfile` và `poc01-test.Dockerfile` để build hai image với `--network none --pull=false`. Script chỉ build image; test database được khởi chạy riêng theo compose files của từng PoC.

## Build-system và local packages

Vì hai package hiện không khai báo `[build-system]`, cài build toolchain cố định từ wheelhouse trong builder stage:

```text
python -m pip install --no-index --no-cache-dir --find-links=/wheelhouse \
  uv==0.9.17 setuptools==80.9.0 wheel==0.45.1
uv build --offline --no-index --find-links=/wheelhouse --out-dir=/dist
```

Build cả package dependency local trước, sau đó copy wheel đã build sang runtime stage. Không cài package local bằng source/editable mode trong test image.

## Runtime dependency

Khi `uv sync --locked` từ local `--find-links` báo lock cần update vì source registry bị thay đổi, không sửa lockfile. Cài union runtime set ở version exact bằng workflow offline:

```text
uv venv /opt/venv
uv pip install --python /opt/venv/bin/python \
  --no-index --find-links=/wheelhouse --no-deps \
  <mọi package==version theo uv.lock>
uv pip install --python /opt/venv/bin/python \
  --no-index --find-links=/wheelhouse --no-deps \
  /local/<local-package-wheel>
```

Sau đó dùng `importlib.metadata` để assert toàn bộ distribution/version trong image đúng với lockfile. Build phải fail nếu thiếu wheel hoặc version lệch.

## PostgreSQL validation

Mỗi PoC dùng volume và network riêng, tên có hậu tố platform/round; chỉ tạo volume mới, không migrate âm thầm volume cũ. Khởi chạy PostgreSQL bằng image đã cache với `docker compose ... up --pull never -d postgres`, chờ healthcheck, rồi chạy test image đã build trên đúng compose network.

Các biến destructive-test phải được truyền tường minh (`POC03_ALLOW_DESTRUCTIVE_TEST_DB=1`) và database URL phải trỏ tới service `postgres` trong network dedicated. Không chạy live collection; POC-01 dùng `POC01_ALLOW_LIVE_SMOKE=0`.

## Recovery checkpoint đã xác minh

- Image: `noxh-poc03-test-offline:latest`, `noxh-poc01-test-offline:latest`.
- Recovery checkpoint volumes: `noxh-poc03-pgdata-v19-ubuntu-x86-r1`, `noxh-poc01-pgdata-v19-ubuntu-x86-r1`.
- Remediation validation volumes: `noxh-poc03-pgdata-v19-ubuntu-x86-r2`, `noxh-poc01-pgdata-v19-ubuntu-x86-r2`; both are dedicated fresh volumes and are not migrations of the old volumes.
- POC-03 remediation validation: **19 passed in 0.70s**; POC-01 remediation validation: **45 passed in 55.02s**.
- Lockfile validation và migration validation: **PASS**.
- Runtime dependency versions và hai `uv.lock` không bị thay đổi.
