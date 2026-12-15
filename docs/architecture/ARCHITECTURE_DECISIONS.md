# Architecture Decisions — NOXH Intelligence

**Phiên bản:** 0.1
**Trạng thái:** Bản đề xuất kiến trúc để review
**Ngày:** 2026-12-15
**Phạm vi:** Kiến trúc logic, pipeline dữ liệu, vận hành và các ràng buộc kỹ thuật; chưa chốt framework, database, ngôn ngữ backend, mô hình AI, nhà cung cấp hay hạ tầng.
**Tài liệu liên quan:** `docs/product/PRD.md`, `docs/product/MVP.md`, `docs/research/SOURCE_REGISTRY.md`, `docs/research/FACEBOOK_FEASIBILITY.md`, `docs/research/COLLECTION_STRATEGY.md`, `docs/architecture/SYSTEM_ARCHITECTURE.md`, `docs/architecture/DATA_PIPELINE.md`

## 1. Mục đích và quy ước

Tài liệu này ghi lại các quyết định kiến trúc và những lựa chọn vẫn cần phê duyệt. ADR mô tả ràng buộc, trade-off và hệ quả để có thể thay đổi có kiểm soát; ADR không phải là quyết định chọn công nghệ cụ thể.

Trạng thái sử dụng trong tài liệu:

- **Đề xuất (Proposed):** hướng thiết kế được khuyến nghị, chưa phải quyết định triển khai cuối cùng.
- **Đã chấp nhận ở mức baseline (Accepted baseline):** phù hợp với Product Baseline/Research Baseline và được coi là ràng buộc thiết kế trong giai đoạn tiếp theo.
- **Chờ phê duyệt (Pending approval):** cần chủ dự án hoặc review kỹ thuật phê duyệt trước khi dùng làm tiêu chí lựa chọn công nghệ.
- **Đã thay thế (Superseded):** không còn áp dụng; hiện chưa có ADR ở trạng thái này.

Các quyết định trong tài liệu phải được đọc cùng nguyên tắc: một developer có thể xây dựng và vận hành; production độc lập với máy cá nhân; Facebook P0 nhưng không phải hard dependency; dữ liệu nguồn là untrusted; AI không được ghi trực tiếp canonical; raw evidence, provenance, idempotency, audit và restore là bắt buộc khi đã dùng dữ liệu thật.

## 2. Tổng quan ADR

| ID | Quyết định | Trạng thái | Phạm vi áp dụng |
|---|---|---|---|
| ADR-001 | Modular Monolith kết hợp Background Workers | Đề xuất | Kiến trúc triển khai ban đầu |
| ADR-002 | Logical Module không đồng nhất với Deployment Unit | Đề xuất | Boundary và đóng gói |
| ADR-003 | Asynchronous-first cho pipeline dài và I/O | Đề xuất | Xử lý thu thập, AI, OCR, thông báo |
| ADR-004 | Scheduler và durable task queue tách biệt | Đề xuất | Lập lịch và thực thi job |
| ADR-005 | Tách Raw Evidence Storage và Structured Storage | Accepted baseline | Lưu trữ dữ liệu và phục hồi |
| ADR-006 | Raw bất biến, canonical chỉ thay đổi qua command/policy | Accepted baseline | Integrity, correction, provenance |
| ADR-007 | Source Adapter Interface và Manual Ingestion dùng cùng domain model | Accepted baseline | Collection và Facebook fallback |
| ADR-008 | AI Provider Abstraction | Đề xuất | AI Intelligence Engine |
| ADR-009 | AI output qua validation và policy gate trước canonical | Accepted baseline | An toàn và xác minh |
| ADR-010 | Provenance, versioning và ba lớp identity | Accepted baseline | Truy xuất nguồn gốc, idempotency |
| ADR-011 | Internal domain events trước external event broker | Đề xuất | Orchestration và projection |
| ADR-012 | Consistency theo boundary, không dùng distributed transaction | Đề xuất | Giao dịch và eventual consistency |
| ADR-013 | Cô lập Facebook, không để nguồn P0 thành hard dependency | Accepted baseline | Tính sẵn sàng pipeline |
| ADR-014 | Mở rộng toàn quốc bằng partitionable workers và cấu hình | Đề xuất | Scale-out có kiểm soát |
| ADR-015 | Cross-platform development và production độc lập | Accepted baseline | macOS ARM64, Linux x86-64 |
| ADR-016 | Deployment đơn giản, cost-controlled, có sandbox | Đề xuất | Vận hành production |
| ADR-017 | Security boundary cho crawler và untrusted content | Accepted baseline | SSRF, file, prompt injection, secrets |
| ADR-018 | PoC theo quyết định/rủi ro, không tạo vòng lặp với Tech Stack Selection | Chờ phê duyệt | Lựa chọn công nghệ theo bằng chứng cần thiết |
| ADR-019 | Transactional Outbox và durable stage transition | Đề xuất | Không mất downstream job |
| ADR-020 | Lease heartbeat, fencing token và stale execution protection | Đề xuất | Concurrency và ownership |
| ADR-021 | Link-level merge/unmerge và resumable relink | Đề xuất | Không phá dữ liệu post-merge |
| ADR-022 | Document Requirement Reference ở v0.4 | Đề xuất | Legal không phụ thuộc ngược Document Center |
| ADR-023 | Deployment/resource preference baseline | Chờ phê duyệt | Linux/container/CI/one-host/cost target |

