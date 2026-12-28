# POC PLAN — NOXH Intelligence

**Phiên bản:** 0.1  
**Ngày:** 2026-12-15  
**Trạng thái:** Kế hoạch và trạng thái cập nhật đến 2026-12-28
**Mục tiêu:** Thu thập bằng chứng để chốt Tech Stack theo từng quyết định và rủi ro  

> Các bảng dưới là kế hoạch/acceptance định hướng; không tự suy diễn production readiness từ test của PoC. Không có live collection, credentials, API có phí hoặc VPS production trong repository.

> **Implementation update:** Gate A đã được reconcile trên nhánh integration riêng. POC-01 chạy 63 tests, POC-03 19 tests, POC-04 28 tests (gồm hai watermark integrity regressions từ remote commit `9de159e`) và canonical Mac POC-05 chạy 26 tests trên PostgreSQL 19 native ARM64. Critical race/crash/bridge subset của POC-05 chạy lặp 3 lần không flaky. Remote POC-05 implementation được supersede; các migration history thử nghiệm không tương thích in-place. Fresh Docker rebuild còn warning do Docker Desktop digest/credential resolution, còn validation dùng cached ARM64 images với integrated source đã chép và kiểm chứng. Bước kế tiếp sau independent review là 8.3 Technology Stack Baseline Finalization, rồi Project Scaffolding; POC-02/POC-08 kích hoạt theo dependency gate của bản thân.

> **Gate A reconciliation decision:** Giữ logical identity ổn định, cross-run reuse, association/provenance validation, canonical lock ordering, PostgreSQL `clock_timestamp()`, lease/fencing/stale protection, retry/DLQ/cancellation/needs_review, protected mutation/consumer receipt, POC-04 bridge/atomic ACK, collection checkpoint độc lập với processing watermark, durable coverage, late association recovery và reconciliation của implementation Mac. Giữ các remediation POC-04 remote đã có trong ancestry; không giữ hai queue implementation.

## 1. Nguyên tắc và gates

1. PoC là fixture nhỏ, versioned, có thể lặp lại; không biến dữ liệu thử nghiệm thành production evidence mặc định.
2. Không dùng credentials, PII thật hoặc secrets trong repository public.
3. Facebook chỉ thử qua capability/quyền/kênh hợp lệ; manual ingestion là fallback hợp lệ, không scraping vượt kiểm soát.
4. Nguồn ngoài là untrusted data; test phải có prompt injection, SSRF, malicious file và redirect case.
5. Không đặt confidence threshold tùy tiện; AI quality dùng gold labels, evidence grounding và risk policy được phê duyệt.
6. Mỗi PoC ghi version, platform, fixture hash, runbook, kết quả đo, failure và decision owner.
7. Không cần hoàn thành toàn bộ target v1.0 trước Project Scaffolding.

| Gate | PoC bắt buộc | Mục đích | Trước phiên bản |
|---|---|---|---|
| A — foundation | POC-01, POC-03, POC-04, POC-05 thin slice | Collect → raw/structured → durable stage | Scaffolding/v0.1 |
| B — data safety | POC-02, POC-08 | Parser boundary, retention, restore | v0.1 dùng dữ liệu thật |
| C — portability/ops | POC-09, POC-10 | Artifact và target resource | v0.1 staging/production |
| D — source priority | POC-06 | Facebook capability và fallback | v0.1 source plan/v0.3 discovery |
| E — intelligence | POC-07 | AI extraction/grounding/cost | v0.2 |

## 2. Fixture và metrics dùng chung

### 2.1. Fixture tối thiểu

