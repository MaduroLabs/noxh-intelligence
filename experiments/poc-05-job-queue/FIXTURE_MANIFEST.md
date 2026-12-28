# Synthetic fixture manifest

- `source_key`: `source:demo`
- `entry_point_key`: `entry:listing`
- `mode`: `incremental`
- `stage_key`: `normalize`
- `stable_item_key`: `native:item-1`, plus 100,000-character bounded-key regression
- `immutable_input`: `immutable text` hoặc tampered/replay variants
- Protected scopes: `scope:concurrent`, `scope:fence`, `scope:retry`, `scope:restart:*`, `scope:watermark-replay*`
- Worker identities: `worker-a`, `worker-b`, `worker-crashed`, `recovery-worker`
- Hard crash exit code: `70` via `os._exit(70)` in subprocess worker

Tất cả fixture synthetic; không gọi official source/API có phí và không live collect.