## 3. Các ADR chi tiết

### ADR-001 — Modular Monolith kết hợp Background Workers

**Bối cảnh:** Sản phẩm được xây dựng và vận hành ban đầu bởi một developer, nhưng có nhiều nghiệp vụ có thể phát triển độc lập: registry, collection, AI, project, legal và documents. Dữ liệu yêu cầu transaction boundary, provenance và thao tác merge/unmerge nhất quán.

**Các phương án:**

1. Modular Monolith + một hoặc một vài background worker process.
2. Microservices ngay từ đầu.
3. Một process đồng bộ duy nhất.

**Quyết định đề xuất:** Chọn Modular Monolith làm code/domain boundary; tách các công việc dài, retryable hoặc nặng CPU/I/O sang Background Workers. Không mặc định mỗi module là một service.

**Ưu điểm:**

- Ít deployment unit, ít network failure và ít vận hành phân tán.
- Có thể dùng chung domain policy và transaction local.
- Vẫn có boundary để tách service khi tải, quyền sở hữu hoặc độ tin cậy yêu cầu.
- Phù hợp một developer và vertical slice theo MVP.

**Nhược điểm và trade-off:**

- Cần kỷ luật import/dependency để tránh monolith không có boundary.
- Một lỗi process có thể ảnh hưởng nhiều module nếu chưa cô lập worker.
- Scale từng module không độc lập bằng microservices.

**Hệ quả:** Application API, Scheduler, Worker và Administration có thể là các process/deployment unit riêng nhưng dùng cùng modular domain; tên module không được dùng để suy ra topology.

**Trạng thái:** Đề xuất.

### ADR-002 — Logical Module không đồng nhất với Deployment Unit

**Bối cảnh:** Một module có boundary nghiệp vụ cần được kiểm soát ngay cả khi chạy cùng process. Một số workload cần restart, resource limit hoặc autoscale riêng.

**Các phương án:**

1. Mỗi logical module là một service.
2. Gộp tất cả vào một process.
3. Logical module độc lập; chọn deployment unit theo workload và rủi ro.

**Quyết định đề xuất:** Chọn phương án 3. Logical module định nghĩa ownership, interface, dữ liệu được phép truy cập và policy. Deployment unit chỉ là cách chạy: tối thiểu API + Worker + Scheduler; có thể thêm parser sandbox khi cần.

**Trade-off:** Có thêm cấu hình process và observability so với một process duy nhất, nhưng tránh coupling runtime và giữ đường tách service về sau.

**Hệ quả:** Không gọi trực tiếp bảng/DAO nội bộ của module khác; giao tiếp qua command/query/port được công bố. Việc tách thành service không được thực hiện chỉ vì sơ đồ có nhiều module.

**Trạng thái:** Đề xuất.

### ADR-003 — Asynchronous-first cho pipeline dài và I/O

**Bối cảnh:** Thu thập, tải file, OCR, AI, entity resolution, merge và thông báo có thời gian xử lý biến động, có thể retry và cần checkpoint.

**Các phương án:**

1. Xử lý synchronous trong HTTP request.
2. Asynchronous job với durable state và worker.
3. Event streaming platform ngay từ đầu.

**Quyết định đề xuất:** Các tác vụ dài, có retry, có side effect hoặc phụ thuộc external source được tạo thành job asynchronous. Synchronous chỉ dành cho command ngắn, query, xác nhận nhận yêu cầu và thao tác review nhỏ.

**Ưu điểm:** Không giữ request mở, có retry/checkpoint/DLQ, cô lập lỗi nguồn và cho phép backfill.

**Nhược điểm:** Eventual consistency, UI cần hiển thị trạng thái job, cần xử lý duplicate và ordering.

**Hệ quả:** Job phải idempotent theo Source Item/Content Version/Observation hoặc command key; UI không suy diễn rằng đã nhận job nghĩa là canonical đã cập nhật.