- HTML tĩnh tiếng Việt từ nguồn chính thức Hà Nội với listing/detail và liên kết PDF.
- PDF text và scan tiếng Việt có bảng, ngày, số hiệu, dấu và layout nhiều cột.
- HTML/PDF độc hại: redirect loop, private/metadata URL, oversized response, archive bomb, malformed PDF, XSS và prompt injection giả lập.
- Identity case: A → B → A; cùng URL nhiều observation; native ID giữ nguyên khi URL đổi; raw hash khác nhưng normalized content tương đương; fetch fail trước Source Item.
- Facebook chỉ dùng URL/metadata/manual fixture hoặc nội dung test account có quyền hợp lệ.
- AI fixture có tên/alias/địa chỉ/chủ đầu tư/giá/ngày/trạng thái, claim mâu thuẫn, thiếu evidence và instruction nhúng.

Mỗi fixture có `fixture_id`, license/permission note, source reference hoặc synthetic label, hash, expected safe behavior và classification. Không đưa giấy tờ cá nhân thật vào repo.

### 2.2. Metrics

- Correctness: expected state/identity/provenance links và invariant pass rate.
- Durability: lost job/observation/intent, orphan/reconciliation sau crash.
- Idempotency: duplicate mutation sau retry/redelivery.
- Security: blocked SSRF/private IP/redirect/malicious file/prompt instruction; secret exfiltration.
- Resource: wall-clock, CPU, RSS, disk growth, DB size, artifact size.
- Operations: recovery time, manual steps, pause/resume và alert visibility.
- AI: field precision/recall/F1 khi có gold labels, evidence support, contradiction detection, abstention, token/cost. Không dùng confidence làm ground truth.

## 3. Danh sách PoC

### POC-01 — Source collection HTML/PDF tại Hà Nội

| Trường | Kế hoạch |
|---|---|
| Mục tiêu | Chứng minh collection từ seed/listing/detail HTML đến PDF attachment, có backfill và incremental. |
| Giả định | Entry point public/permitted còn truy cập; pagination/link/attachment đủ tạo Source Item/Observation; không cần Facebook để hoàn thành slice. |
| Công nghệ | HTTPX, HTML parser ứng viên, pypdf, Source Adapter, local raw adapter; PostgreSQL hoặc test double nếu POC-03 chưa sẵn sàng. |
| Input/phạm vi | Một source HTML static, một PDF text, một manual ingestion cùng model; backfill giới hạn, incremental bằng last-seen/hash/ETag nếu có. |
| Failure | 403/429/5xx, timeout, redirect, HTML đổi, PDF scan, link mất, item lỗi giữa run, duplicate pagination. |
| Metrics | discovered/accepted/failed, thời gian/bytes, retry, identity stability, raw/metadata reconciliation, checkpoint gaps. |
| Acceptance đề xuất | Raw/metadata/provenance truy được; retry idempotent; item lỗi không bị bỏ qua; checkpoint không phụ thuộc AI; Facebook failure không chặn source này. |
| Artifact/decision | Fixture manifest, adapter contract, run/security report, identity/checkpoint report; quyết định HTTP/parser/PDF/raw/scheduler cho v0.1. |
| Gate/MVP | Gate A; v0.1. |

### POC-03 — PostgreSQL persistence, identity A → B → A và provenance

| Trường | Kế hoạch |
|---|---|
| Mục tiêu | Kiểm chứng Source Item, Content Version, Observation, Raw Evidence, Normalized Data, Evidence Span và constraints. |
| Giả định | PostgreSQL đáp ứng FK/unique/check/index/transaction; Content Version Identity không đổi khi parser/model đổi. |
| Công nghệ | PostgreSQL supported major ứng viên, SQLAlchemy/psycopg, Alembic migration thử nghiệm, local raw adapter. |
| Input/phạm vi | A→B→A; nhiều observation; URL đổi/native ID giữ nguyên; raw hash khác/normalized hash tương đương; fetch fail chưa có Source Item. |
| Failure | Concurrent duplicate insert, missing raw, raw purge, parser version đổi, observation thiếu Source Item/Content Version. |
| Metrics | Invariant/constraint pass, query/resource đo được, orphan count, replay/migration, DB/raw growth. |
| Acceptance đề xuất | Không duplicate Source Item; A→B→A dùng lại version A và giữ Observation mới; EvidenceSpan không cross-chain; fetch fail vẫn truy Source/EntryPoint/run/locator; purge không tạo provenance giả. |
| Artifact/decision | ER/invariant report, query examples, migration draft chỉ trong PoC workspace, resource report; quyết định PostgreSQL/persistence/identity. |
| Gate/MVP | Gate A; v0.1. |

