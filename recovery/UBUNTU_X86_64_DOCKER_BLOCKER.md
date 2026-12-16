# Ubuntu x86-64 Docker build blocker

Ngày kiểm tra: 2026-12-16. Không commit/push. Không có POC container hoặc volume được tạo trong lần kiểm tra này.

## Kết quả đã xác nhận

- Host: Ubuntu 22.04.5, `x86_64`, 8 CPU, Docker Engine 29.1.3, Compose 2.40.3.
- Image cache có sẵn: `python:3.12-slim-bookworm` (`sha256:44cf1793…`) và `postgres:19` (`sha256:4ea94de5…`).
- `experiments/poc-01-collection/uv.lock` đã tạo thành công bằng `uv 0.9.17`; không thay đổi sau đó. SHA-256: `b10ea29685c347c563db2e3ffd81236ac1737ef0d6d3b9a5d4a2650d1cdc1fe8`.

## Điểm bị block

1. `docker compose build` dùng build network mặc định và dừng ở Dockerfile:

   ```text
   RUN python -m pip install --no-cache-dir "uv==0.9.17"
   Temporary failure in name resolution: /simple/uv/
   ```

   Đây là lỗi DNS của build network, không phải package không tồn tại và không phải lỗi TLS.

2. Một build trực tiếp đã dùng network host được phép, qua bước cài `uv`, rồi dừng ở:

   ```text
   RUN uv sync --locked --group dev
   Downloading pygments (1.2MiB)
   Downloading pydantic-core (2.2MiB)
   Downloading psycopg-binary (3.7MiB)
   Downloading sqlalchemy (3.3MiB)
   ```

   Lệnh bị dừng chủ động trước khi hoàn tất; vì vậy không có package-level download error để quy cho các artifact này. Image test cuối chưa được tạo. Dangling layer chỉ có `pyproject.toml`, `uv.lock` và `uv` (`/workspace/.venv` vắng mặt).

## Artifact cần tải thủ công nếu không cấp được network build

Lưu vào `/home/vht/WP/noxh-intelligence/recovery/docker-artifacts/linux-x86_64/`, giữ nguyên filename và kiểm tra SHA-256 trước khi nạp cache.

### Dockerfile toolchain

| Package | Version / target | URL | SHA-256 |
|---|---|---|---|
| uv | 0.9.17, Python 3.12, Linux x86-64 glibc (`manylinux_2_17`) | https://files.pythonhosted.org/packages/32/2e/76ba33c7d9efe9f17480db1b94d3393025062005e346bb8b3660554526da/uv-0.9.17-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl | `cd2c3d25fbd8f91b30d0fac69a13b8e2c2cd8e606d7e6e924c1423e4ff84e616` |

### POC-03 artifacts được log ở bước `uv sync`

| Package | Version / target | URL | SHA-256 |
|---|---|---|---|
| Pygments | 2.21.0, `py3-none-any` | https://files.pythonhosted.org/packages/71/46/17f022dd3e953bf20a04a028a21ec746d942f8d2af30fa0f124fa0e6a684/pygments-2.21.0-py3-none-any.whl | `2363c69b61c4a97c838da3b130dcd6468f4848992b21a82f2a63ec34377137d9` |
| pydantic-core | 2.50.5, CPython 3.12 Linux x86-64 | https://files.pythonhosted.org/packages/be/5b/897bf2e3cc5f65dc01507d90323c13cab659c0432cc3c70b353e5be40f2f/pydantic_core-2.50.5-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.whl | `470bbc2495367f60d3ca849a8039e4c164701d10637e7743f4427d92651bdb6d` |
| psycopg-binary | 3.3.10, CPython 3.12 Linux x86-64 | https://files.pythonhosted.org/packages/0b/32/13fb3a75ba824536b6a366ae365d6208980c1c2ad1ca2b143879fb1a4d5d/psycopg_binary-3.3.10-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.whl | `65e34b4ed6435022128c8a070ef8ae3476590ba7be4b6a4c418189791a90a8f8` |
| SQLAlchemy | 2.0.59, CPython 3.12 Linux x86-64 | https://files.pythonhosted.org/packages/26/4c/873305e1b94cf6e7b9a6fe569d4947f01790002e69d11a85f0047a388017/sqlalchemy-2.0.59-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl | `9d1fc8f3293d286b0b37a1f454e4829b7a94df1a6084d959f17d216fbef93258` |
| greenlet | 3.5.6, CPython 3.12 Linux x86-64; dependency của SQLAlchemy | https://files.pythonhosted.org/packages/66/6a/1594f3869c57c149abdb380492529e04d4c0229b5e4d79572c5bd0aaa673/greenlet-3.5.6-cp312-cp312-manylinux_2_24_x86_64.manylinux_2_28_x86_64.whl | `975736b002ed080d124cf81a79cb7e05cb26d6b3f5c7a7b651c0fcce70353aa1` |

Các pure-Python wheel còn lại (Alembic, Pydantic, psycopg, Mako, MarkupSafe, Packaging, Pluggy, Pytest, Typing Extensions/Inspection, tzdata và dependency nhỏ của chúng) đã có URL/hash đầy đủ trong `experiments/poc-03-persistence/uv.lock`; không có log cho thấy một artifact cụ thể trong nhóm này bị lỗi.

POC-01 sẽ cần thêm đúng các wheel theo `experiments/poc-01-collection/uv.lock`: `anyio 4.16.0`, `certifi 2026.11.20`, `h11 0.16.0`, `httpcore 1.0.9`, `httpx 0.28.1`, `idna 3.22`, `lxml 5.4.0` (CPython 3.12 Linux x86-64), và `pypdf 6.21.4`. Không tải hoặc nâng version nào ngoài lockfile.

Chưa chạy test PostgreSQL, chưa tạo fresh volume và chưa live collection vì image test chưa build xong.