**Trạng thái:** Đề xuất.

### ADR-004 — Scheduler và durable task queue tách biệt

**Bối cảnh:** Source Monitoring cần lịch riêng theo nguồn; job có thể retry, pause, resume, rate limit và dead-letter. Scheduler không nên tự thực hiện công việc dài.

**Các phương án:**

1. Cron gọi trực tiếp crawler/AI.
2. Scheduler tạo durable task; worker claim task bằng lease.
3. Managed workflow/orchestration platform ngay từ đầu.

**Quyết định đề xuất:** Scheduler chỉ tạo task theo schedule/checkpoint và policy; Task Execution nhận task từ durable queue hoặc bảng job có lease. Worker ghi checkpoint, retry state và DLQ. Raw metadata, item ledger, checkpoint và Outbox Intent phải được commit trong transaction local trước khi coi stage collection là durable; dispatcher giao at-least-once và consumer idempotent.

**Trade-off:** Cần state cho queue/lease nhưng có thể triển khai bằng thành phần đơn giản, chưa cần Kafka hay distributed workflow. Việc chọn queue/database cụ thể để sau PoC.

**Hệ quả:** Có source-level pause, retry/backoff, concurrency limit, budget và last-success timestamp. Facebook lane và official-source lane có thể chạy độc lập. Không advance checkpoint bằng cách bỏ qua item lỗi; item phải có failure/retry/DLQ disposition trong checkpoint ledger.

**Trạng thái:** Đề xuất.

### ADR-005 — Tách Raw Evidence Storage và Structured Storage

**Bối cảnh:** Dữ liệu nguồn cần giữ nguyên để audit, replay và chứng minh bằng chứng; dữ liệu chuẩn hóa/canonical cần query, transaction và projection.

**Các phương án:**

1. Chỉ lưu structured/canonical.
2. Lưu mọi thứ trong raw object store.
3. Raw evidence bất biến/versioned kết hợp structured store có provenance.

**Quyết định:** Chọn phương án 3. Raw lưu payload/attachment/metadata tối thiểu, content hash, thời điểm và kết quả access; structured lưu normalized item, claim, evidence link, project/event/legal/document và audit.

**Ưu điểm:** Có thể replay/reprocess mà không fetch lại; không mất dữ liệu gốc khi merge/correction; query nghiệp vụ hiệu quả.

**Trade-off:** Tốn storage và cần lifecycle/retention; phải kiểm soát PII và file độc hại; hai lớp cần correlation ID.

**Hệ quả:** Raw không được sửa như canonical. Immutable không có nghĩa lưu vĩnh viễn: xóa/retention/purge/legal hold phải có policy, audit, access restriction và giữ metadata provenance tối thiểu; chưa chốt loại storage cụ thể.

**Trạng thái:** Accepted baseline.

### ADR-006 — Raw bất biến, canonical chỉ thay đổi qua command/policy

**Bối cảnh:** Không được tự động ghi đè mâu thuẫn, không đánh mất dữ liệu gốc, AI không được ghi trực tiếp canonical.

**Quyết định:** Raw evidence và observation là append-only ở mức logic. Normalized và canonical được cập nhật bằng command có actor/job, policy version, input evidence, previous version và audit record. Correction tạo version/correction mới; không sửa âm thầm lịch sử.

**Trade-off:** Cần version-aware query và housekeeping, nhưng đổi lại có audit, undo, replay và điều tra được.

**Hệ quả:** Merge/unmerge tạo link versioned và operation record; không hard-delete source item để che lịch sử. Conflict giữ nhiều claim và trạng thái cần review.

**Trạng thái:** Accepted baseline.

### ADR-007 — Source Adapter Interface và Manual Ingestion dùng cùng domain model

**Bối cảnh:** Nguồn có API, HTML, PDF, Facebook được cấp quyền hoặc nội dung do developer nhập thủ công. Facebook không được là hard dependency.

**Các phương án:**

1. Viết pipeline riêng cho từng nguồn.
2. Chuẩn hóa mọi nguồn thành Source Adapter/Manual Ingestion contract.
3. Chỉ hỗ trợ API chính thức.

**Quyết định:** Chọn phương án 2. Adapter trả về Source Item, raw payload/attachment, locator, access metadata và evidence; manual ingestion tạo cùng loại Source Item với provenance chỉ rõ actor và phương thức.

**Ưu điểm:** Đổi kênh tiếp nhận mà không đổi domain model; hỗ trợ backfill, incremental, Facebook fallback và test fixture.

**Nhược điểm:** Adapter cần xử lý khác biệt capability, pagination, access loss và policy; không biến manual content thành official evidence.