### POC-04 — Transactional Outbox, crash recovery và idempotent consumer

| Trường | Kế hoạch |
|---|---|
| Mục tiêu | Chứng minh crash giữa raw commit, metadata, enqueue, consumer và checkpoint không mất downstream intent. |
| Giả định | PostgreSQL transaction + outbox scanner + receipt đủ cho v0.1 mà chưa cần external broker. |
| Công nghệ | PostgreSQL tables, SQLAlchemy transaction, worker process test, filesystem raw adapter, failure injection. |
| Input/phạm vi | Collection item và parse→normalize stage; stable logical execution/idempotency key; duplicate outbox/redelivery. |
| Failure | Crash trước/giữa/sau raw write, DB commit, outbox scan, consumer mutation, receipt/checkpoint; downstream stage missing. |
| Metrics | Lost intent, duplicate protected mutation, reconciliation completion, recovery latency, outbox lag, unresolved gaps. |
| Acceptance đề xuất | Không mất durable intent; consumer idempotent; retry cùng key không duplicate; item lỗi có disposition; orphan raw/metadata/downstream resumable. |
| Artifact/decision | Failure matrix, replay/reconciliation report, receipt evidence, runbook; quyết định outbox/queue transaction boundary. |
| Gate/MVP | Gate A; trước v0.1 production data. |

### POC-05 — Job queue, concurrent claim, lease/fencing và checkpoint

| Trường | Kế hoạch |
|---|---|
| Mục tiêu | Chứng minh stale worker không commit protected state và checkpoint giữ unresolved gap. |
| Giả định | Row lock/CAS + monotonic fencing token + heartbeat đủ cho one-host workload. |
| Công nghệ | PostgreSQL `FOR UPDATE SKIP LOCKED`/CAS, worker processes, token scope, checkpoint ledger. |
| Input/phạm vi | N jobs cùng checkpoint scope, Worker A/B, artificial pause/clock skew/slow handler; claim/renew/expiry/cancel/stale/retry. |
| Failure | A hết lease nhưng chạy tiếp, B claim lại, A ghi checkpoint/canonical; renewal race; hai job cùng checkpoint; restart. |
| Metrics | Double ownership, stale write accepted, lost/duplicate item, renewal, queue lag, recovery time. |
| Acceptance đề xuất | Tối đa một owner/token hợp lệ; token tăng đơn điệu; stale write bị reject; retry giữ stable key; checkpoint không skip failed/gap; resume được. |
| Artifact/decision | Concurrency report, transition trace, token/receipt decision, runbook; quyết định queue/concurrency/isolation. |
| Gate/MVP | Gate A; v0.1. |

### POC-02 — PDF parsing, OCR tiếng Việt và parser isolation

