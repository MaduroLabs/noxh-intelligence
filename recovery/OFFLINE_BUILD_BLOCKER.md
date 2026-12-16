# Offline build blocker — resolved

Ngày kiểm tra: 2026-12-16. Không commit/push và không thay đổi `uv.lock`.

## Kết quả

- Wheelhouse: **30 artifacts**; 30/30 filename, version, platform tag Linux x86-64/CPython 3.12, ZIP integrity, metadata identity và SHA-256 **PASS**.
- `setuptools==80.9.0` SHA-256: `062d34222ad13e0cc312a4c02d73f059e86a4acbfbdea8f8f76b28c99f306922`.
- `wheel==0.45.1` SHA-256: `708e7481cc80179af0e556bbf0cc00b8444c7321e2700b8d8580231d13017248`.
- `uv lock --check --offline`: **PASS** cho POC-03 và POC-01.
- Local packages build offline: **PASS** cho cả POC-03 và POC-01.
- Test images build với `docker build --network none`, không truy cập network.
- Installed versions đối chiếu với lockfile: POC-03 **20/20 PASS**, POC-01 **29/29 PASS**.
- PostgreSQL fresh dedicated volumes: migration revision `0001_initial` trên cả hai volume.
- Integration tests: POC-03 **19 passed**, POC-01 **23 passed**.

## Nguyên nhân blocker trước đó

Cả hai `pyproject.toml` đều không có `[build-system]`. Theo fallback legacy backend, local package build yêu cầu:

```text
setuptools>=40.8.0
```

Base image `python:3.12-slim-bookworm` không có `setuptools` hoặc `wheel`. Blocker đã được giải quyết bằng đúng hai artifact cố định do người dùng cung cấp, không nâng runtime dependency và không sửa lockfile.

`uv sync --offline --no-index --find-links=/wheelhouse --locked` không được dùng trực tiếp vì local index làm thay đổi source resolution so với registry URLs trong lockfile. Workflow tương đương đã dùng là cài runtime wheels ở version exact bằng `uv pip --no-index --find-links=/wheelhouse --no-deps`, cài local wheels sau khi `uv build --offline --no-index --find-links=/wheelhouse`, rồi đối chiếu toàn bộ installed metadata với lockfile.

Runbook tái sử dụng: [OFFLINE_BUILD_RUNBOOK.md](OFFLINE_BUILD_RUNBOOK.md).