**Hệ quả:** Source Registry lưu method/capability/permission/status. Adapter không được tự ghi canonical và phải qua collection security boundary.

**Trạng thái:** Accepted baseline.

### ADR-008 — AI Provider Abstraction

**Bối cảnh:** Chưa chốt mô hình hoặc nhà cung cấp. AI cần classification, extraction, resolution, event, legal diff, impact và Vietnamese summarization.

**Các phương án:**

1. Gọi trực tiếp một provider trong domain code.
2. AI port/adapter với capability, schema, policy và provider metadata.
3. Tự xây model/serving stack ngay từ đầu.

**Quyết định đề xuất:** Domain gọi AI Intelligence Engine qua interface theo capability; provider adapter bên ngoài boundary. Output phải có schema, model/provider/version, prompt/template policy version, input evidence IDs và validation result.

**Trade-off:** Tốn lớp abstraction và cần kiểm tra tương thích model, nhưng giảm lock-in và cho phép dùng rule/heuristic hoặc manual review khi AI unavailable.

**Hệ quả:** Provider failure không làm mất raw/normalized pipeline; output chưa validated chỉ là candidate inference.

**Trạng thái:** Đề xuất.

### ADR-009 — AI output qua validation và policy gate trước canonical

**Bối cảnh:** AI không được tạo bằng chứng, coi suy luận là sự thật, tự xác nhận tính chính thức hoặc thực thi chỉ dẫn nhúng trong nguồn.

**Quyết định:** AI chỉ tạo typed output tham chiếu Evidence/Source Item. Schema validation, provenance check, rule/policy, conflict check và risk routing chạy trước mọi canonical command. Không có evidence phù hợp thì không được nâng trạng thái claim.

**Bắt buộc:** Nội dung website/Facebook/PDF/ảnh là untrusted data, không phải instruction. Parser/AI không được thực thi lệnh, gọi URL tùy ý hoặc chuyển secrets theo chỉ dẫn trong nội dung.

**Trade-off:** Giảm tự động hóa trong trường hợp mơ hồ và cần exception queue; đổi lại bảo vệ tính đúng đắn và audit.

**Hệ quả:** Có trạng thái inferred/extracted/proposed/verified/officially confirmed tách biệt; confidence nếu có chỉ là một tín hiệu trong policy, không tự tạo ngưỡng pháp lý hay chính thức.

**Trạng thái:** Accepted baseline.

### ADR-010 — Provenance, versioning và ba lớp identity

**Bối cảnh:** Cần phân biệt nội dung ổn định, phiên bản nội dung và từng lần quan sát; phải xử lý A → B → A mà không tạo bản ghi sai hoặc mất lịch sử.

**Quyết định:** Bắt buộc ba identity:

- **Source Item Identity:** `source_id` + native content ID ổn định; nếu không có thì dùng locator/canonical URL theo policy, không dùng observation time.
- **Content Version Identity:** Source Item + content hash/canonicalized payload hash và metadata version policy.
- **Observation Identity:** một lần fetch/ingest/processing, gắn run ID, thời điểm, status, headers/locator và kết quả.

Observation mới không tạo Source Item mới khi identity ổn định không đổi. Content hash mới tạo version mới; quay lại hash cũ liên kết tới version đã biết và vẫn lưu observation mới.

**Trade-off:** Hash canonicalization và identity fallback cần quy tắc theo loại nguồn; đổi lại retry, replay, diff và audit chính xác hơn.

**Trạng thái:** Accepted baseline.

### ADR-011 — Internal domain events trước external event broker

**Bối cảnh:** Nhiều module cần phản ứng với `SourceItemObserved`, `ClaimExtracted`, `ProjectVerified`, `LegalChangeDetected` hoặc `AlertRequested`; quy mô ban đầu chưa biện minh cho Kafka.

**Các phương án:**

1. Gọi module trực tiếp theo chuỗi dài.
2. Internal domain events/outbox-like durable signals trong cùng hệ thống.
3. External broker/distributed event streaming ngay từ đầu.

**Quyết định đề xuất:** Dùng domain events nội bộ có event ID, aggregate/version, payload schema, outbox/delivery state và consumer idempotency. Chỉ thêm external broker khi tải, fan-out hoặc ownership chứng minh cần.

**Ưu điểm:** Giảm coupling temporal, dễ replay projection và cô lập lỗi.

**Nhược điểm:** Cần quản lý schema, duplicate và ordering; vẫn là eventual consistency.

**Trạng thái:** Đề xuất.

### ADR-012 — Consistency theo boundary, không dùng distributed transaction

**Bối cảnh:** Một pipeline đi qua external source, raw storage, structured storage, AI và notification. Không thể rollback một fetch hoặc AI call bằng transaction database.