| Trường | Kế hoạch |
|---|---|
| Mục tiêu | Đo PDF text/OCR tiếng Việt trong security boundary bắt buộc. |
| Giả định | pypdf đủ cho text; Tesseract/Vietnamese data là ứng viên; isolation chạy được trên Linux ARM64/x86-64 và macOS dev. |
| Công nghệ | pypdf, Tesseract candidate, isolated process/container, temp filesystem; Playwright không nằm trong core parser. |
| Input/phạm vi | PDF text/scan/multi-column/table/font lỗi/malformed/oversized; page/offset evidence; MIME/magic/size/page/time/memory/disk limits; egress deny. |
| Failure | Crash/hang, decompression bomb, malicious file, OCR false text, missing trained data, sandbox escape, timeout. |
| Metrics | Accuracy khi có gold, page success, CPU/RSS/time/disk, blocked cases, cleanup reliability. |
| Acceptance đề xuất | Parser crash không hạ worker chính; không đọc secret/canonical DB; limits có hiệu lực; raw/derived text phân biệt; evidence page/offset truy được; failure vào DLQ/reconciliation. |
| Artifact/decision | Sandbox design, fixture/security report, native dependency inventory; quyết định OCR/isolation/scan scope. |
| Gate/MVP | Gate B; trước v0.1 nếu bật PDF scan/OCR. |

### POC-06 — Facebook access feasibility và manual ingestion fallback

| Trường | Kế hoạch |
|---|---|
| Mục tiêu | Kiểm chứng capability thật của Facebook use case mà không vượt quyền; manual/authorized adapter vẫn dùng domain model. |
| Giả định | Graph/Page/Group quyền và use case có thể khác nhau; indexed search chỉ là signal; manual có provenance riêng. |
| Công nghệ | Official Meta docs/app test environment hoặc account có quyền; Source Adapter; manual URL/PDF/image ingestion. |
| Input/phạm vi | Fanpage/channel trong Research Baseline chỉ khi được phép; metadata/content/media nếu granted; edit/delete/access-loss observation; no scraping. |
| Failure | Permission denied, token expiry, rate limit, inaccessible group, deleted/private ambiguity, API unavailable, policy change. |
| Metrics | Granted capability, coverage, rate/error, access states, manual parity, effort/cost estimate. |
| Acceptance đề xuất | Không request vượt quyền; Facebook lane pause/isolate; official lane tiếp tục; manual tạo Source Item/Observation/provenance nhưng không official mặc định; report phân biệt verified/inferred. |
| Artifact/decision | Capability matrix, policy-compliant logs, adapter contract test, manual runbook, cost/terms note; quyết định Facebook scope/manual operations. |
| Gate/MVP | Gate D; source plan v0.1, discovery mở rộng v0.3. |

### POC-07 — OpenAI structured extraction, evidence grounding và cost estimate

| Trường | Kế hoạch |
|---|---|
| Mục tiêu | Đo extraction tiếng Việt có schema, evidence grounding, conflict/abstention và chi phí trước v0.2. |
| Giả định | Structured Outputs giúp format nhưng không bảo đảm business correctness; policy gate vẫn bắt buộc; Batch chỉ dùng nếu quota/policy phù hợp. |
| Công nghệ | Official OpenAI Python SDK qua `AIProvider`, Structured Outputs/Pydantic, synchronous và optional Batch, fake provider. |
| Input/phạm vi | Gold-labeled HTML/PDF/manual với aliases, price units, dates, status, conflicts, missing evidence, prompt injection; token/cost logging. |
| Failure | Malformed/refusal/incomplete output, hallucinated EvidenceSpan, instruction injection, timeout, 429/5xx, duplicate response, model/prompt change. |
| Metrics | Field precision/recall/F1, evidence support, unsupported claim, conflict recall, abstention, latency, tokens/cost. |
| Acceptance đề xuất | EvidenceSpan không hợp lệ thì không claim; AI không đổi official state; provider failure không mất raw/normalized; cost report có assumption; không arbitrary confidence threshold. |
| Artifact/decision | Schema/prompt versions, gold report, cost worksheet, contract tests, gate trace; quyết định model/sync-Batch/token/privacy/scope. |
| Gate/MVP | Gate E; v0.2. |

### POC-08 — Backup/restore