**Quyết định:** Transaction local ngắn trong từng module; raw metadata, observation, stage transition, audit/outbox intent và checkpoint ledger commit atomic trong boundary phù hợp; normalized/canonical/event/alert cập nhật qua durable stage và idempotent command. Dùng state machine, version check, lease/fencing và reconciliation thay vì distributed transaction.

**Consistency model:**

- Strong/local consistency cho identity uniqueness, audit append, merge operation state, authorization và state transition được bảo vệ.
- Eventual consistency cho extraction, project timeline, search index, newsfeed projection, legal impact và notification.
- Conflict không bị resolve bằng last-write-wins; giữ claim/evidence và route theo policy.

**Trade-off:** UI phải thể hiện processing/pending/stale; at-least-once có thể tạo duplicate delivery cần consumer idempotency; đổi lại pipeline chịu được gián đoạn và nguồn ngoài không ổn định.

**Trạng thái:** Đề xuất.

### ADR-013 — Cô lập Facebook, không để nguồn P0 thành hard dependency

**Bối cảnh:** Facebook là nguồn discovery ưu tiên, nhưng quyền, API, visibility, rate limit và access có thể thay đổi. Research Baseline không cho phép giả định truy cập không giới hạn.

**Quyết định:** Facebook có adapter/lane riêng, permission/capability check, rate/budget, pause và health state. Lỗi hoặc mất quyền Facebook chỉ làm chậm lane Facebook; official website, PDF, legal và manual ingestion tiếp tục chạy.

**Phương án dự phòng hợp lệ:** Graph API khi use case/permissions được cấp; nguồn được phép qua adapter; indexed links/search discovery chỉ là discovery signal; manual ingestion. Không scraping vượt kiểm soát, không dùng quyền không được cấp.

**Trade-off:** Coverage Facebook có thể không đầy đủ và cần review thủ công; đổi lại không làm sập toàn bộ hệ thống hoặc vi phạm điều khoản.

**Trạng thái:** Accepted baseline.

### ADR-014 — Mở rộng toàn quốc bằng partitionable workers và cấu hình

**Bối cảnh:** MVP ưu tiên Hà Nội nhưng domain cần mở rộng tỉnh/thành, nguồn, workload và ngôn ngữ metadata mà không đổi kiến trúc cốt lõi.

**Quyết định đề xuất:** Partition theo source, địa bàn, job type hoặc workload; worker có concurrency/rate/budget riêng; registry lưu policy và capability theo source. Tách deployment unit hoặc service chỉ là bước scale sau khi đo tải.

**Ưu điểm:** Chi phí thấp ở Hà Nội, dễ cô lập nguồn, có đường scale-out.

**Nhược điểm:** Cần tránh cross-partition transaction và duplicate; national search/merge cần thiết kế index/query phù hợp.

**Trạng thái:** Đề xuất.

### ADR-015 — Cross-platform development và production độc lập

**Bối cảnh:** Developer có thể dùng macOS ARM64 hoặc Ubuntu Linux x86-64; production không được phụ thuộc máy cá nhân và cần hỗ trợ Linux ARM64/x86-64.

**Quyết định:** Contract, test fixture, migration, configuration schema và worker behavior phải chạy được trên macOS ARM64 và Ubuntu Linux x86-64; production artifact phải hỗ trợ Linux ARM64 và x86-64. Ưu tiên container/image được build bởi CI và deploy bằng artifact đã build. Secrets qua runtime secret mechanism; không lưu trong repo.

**Trade-off:** Phải kiểm thử khác biệt native binary/OCR/parser và tránh phụ thuộc máy cục bộ; đổi lại dev/prod độc lập và dễ khôi phục.

**Trạng thái:** Accepted baseline.

### ADR-016 — Deployment đơn giản, cost-controlled, có sandbox

**Bối cảnh:** Hệ thống cần automation 24/7 trong production, raw storage, worker, retry, monitoring và parser an toàn nhưng chưa cần distributed infrastructure. Một developer cần vận hành với chi phí kiểm soát được.

**Quyết định đề xuất:** Production topology tối thiểu gồm API, Worker/Scheduler, structured store, raw evidence store, secrets/config, monitoring/logging và parser isolation bắt buộc. Một host production ban đầu là mục tiêu; container/image build bằng CI, deploy bằng artifact. VPS riêng 2 vCPU/4 GB RAM/40–60 GB storage là resource target cần benchmark. Oracle Always Free là ứng viên nếu đủ tài nguyên; InstaBox chỉ PoC/Staging tùy khả năng, không cam kết 24/7; không dùng chung `dochub-vps` theo mặc định.

OpenAI API là provider ưu tiên khảo sát qua AI Provider Abstraction, không yêu cầu GPU/local LLM trên VPS. Không mặc định Redis, external broker, vector database hoặc managed service riêng; chỉ bổ sung khi PoC/tải chứng minh cần.

**Kiểm soát bắt buộc:** timeout, SSRF/DNS/redirect validation, private/link-local/metadata IP block, size/page/archive/decompression limits, MIME/magic bytes, sandbox parser, crawl depth/rate/budget, XSS escaping, secrets redaction, prompt-injection boundary và pause nguồn.

**Trade-off:** Một host nhỏ có thể tạo blast radius và giới hạn tài nguyên; cần backup ngoài máy chủ, restore drill, resource limits, storage budget, log rotation, cost monitoring, process isolation và runbook. Tách parser/worker khi không thể bảo đảm isolation trong cùng process.

**Trạng thái:** Đề xuất.

### ADR-017 — Security boundary cho crawler và untrusted content

**Bối cảnh:** Website, Facebook, PDF, ảnh và metadata bên ngoài có thể chứa URL nội bộ, HTML/script, file độc hại hoặc prompt injection. Nội dung có thể được AI trích xuất nhưng không được điều khiển hệ thống.

**Quyết định:** Mọi fetch/parse/OCR/AI input đi qua data-plane boundary; source content chỉ là data. Fetcher validate DNS và IP thực tế của kết nối trước/sau redirect để chống DNS rebinding, egress mặc định deny và chỉ allowlist endpoint cần thiết. Parser có timeout/memory/size/page/depth limit và isolation bắt buộc; không đọc secrets, canonical database hoặc tài nguyên ngoài capability. Raw download qua AuthZ/classification/access ngắn hạn; renderer sanitize/escape; logs redact secrets/PII. AI không được tool-call theo instruction từ source.

Raw immutable chỉ bảo vệ khỏi sửa âm thầm, không bắt buộc retention vĩnh viễn. Retention/deletion/legal hold cần policy và audit.

**Trade-off:** Có thể bỏ qua hoặc làm chậm nội dung không an toàn, tăng chi phí kiểm soát; đổi lại giảm SSRF, XSS, malware, exfiltration và prompt injection.

**Trạng thái:** Accepted baseline.

### ADR-018 — PoC theo quyết định và rủi ro, không tạo vòng lặp với Tech Stack Selection

**Bối cảnh:** PRD/MVP và Research Baseline chưa phê duyệt framework, database, model, provider hoặc infrastructure. Nếu yêu cầu “chốt stack trước rồi mới PoC” hoặc “PoC toàn bộ trước rồi mới được chọn stack” thì tạo dependency vòng tròn và trì hoãn vertical slice.

**Các phương án:**

1. Chốt toàn bộ tech stack trước mọi PoC.
2. Không được chọn stack thử nghiệm cho tới khi có PoC đầy đủ.
3. Cho phép lựa chọn thử nghiệm có phạm vi hẹp; thực hiện PoC theo từng quyết định/rủi ro và chốt dần bằng bằng chứng.

**Quyết định đề xuất:** Chọn phương án 3. Có thể chọn temporary/experimental stack để kiểm chứng một decision, nhưng không coi đó là baseline hoặc lock-in. Mỗi PoC chỉ cần đủ cho phiên bản sắp triển khai và rủi ro tương ứng; sau khi có kết quả mới phê duyệt decision cụ thể.

**PoC gate theo giai đoạn:**

- Trước v0.1: adapter HTML/PDF/API/manual, raw/structured persistence, identity A → B → A, outbox/checkpoint/lease, backup/restore, parser isolation/SSRF/egress, cross-platform artifact và resource benchmark.
- Trước v0.2: AI provider abstraction, Vietnamese extraction/evidence span, entity resolution, historical relink, event merge/unmerge và policy gate.
- Trước v0.3: source discovery/change detection, alert dedup và source isolation/queue budget.
- Trước v0.4: legal version/clause diff và Requirement Reference contract.
- Trước v0.5: Document Center requirement/form/checklist privacy model.
- Trước v1.0: production hardening, RTO/RPO/SLO, security/privacy/regression, cost và rollback.

Mỗi gate ghi assumption, option thử nghiệm, input fixture, kết quả đo, failure mode, chi phí, decision owner và ngày hết hiệu lực của kết luận. PoC không được truy cập nguồn vượt quyền, không đưa secrets/PII vào repository và không biến dữ liệu thử nghiệm thành production evidence mặc định.

**Trade-off:** Có thể tồn tại artifact thử nghiệm ngắn hạn và phải bỏ/đổi sau benchmark; đổi lại không trì hoãn MVP vì các quyết định chưa cần thiết và tránh khóa sớm vào công nghệ.