| Trường | Kế hoạch |
|---|---|
| Mục tiêu | Khôi phục structured data, raw metadata/blob, outbox/checkpoint/audit và provenance tối thiểu trên clean environment. |
| Giả định | PostgreSQL logical backup + raw backup + encrypted off-host copy đủ cho target và một developer vận hành được. |
| Công nghệ | PostgreSQL backup, filesystem archive/snapshot, encrypted backup tool candidate, clean Linux ARM64/x86-64 target. |
| Input/phạm vi | Dataset PII-free có raw/version/observation/job/audit, purged raw; scheduled backup, integrity check, restore/replay, retention/access. |
| Failure | Partial/corrupt backup, DB/raw mismatch, wrong key, disk full, restore interrupted. |
| Metrics | Backup size/growth/duration, restore duration, measured RPO/RTO, orphan/missing count, manual steps, disk budget. |
| Acceptance đề xuất | Restore không tạo provenance giả; mismatch phát hiện; backup không chứa secret ngoài policy; off-host copy đọc được sau verify; runbook tái lập. |
| Artifact/decision | Backup sample ngoài repo, restore report, runbook, retention/access decision, measured RPO/RTO; quyết định raw/backup/provider. |
| Gate/MVP | Gate B; trước v0.1 production. |

### POC-09 — Multi-architecture container compatibility

| Trường | Kế hoạch |
|---|---|
| Mục tiêu | Build và smoke run artifact Linux ARM64/x86-64; dev path macOS ARM64/Ubuntu x86-64. |
| Giả định | Python/native OCR/PDF/browser có wheel/binary/build path cho target; CI tạo immutable digest. |
| Công nghệ | Docker/Buildx, GitHub Actions hoặc equivalent, minimal API/worker/DB/raw compose, optional parser image. |
| Input/phạm vi | Same digest, health check, collection/parser fixture, migration dry-run; không production deploy. |
| Failure | Native binary missing, QEMU timeout, wrong arch, browser unavailable, image quá lớn, secret baked in image. |
| Metrics | Build time/size, pull/start, smoke pass, RSS, platform failure, reproducibility. |
| Acceptance đề xuất | Cả hai Linux arch pass; no build-on-host; digest ghi nhận; secrets absent; CI hiển thị failure; local instructions reproducible. |
| Artifact/decision | CI draft, image manifest/digest, SBOM/license report, cross-platform report; quyết định base image/runtime/native packages. |
| Gate/MVP | Gate C; trước v0.1 staging. |

### POC-10 — Resource benchmark trên cấu hình tương đương VPS 2 vCPU/4 GB

| Trường | Kế hoạch |
|---|---|
| Mục tiêu | Đo one-host vertical slice trong resource target, không bịa RAM/throughput/cost. |
| Giả định | API + worker + scheduler + PostgreSQL + raw + parser có thể coexist với limits và workload Hà Nội thử nghiệm. |
| Công nghệ | Artifact POC-09, Linux ARM64/x86-64 nếu có, cgroups/container limits, representative fixtures. |
| Input/phạm vi | Backfill nhỏ, incremental, PDF parse, retry/outbox backlog, concurrent read, backup; không PII thật; không HA/K8s/Redis. |
| Failure | OOM, disk full, DB connection exhaustion, worker starvation, parser runaway, backup contention, AI unavailable. |
| Metrics | CPU/RSS, DB/raw/log growth, measured p95/p99 selected flows, queue lag, recovery, backup impact, cost inputs. |
| Acceptance đề xuất | Không data loss/invariant violation; parser/worker isolation; health reveals degradation; storage/rotation explicit; blocker ghi rõ, không che bằng threshold tùy tiện. |
| Artifact/decision | Benchmark harness/report, resource budget, sizing recommendation, blocker list; quyết định one-host/process/concurrency/VPS. |
| Gate/MVP | Gate C; trước v0.1 production và lặp lại trước v1.0. |

## 4. Mapping PoC với MVP