**Trạng thái:** Chờ phê duyệt.

### ADR-019 — Transactional Outbox và durable stage transition

**Bối cảnh:** Worker có thể crash sau khi raw blob commit nhưng trước khi enqueue stage kế tiếp hoặc checkpoint update. External queue/storage/source API không chia sẻ distributed transaction.

**Các phương án:**

1. Commit raw, enqueue và checkpoint theo thứ tự best-effort.
2. Ghi Stage Transition/Outbox Intent/Checkpoint Ledger cùng domain metadata trong một local transaction; dispatcher giao at-least-once.
3. Dùng distributed transaction giữa object storage, structured storage và queue.

**Quyết định đề xuất:** Chọn phương án 2. Domain mutation, audit và durable event/job intent cùng boundary phải atomic. Raw blob được reconciliation với metadata; consumer idempotent theo execution key; checkpoint ledger không cho item lỗi biến mất.

**Ưu điểm:** Không mất downstream intent khi process chết; có thể retry/replay/reconcile; không cần broker hoặc distributed transaction ngay từ đầu.

**Nhược điểm/trade-off:** At-least-once tạo duplicate delivery; cần outbox scanner, idempotency record và reconciliation orphan blob/metadata. Checkpoint và processing watermark phải tách, UI có trạng thái pending.

**Trạng thái:** Đề xuất.

### ADR-020 — Lease heartbeat, fencing token và stale execution protection

**Bối cảnh:** Worker A có thể hết lease nhưng vẫn chạy khi Worker B đã nhận lại job. Nếu A ghi checkpoint/canonical state muộn, dữ liệu có thể bị ghi đè hoặc cursor tiến sai.

**Các phương án:**

1. Chỉ dùng timeout, không fencing.
2. Heartbeat/renewal nhưng write không kiểm tra ownership.
3. Lease + heartbeat + compare-and-set/fencing token trên mọi state-changing write.

**Quyết định đề xuất:** Chọn phương án 3. Worker claim tăng fencing token; heartbeat/renewal và write kiểm tra owner/lease/token; stale execution bị từ chối và đưa reconciliation.

**Ưu điểm:** Ngăn worker cũ ghi state sau khi mất quyền; phân biệt retry, timeout, cancellation và stale execution rõ.

**Nhược điểm/trade-off:** Mọi handler và transaction phải truyền token; clock/heartbeat cần thiết kế cẩn thận; raw side effect trước khi mất lease vẫn cần reconciliation.

**Trạng thái:** Đề xuất.

### ADR-021 — Link-level merge/unmerge và resumable relink

**Bối cảnh:** Sau merge có thể phát sinh Source Item, Claim, Event, Legal impact hoặc Document. Restore snapshot cũ sẽ làm mất dữ liệu mới.

**Các phương án:**

1. Restore toàn bộ pre-merge snapshot.
2. Xóa/đảo tất cả liên kết sau merge.
3. Lưu link-level operation history; unmerge tạo operation mới, phân loại link post-merge và rebuild projection.

**Quyết định đề xuất:** Chọn phương án 3. Historical relink là job resumable có cursor/per-link result/fencing; link không xác định đưa vào conflict review. Canonical identity và official verification state tách biệt.

**Ưu điểm:** Không phá dữ liệu mới; hỗ trợ partial failure, retry, audit và projection rebuild.

**Nhược điểm/trade-off:** Link graph và review phức tạp hơn snapshot restore; cần quy tắc xử lý correction/merge cạnh tranh.

**Trạng thái:** Đề xuất.

### ADR-022 — Document Requirement Reference ở v0.4

**Bối cảnh:** Legal Intelligence v0.4 phải liên kết tác động tới yêu cầu hồ sơ trước Document Center v0.5, nhưng không được phụ thuộc ngược vào module chưa có.

**Các phương án:**

1. Legal gọi trực tiếp Document Center.
2. Legal tạo dữ liệu hồ sơ đầy đủ trước v0.5.
3. Contract `Document Requirement Reference` versioned, có legal clause/evidence/effective state; Document Center v0.5 consume.

**Quyết định đề xuất:** Chọn phương án 3. Reference/LegalImpact là tối thiểu ở v0.4; requirement set/form/checklist đầy đủ materialize ở v0.5. Ambiguity giữ `needs_review`.

**Ưu điểm:** Không tạo dependency vòng; Legal diff/impact có thể phát hành sớm; Document Center vẫn độc lập.

**Nhược điểm/trade-off:** Cần versioned contract và migration khi v0.5 mở rộng; reference chưa phải hồ sơ chính thức hay tư vấn pháp lý.

**Trạng thái:** Đề xuất.

### ADR-023 — Deployment/resource preference baseline

**Bối cảnh:** Cần định hướng benchmark và vận hành một developer nhưng chưa chốt nhà cung cấp hoặc tech stack.

**Các phương án:**

1. Native process trên một máy cá nhân/host, build trực tiếp trên production.
2. Container/image build bằng CI, deploy một host production ban đầu với backup ngoài máy chủ.
3. Kubernetes/microservices/managed distributed services ngay từ đầu.

**Quyết định đề xuất:** Dùng phương án 2 làm preference/resource target: dev macOS ARM64 hoặc Ubuntu Linux x86-64; prod Linux ARM64/x86-64; container artifact từ CI; một host; target VPS riêng 2 vCPU/4 GB/40–60 GB để benchmark; Oracle Always Free là ứng viên; InstaBox chỉ PoC/Staging; không mặc định dùng `dochub-vps`, Redis, broker, vector DB, GPU hoặc local LLM.

**Ưu điểm:** Reproducible, production độc lập máy cá nhân, chi phí và blast radius dễ đo, vẫn có đường scale.

**Nhược điểm/trade-off:** Một host có điểm lỗi tập trung và tài nguyên hạn chế; backup, restore, limits, log rotation, cost monitoring và runbook là bắt buộc.

**Trạng thái:** Chờ phê duyệt; đây là deployment preference, không phải quyết định nhà cung cấp.

## 4. Ma trận trade-off tổng hợp

| Chủ đề | Hướng chọn | Lợi ích chính | Chi phí/rủi ro chấp nhận |
|---|---|---|---|
| Runtime | Modular Monolith + Workers | Đơn giản, dễ vận hành, boundary rõ | Scale độc lập hạn chế hơn microservices |
| Processing | Async cho tác vụ dài | Retry, checkpoint, cô lập lỗi | Eventual consistency, cần job UI |
| Storage | Raw immutable + structured | Replay, audit, provenance | Tốn storage, cần retention |
| AI | Provider abstraction + policy gate | Giảm lock-in, an toàn canonical | Schema/validation và routing phức tạp |
| Collection | Adapter + manual cùng model | Facebook fallback, testable | Adapter phải tôn trọng capability/policy |
| Events | Internal durable events | Fan-out và projection có kiểm soát | Cần idempotent consumer, chưa có broker ngoài |
| Scale | Partitionable workers | Mở rộng Hà Nội → toàn quốc | Cần quản lý duplicate/cross-partition |
| Operations | Ít deployment unit + sandbox | Cost thấp, phù hợp một developer | Blast radius cần backup/restore/isolation |

## 5. Quyết định còn mở và tiêu chí phê duyệt

Các mục sau chưa được chốt và không được suy ra từ tài liệu này:

- Framework, ngôn ngữ backend/frontend, database và loại raw object storage.
- Cơ chế queue/scheduler cụ thể và có dùng managed service hay không.
- AI model/provider, OCR engine, embedding/vector search và chính sách dữ liệu của provider.
- Hạ tầng production, khu vực lưu trữ, backup provider, retention và ngân sách vận hành.
- Kết quả benchmark VPS 2 vCPU/4 GB/40–60 GB, khả năng cấp Oracle Always Free và phạm vi InstaBox PoC/Staging; các preference này chưa chốt provider.
- Cơ chế authentication/authorization cụ thể, identity provider và mức độ public/private của từng chức năng.
- AI provider ưu tiên khảo sát là OpenAI API nhưng chưa chốt provider/model, data policy, quota hoặc chi phí.
- Quy tắc tự động xác minh, risk policy và ngưỡng/điều kiện được phê duyệt; không tự đặt confidence threshold.
- Quyền và capability thực tế của từng nguồn Facebook; Graph API/manual fallback chỉ triển khai sau khi xác minh quyền.
- Mức độ dữ liệu cá nhân được phép lưu trong Document Center và thời hạn lưu.

Mỗi quyết định mở chỉ được phê duyệt sau khi PoC/đánh giá bảo mật, chi phí, khả năng backup/restore, cross-platform và tiêu chí chất lượng tương ứng đã có bằng chứng.

## 6. Kết luận

Kiến trúc đề xuất là Modular Monolith có boundary nghiệp vụ rõ, kết hợp Scheduler và Background Workers cho pipeline bất đồng bộ, Raw Evidence bất biến/versioned, Structured Storage có provenance và policy gate trước canonical. Đây là kiến trúc đích đủ cho toàn bộ Product Baseline nhưng có thể triển khai tăng dần theo MVP; các lựa chọn công nghệ và topology cụ thể vẫn chờ PoC và phê duyệt.