| MVP | Cần trước khi đưa dữ liệu thật | Có thể trì hoãn |
|---|---|---|
| v0.1 | POC-01/03/04/05 thin slice; POC-02 nếu bật scan/OCR; POC-08 trước production; POC-09 trước staging; POC-10 trước production; POC-06 capability check cho Facebook | POC-07 đầy đủ AI; entity/event nâng cao |
| v0.2 | POC-07; mở rộng provenance/entity/event/merge fixtures | vector/embedding nếu benchmark cần |
| v0.3 | Incremental/source health từ POC-01 và capability POC-06; alert idempotency/retry | external notification/scale |
| v0.4 | Legal version/clause/impact fixtures bổ sung vào POC-03/07; Requirement Reference contract | full legal corpus/advanced diff |
| v0.5 | Privacy/checklist/form fixture; access/retention kế thừa POC-08 | scan upload nếu được phê duyệt |
| v1.0 | Rerun security/restore/multiarch/resource/regression; measured RTO/RPO/SLO | HA/distributed scale nếu cần |

## 5. Definition of Done cho mỗi PoC

- Có hypothesis, scope, version/platform và decision owner.
- Có fixture manifest, permission/license note và hash.
- Có runbook tái lập không phụ thuộc một máy cá nhân.
- Có metrics raw, cách đo và giới hạn; không dùng số liệu suy diễn.
- Có failure/security result hoặc ghi rõ chưa chạy.
- Artifact không chứa secret/PII thật và có retention/deletion plan.
- Kết luận là `pass`, `pass có điều kiện`, `fail` hoặc `chưa đủ bằng chứng`.
- Ghi công nghệ được chọn/thay thế/deferred, migration/rollback và PoC tiếp theo.
- Owner phê duyệt trước khi biến kết luận thành acceptance criterion của MVP.

## 6. Blocker và quyết định cần phê duyệt

1. URL/fixture nào được dùng từ Research Baseline, phạm vi backfill và điều khoản lưu raw.
2. Facebook capability hoặc chỉ manual/authorized adapter trong POC-06.
3. Ngân sách OpenAI API và data policy; nếu chưa duyệt, POC-07 dùng fake provider/synthetic fixture trước.
4. Môi trường benchmark tương đương VPS 2 vCPU/4 GB, ARM64/x86-64 và nơi lưu backup ngoài host.
5. Mức isolation bắt buộc trước khi chốt implementation.
6. License/notice policy cho native OCR/browser/trained data trong MIT repository.
7. Có đưa UI public vào v0.1 hay chỉ API/operator vertical slice trước.

## 7. Chưa cần hoàn thành trước Project Scaffolding

Không cần hoàn thành POC-07 đầy đủ, vector search, full Facebook coverage, Legal Intelligence, Document Center, notification provider, HA, Kubernetes, external broker hay production-scale performance trước khi scaffold. Gate A và security/provenance tối thiểu là đủ để tránh xây trên giả định sai; các PoC còn lại kích hoạt theo phiên bản sắp triển khai.

## 8. Nguồn tham chiếu

Các URL dưới đây được kiểm tra ngày 2026-12-15:

- [OpenAI Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs), [Batch API](https://developers.openai.com/api/docs/guides/batch) và [Python SDK](https://github.com/openai/openai-python).
- [PostgreSQL transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html), [locking](https://www.postgresql.org/docs/current/sql-select.html), [Full-Text Search](https://www.postgresql.org/docs/current/textsearch.html) và [pg_trgm](https://www.postgresql.org/docs/current/pgtrgm.html).
- [Playwright Python](https://playwright.dev/python/docs/intro), [Docker multi-platform builds](https://docs.docker.com/build/building/multi-platform/) và [Docker Compose](https://docs.docker.com/compose/).
- [FastAPI](https://fastapi.tiangolo.com/), [SQLAlchemy](https://docs.sqlalchemy.org/en/20/), [Psycopg 3](https://www.psycopg.org/psycopg3/docs/) và [uv](https://docs.astral.sh/uv/concepts/projects/sync/).

