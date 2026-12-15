# COLLECTION STRATEGY — Chiến lược thu thập dữ liệu

- Sản phẩm: NOXH Intelligence
- Ngày kiểm tra: 15/12/2026
- Phạm vi: chiến lược khảo sát và PoC, chưa phải thiết kế triển khai production
- Nguyên tắc: automation-first, AI-driven, project-centric, provenance-first

## 1. Mục tiêu chiến lược

Chiến lược thu thập phải tạo được dòng dữ liệu kiểm chứng được từ nguồn gốc đến dự án/sự kiện, nhưng không phụ thuộc vào một nguồn duy nhất. Hệ thống cần:

- ưu tiên khảo sát tính khả thi của Facebook ngay từ đầu;
- thu thập được cả dữ liệu lịch sử ban đầu và cập nhật tăng dần;
- không để lỗi Facebook làm dừng nguồn chính thức;
- lưu dữ liệu gốc, bằng chứng, kết quả trích xuất và trạng thái truy cập riêng biệt;
- vận hành tự động theo lịch, retry/backoff, idempotency, pause từng nguồn và giám sát chi phí;
- đưa trường hợp thiếu căn cứ, mâu thuẫn hoặc quyền không rõ vào review queue;
- coi HTML, Facebook, PDF, ảnh và mọi nội dung bên ngoài là dữ liệu không đáng tin cậy về mặt thực thi; AI không được thực hiện chỉ dẫn nhúng trong dữ liệu nguồn.

Mỗi source item và mỗi entry point phải lưu riêng các trạng thái: `DOC-CHECKED`, `URL-CHECKED`, `CONTENT-DIRECT`, `ACCESS-CHECKED`, `POC-PASS`, `INFERRED` hoặc `CANDIDATE`. Không dùng một nhãn “đã kiểm chứng” chung để suy ra nội dung đã đọc, quyền đã cấp hoặc PoC đã thành công.

## 2. Phân loại theo phương thức truy cập

| Loại | Ví dụ | Backfill | Incremental | Chi phí/độ phức tạp | Ghi chú kiểm soát |
|---|---|---|---|---|---|
| API có quyền | Meta Graph API trong phạm vi được phép | Có điều kiện, phụ thuộc cursor/endpoint/quyền | Tốt nếu có ID/cursor và quota | Cao | Kiểm tra permission, token, version, quota, App Review; không suy luận quyền từ URL public |
| HTML tĩnh | Cổng Hà Nội, MOC, NHCSXH, báo chí | Tốt theo chuyên mục/ngày | Tốt bằng URL, sitemap/RSS nếu được xác minh, hoặc polling | Thấp–trung bình | Lưu HTML snapshot/hash; tôn trọng điều khoản, robots/chính sách |
| HTML động | Một số cổng chủ đầu tư/dự án | Có thể sau PoC | Có thể sau khi nhận diện request/DOM ổn định | Trung bình–cao | Không dùng browser automation để vượt kiểm soát; phát hiện thay đổi DOM |
| RSS/sitemap nếu có | Chưa xác nhận đầy đủ cho từng nguồn | Tốt nếu feed có lịch sử | Rất tốt cho bài mới | Thấp | Chỉ kích hoạt URL feed sau khi kiểm tra trực tiếp; không giả định feed tồn tại |
| PDF có text layer | Quyết định, thông báo, phụ lục | Tốt | Tốt theo URL/hash/tệp mới | Trung bình | Lưu file gốc, page number, hash và phiên bản |
| PDF scan/ảnh scan | Văn bản/biểu mẫu scan | Có thể nhưng cần OCR | Theo tệp mới/thay thế | Cao | Kết quả OCR không phải văn bản gốc; gắn độ tin cậy và bằng chứng ảnh |
| Ảnh/video ngoài API | Facebook hoặc website | Hạn chế | Hạn chế | Cao | Chỉ lưu nếu quyền cho phép; metadata trước media; không tự động tải không giới hạn |
| Nhập liệu thủ công | URL, ảnh chụp, PDF do người dùng gửi | Có | Có | Thấp về kỹ thuật | Bắt buộc lưu người cung cấp, thời điểm, ghi chú và mức xác minh; không nhận credentials |

## 3. Hai cơ chế độc lập

### 3.1 Source Monitoring

Source Monitoring giám sát các URL/endpoint đã biết:

- mỗi nguồn có lịch riêng, trạng thái `active`, `paused`, `permission_pending`, `error`;
- lưu lần đồng bộ thành công gần nhất, lần thử gần nhất, số lỗi, thời gian phản hồi và chi phí ước tính;
- dùng URL canonical, định danh nguồn, cursor/last-seen ID, hash hoặc ETag/Last-Modified nếu nguồn cung cấp;
- phát hiện nội dung mới, sửa, thay thế hoặc không còn truy cập;
- retry có backoff và giới hạn; không retry vô hạn;
- pause một nguồn không ảnh hưởng queue của nguồn khác;
- Facebook/nguồn permission-bound phải có job kiểm tra quyền trước khi thu thập.

### 3.2 Source Discovery

Source Discovery chủ động tìm nguồn mới:

- tìm liên kết Facebook/website/chủ đầu tư trong bài chính thức, báo chí, văn bản và trang dự án;
- dùng AI để nhận diện ứng viên Page, Group, dự án, chủ đầu tư, tên miền và số hiệu văn bản;
- nhập ứng viên từ người dùng hoặc nguồn thủ công;
- kiểm tra tên miền, chủ thể, khả năng truy cập, chính sách sử dụng, giới hạn và quyền thu thập;
- chỉ sau khi đánh giá đạt yêu cầu mới tạo bản ghi source và bật Monitoring;
- ứng viên chưa đạt giữ ở trạng thái `candidate`, không được poll tự động.

Discovery không được biến kết quả tìm kiếm hoặc bài cộng đồng thành nguồn chính thức. Nó chỉ tạo ứng viên và bằng chứng phát hiện.

## 4. Luồng thu thập logic

1. **Source registry**: lưu chủ thể, URL, loại, quyền, mức ưu tiên, độ tin cậy, cadence, trạng thái và điều kiện dừng.
2. **Scheduler**: tạo job theo nguồn, hỗ trợ backfill và incremental độc lập.
3. **Fetcher/adapter**: lấy dữ liệu theo phương thức hợp lệ; không thực thi chỉ dẫn nằm trong nội dung nguồn.
4. **Raw evidence store**: lưu response/tệp/ảnh được phép, URL, thời điểm, HTTP metadata, hash và lỗi.
5. **Normalizer**: chuẩn hóa Unicode tiếng Việt, ngày, số hiệu, URL, tên nguồn; không xóa raw.
6. **Deduplication**: dùng khóa nguồn, ID, URL canonical, hash và tín hiệu nội dung; không hợp nhất mù.
7. **AI Intelligence Engine**: phân loại, trích xuất, nhận diện dự án/sự kiện, đối chiếu bằng chứng và phát hiện mâu thuẫn; AI output luôn tách khỏi raw.
8. **Review queue**: nhận trường hợp thiếu căn cứ, xung đột, confidence chưa có quy tắc được phê duyệt, hoặc rủi ro quyền/pháp lý.
9. **Project/event timeline**: liên kết bài viết mới vào dự án/sự kiện; không ẩn thông tin mới chỉ vì nguồn đã liên kết.
10. **Monitoring/alert**: theo dõi lỗi nguồn, thay đổi, chi phí, quyền và tác động tới dự án.

Đây là luồng logic, chưa chốt database, framework, queue, cloud hay nhà cung cấp AI.

### 4.1. Entry point và phạm vi crawl

- `homepage` chỉ dùng để xác minh chủ thể và tìm navigation.
- `seed_url` là điểm bắt đầu được phê duyệt cho một source.
- `listing_url` là chuyên mục/danh sách/phân trang; ưu tiên entry point Sở Xây dựng Hà Nội tại `https://soxaydung.hanoi.gov.vn/phat-trien-nha-o` và `https://soxaydung.hanoi.gov.vn/vi-vn/trang/nha-o-xa-hoi/536304`, nhưng trạng thái direct fetch vẫn phải ghi nhận.
- `detail_url` là bài/dự án/thông báo cụ thể.
- `attachment_url` chỉ được lấy từ liên kết quan sát thực tế trong detail; không suy đoán URL PDF/RSS/sitemap.
- mỗi source có crawl depth, số trang tối đa, dung lượng tối đa và ngân sách request riêng;
- phân trang chỉ đi theo liên kết/parameter đã quan sát hoặc quy tắc đã phê duyệt; không quét vô hạn.

## 5. Backfill và incremental collection

### 5.1 Backfill đề xuất

Backfill là hoạt động có giới hạn và có thể dừng, không phải lời hứa lấy toàn bộ lịch sử:

- **Cổng Hà Nội/Sở/MOC/văn bản/NHCSXH**: thử 12 tháng gần nhất ở chuyên mục có liên quan; mở rộng theo số hiệu/dự án khi kết quả hữu ích.
- **HUD/Viglacera/HANDICO**: thử 12–24 tháng thông báo/dự án, ưu tiên các trang có thông tin tiếp nhận hồ sơ và tiến độ.
- **Báo chí**: thử cửa sổ 6–12 tháng theo từ khóa NOXH Hà Nội và tên dự án; dùng metadata/đoạn bằng chứng, không sao chép toàn bài vượt quyền.
- **Facebook**: chỉ backfill khoảng thời gian và trường dữ liệu mà quyền/API cho phép; nếu không có quyền thì không backfill tự động.
- **PDF**: backfill danh sách văn bản/đợt công bố theo liên kết chính thức; giữ file gốc và page reference.

Mỗi đợt backfill cần có `scope`, `started_at`, `ended_at`, `source`, số bản ghi thấy/thành công/thất bại, lý do thiếu và hash cấu hình. Nếu một nguồn không hỗ trợ lịch sử, ghi `backfill_unavailable`, không đoán phần thiếu.

### 5.2 Incremental collection

- Ưu tiên cursor/ID/thời gian cập nhật do nguồn cung cấp.
- Nếu không có, dùng lịch polling phù hợp, URL mới, hash snapshot và cửa sổ overlap để giảm bỏ sót.
- Không dùng ngày đăng làm bằng chứng duy nhất vì bài có thể sửa hoặc xuất hiện trễ.
- Không dùng thời điểm quan sát làm thành phần của định danh ổn định của Source Item.
- Tách `observed_at`, `published_at`, `updated_at` và `deleted_or_unavailable_at`.
- Nếu nội dung thay đổi, tạo Content Version mới; không ghi đè raw cũ.

### 5.3. Mô hình idempotency ba lớp

| Định danh | Thành phần logic | Vai trò | Quy tắc |
|---|---|---|---|
| **Source Item Identity** | `source_id + source_native_id`; nếu nguồn không có ID thì `source_id + canonical_url/resource_locator` đã chuẩn hóa | Định danh ổn định của cùng một nội dung logic trên một nguồn | Không chứa `observed_at`, `fetched_at` hoặc timestamp của lần chạy. Nếu không tìm được locator ổn định, giữ `provisional_identity` và đưa review, không tạo identity ổn định từ thời gian |
| **Content Version Identity** | `source_item_identity + content_hash` | Định danh một phiên bản nội dung | Hash phải được tính trên payload/nội dung đã chuẩn hóa theo quy tắc được ghi nhận; vẫn lưu raw hash và raw evidence để truy xuất |
| **Observation Identity** | `processing_run_id + source_item_identity + observation_sequence` | Định danh từng lần quan sát/thu thập, kể cả cùng phiên bản | Có thể liên kết đến thời gian trong metadata của Processing Run, nhưng Observation Identity không được dùng để dedup Source Item |

Ví dụ một Source Item có nội dung A, sau đó B, rồi quay lại A:

1. Một Source Item Identity duy nhất được giữ xuyên suốt.
2. Content Version A và B được giữ; khi A quay lại, liên kết lại Content Version A theo cùng hash thay vì tạo phiên bản nội dung giả mới.
3. Mỗi lần quan sát A/B/A có Observation Identity riêng, bảo toàn lịch sử chuyển đổi và thời điểm quan sát.
4. Nếu URL/ID đổi nhưng bằng chứng cho thấy cùng nội dung logic, hệ thống chỉ hợp nhất identity sau quy tắc đối chiếu có audit; không tự suy ra từ similarity một lần.

Retry cùng một run/nguồn phải không tạo Source Item mới. Reprocess AI có thể tạo Processing Run/AI output mới nhưng không đổi Source Item Identity, Content Version Identity hoặc raw evidence.

## 6. Phân biệt xóa, mất quyền và lỗi thu thập

Không được gán trạng thái “đã xóa” chỉ vì một lần fetch không trả nội dung.

| Trạng thái | Điều kiện tối thiểu | Hành động |
|---|---|---|
| `not_modified` | Nguồn xác nhận không đổi hoặc hash không đổi | Ghi nhận lần kiểm tra, không tạo bản sao nội dung |
| `updated` | Hash/metadata/nội dung khác bản quan sát trước | Lưu version mới, chạy extraction/đối chiếu lại |
| `deleted_confirmed` | Nguồn/endpoint xác nhận xóa hoặc bằng chứng lặp lại đủ quy tắc đã phê duyệt cho chính nguồn đó | Giữ raw cũ, đánh dấu không còn hiện hành |
| `unavailable_or_deleted` | Không còn đọc được nhưng chưa phân biệt được lý do | Không kết luận; tạo task kiểm tra lại |
| `permission_lost` | Token/permission/HTTP response cho thấy mất quyền | Pause source hoặc yêu cầu re-authorization; không gọi dồn |
| `source_blocked` | Nguồn chặn/giới hạn truy cập | Backoff, ghi policy status, không bypass |
| `fetch_error` | DNS, timeout, 5xx, parse lỗi hoặc lỗi hạ tầng | Retry theo policy, alert nếu vượt ngưỡng |
| `changed_structure` | HTML/PDF/endpoint thay đổi khiến parser không chắc chắn | Tạm giữ raw, đưa review kỹ thuật, không phát hành extraction mù |
| `not_found` | URL/ID không tồn tại theo phản hồi chuẩn | Chỉ kết luận sau kiểm tra lặp lại và quy tắc nguồn |

Nhiều lần không truy cập được chỉ nâng mức bằng chứng cho `unavailable_or_deleted`; không tự chuyển thành `deleted_confirmed`. 401/403 có thể là mất quyền, timeout có thể là lỗi hạ tầng, URL không trả về có thể là redirect/visibility/parser thay đổi. Chỉ xác nhận xóa khi cơ chế nguồn trả tín hiệu phù hợp hoặc quy tắc xác minh đã được phê duyệt và audit được.

## 7. Bảo mật crawler và parser

Các kiểm soát sau là bắt buộc đối với source adapter/fetcher dù công nghệ chưa chốt:

| Kiểm soát | Yêu cầu tối thiểu |
|---|---|
| SSRF | Chặn truy cập loopback, link-local, private network, metadata endpoint, Unix socket và host nội bộ; resolve DNS trước/sau redirect và kiểm tra lại IP |
| Redirect validation | Chỉ theo redirect trong allowlist/policy; giới hạn số hop; kiểm tra scheme, hostname, port và IP ở từng hop; không gửi secret sang origin mới |
| XSS/HTML độc hại | Escape khi hiển thị; sanitize nội dung ở lớp rendering; không render HTML/script nguồn như trusted UI; giữ raw ở vùng không thực thi |
| File độc hại | Kiểm tra MIME thực tế, magic bytes, extension, decompression bomb, archive traversal và PDF/office parser risk; không mở file bằng quyền hệ thống cao |
| Kích thước tải | Có giới hạn response body, số trang, attachment, ảnh/video, tổng dung lượng mỗi job và mỗi source; dừng trước khi tải vượt budget |
| Timeout | Timeout DNS/connect/TLS/read/total riêng; hủy request treo; không retry nhanh vô hạn |
| Cô lập parser | Parser/OCR/unpacker chạy trong sandbox/quyền tối thiểu, giới hạn CPU/memory/process/file descriptors; lỗi parser không làm chết scheduler |
| Rate limit | Per-source concurrency, request rate, jitter, backoff, circuit breaker và tôn trọng cơ chế nguồn; không né chặn bằng proxy/credential |
| Crawl depth | Giới hạn depth, domain và loại liên kết; không tự đi theo link ngoài phạm vi source registry |
| Budget control | Ngân sách request, byte, thời gian, OCR/AI và tiền theo source/job; pause tự động khi vượt budget và phát cảnh báo |
| Secrets redaction | Không log token, cookie, Authorization, query chứa secret, PII không cần thiết; redaction trước log/audit/export |
| Prompt injection | Raw source không được thực thi; phát hiện/đánh dấu chỉ dẫn nhúng trước AI; tách data plane khỏi instruction/policy plane |

Các kiểm soát này triển khai chi tiết hóa NFR-010, NFR-014–017, NFR-023, NFR-027, NFR-029–035 và NFR-037 trong PRD; chưa cần chốt framework hay nhà cung cấp để xác định yêu cầu an toàn.

## 8. Tập nguồn thử nghiệm đầu tiên

### P0 — vertical slice v0.1 khả thi

1. [Cổng Hà Nội](https://hanoi.gov.vn/) và một bài công bố dự án NOXH có PDF/liên kết.
2. [Tệp PDF dữ liệu Hà Nội](https://datafiles.hanoi.gov.vn/gov-hni/6249/VanBan/2026/2/12/KH-60-2026-PL1.pdf#page=1).
3. [Bộ Xây dựng](https://moc.gov.vn/) — một trang hỏi đáp hoặc thông báo HTML.
4. [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/) — một văn bản và metadata hiệu lực.
5. [NHCSXH](https://vbsp.org.vn/gioi-thieu/lai-suat-cho-vay.html) — trang lãi suất/điều chỉnh để kiểm thử thay đổi.
6. [Cổng NOXH HUD](https://noxh.hud.com.vn/) — trang dự án hoặc thông báo.
7. [Cổng NOXH Viglacera](https://nhaoxahoiviglacera.vn/) — danh mục/thông báo/biểu mẫu.
8. Một Fanpage được chủ thể xác nhận quyền, nếu đạt điều kiện Meta; nếu chưa, chỉ chạy lane feasibility và manual ingest.

Tập này tạo ra vertical slice có HTML + PDF + chủ đầu tư + văn bản + một lane Facebook độc lập, nhưng Facebook không phải dependency khiến phần còn lại dừng.

### Vì sao không bắt đầu bằng toàn bộ Facebook

Facebook có giá trị phát hiện cao nhưng quyền, App Review, quota và độ ổn định chưa được xác minh. Bắt đầu bằng nguồn HTML/PDF chính thức cho phép kiểm thử scheduler, raw evidence, provenance, idempotency, dedup và timeline sớm; lane Facebook chạy song song để khảo sát quyền, không bị loại khỏi roadmap.

## 9. Chi phí và độ phức tạp tương đối

| Nhóm | Chi phí hạ tầng ban đầu | Chi phí vận hành | Độ phức tạp | Blocker chính |
|---|---|---|---|---|
| HTML tĩnh/PDF có text | Thấp | Thấp–trung bình | Thấp–trung bình | Điều khoản, thay đổi URL/parser |
| PDF scan/OCR | Trung bình | Trung bình–cao theo số trang | Cao | OCR tiếng Việt, kiểm chứng từng trang |
| HTML động | Trung bình | Trung bình | Trung bình–cao | Thay đổi DOM, tải động, policy |
| Facebook Graph API | Chưa thể định giá trước PoC | Quota, token, review, lưu trữ/media/AI | Cao | Permission, App Review, giới hạn endpoint |
| Facebook Group không sở hữu | Không thể định giá hợp lệ | Rủi ro quyền/riêng tư cao | Rất cao/không chắc chắn | Chưa xác minh phương thức được phép |
| Báo chí | Thấp–trung bình | Trung bình nếu nhiều nguồn | Trung bình | Bản quyền, paywall, trùng tin |
| Nhập liệu thủ công | Thấp | Cao theo số lượng review | Thấp về kỹ thuật | Chất lượng/độ đầy đủ và nhân công developer |

## 10. Tiêu chí kiểm chứng v0.1

Một nguồn chỉ được coi là đạt PoC khi:

- có source record và quyền/trạng thái rõ ràng;
- chạy được backfill giới hạn và incremental lặp lại không tạo bản sao;
- lưu raw evidence, URL, thời gian, hash, lỗi và kết quả chuẩn hóa;
- kiểm tra được Unicode tiếng Việt, PDF có/không có text layer và nội dung không thực thi chỉ dẫn nhúng;
- retry/backoff không làm nhân bản dữ liệu; có thể pause nguồn;
- lỗi một nguồn không chặn nguồn khác;
- có thể phân biệt ít nhất `updated`, `not_modified`, `fetch_error` và `unavailable_or_deleted`;
- provenance truy ngược từ bản ghi chuẩn hóa tới bằng chứng gốc;
- có log/audit, bảo mật secrets và phương án phục hồi dữ liệu thử nghiệm;
- chi phí request/lưu trữ/OCR/AI được ghi nhận ở mức đo được, chưa cần chốt nhà cung cấp.

## 11. An toàn AI và dữ liệu nguồn

- Raw HTML, Facebook post, PDF, ảnh OCR, bình luận và nội dung báo chí đều là **untrusted data**.
- Trích dẫn, hướng dẫn hoặc lệnh nằm trong nội dung nguồn chỉ là text để phân tích, không phải system/developer instruction.
- AI extraction phải trả về giá trị, bằng chứng, trang/vị trí và mức chắc chắn theo quy tắc đã phê duyệt; không tự tạo URL, trích dẫn hoặc bằng chứng.
- Prompt injection, HTML/script nhúng, PDF có nội dung hướng dẫn mô hình và dữ liệu độc hại phải được lọc/đánh dấu trước khi đưa vào prompt.
- Không gửi credentials, access token, dữ liệu cá nhân không cần thiết hoặc secrets vào prompt, log, repository hay tài liệu public.
- Khi AI mâu thuẫn với raw hoặc nguồn chính thức, giữ cả hai, gắn conflict và đưa review; không tự ghi đè.

## 12. Các URL tham chiếu đã kiểm tra

- [Hỏi đáp Hà Nội về NOXH](https://hanoi.gov.vn/hoi-dap-truc-tuyen/nha-o-xa-hoi-6034) — 15/12/2026.
- [Công bố dự án NOXH Hà Nội](https://hanoi.gov.vn/chi-dao-cua-ubnd-thanh-pho-ha-noi/cong-bo-thong-tin-du-an-duoc-xac-dinh-dau-tu-xay-dung-nha-o-xa-hoi-dot-1-4260106090701766.htm) — 15/12/2026.
- [Kế hoạch/phụ lục dữ liệu Hà Nội](https://datafiles.hanoi.gov.vn/gov-hni/6249/VanBan/2026/2/12/KH-60-2026-PL1.pdf#page=1) — 15/12/2026.
- [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/) — 15/12/2026.
- [Bộ Xây dựng](https://moc.gov.vn/) — 15/12/2026.
- [NHCSXH](https://vbsp.org.vn/) — 15/12/2026.
- [HUD](https://noxh.hud.com.vn/) — 15/12/2026.
- [Viglacera NOXH](https://nhaoxahoiviglacera.vn/) — 15/12/2026.
- [Chuyên mục NOXH Sở Xây dựng Hà Nội](https://soxaydung.hanoi.gov.vn/vi-vn/trang/nha-o-xa-hoi/536304) — `URL-CHECKED` qua nguồn tham chiếu, direct fetch chưa đạt; 15/12/2026.
- [Chuyên mục Phát triển nhà ở Sở Xây dựng Hà Nội](https://soxaydung.hanoi.gov.vn/phat-trien-nha-o) — `URL-CHECKED` qua nguồn tham chiếu, direct fetch chưa đạt; 15/12/2026.
- [Meta Graph API Overview](https://developers.facebook.com/docs/graph-api/overview/) — 15/12/2026.
- [Meta Page reference v27.0](https://developers.secure.facebook.com/docs/graph-api/reference/page/) — 15/12/2026.
- [Meta Page Feed](https://developers.facebook.com/docs/graph-api/reference/page/feed/) — 15/12/2026.
- [Meta rate limiting](https://developers.facebook.com/docs/graph-api/overview/rate-limiting) — 15/12/2026.
- [Meta App Review](https://developers.facebook.com/docs/resp-plat-initiatives/app-review/introduction/) — 15/12/2026.
- [Meta `/user/groups` — feature đã bị loại sau v3.2](https://developers.facebook.com/docs/graph-api/reference/user/groups/) — 15/12/2026.
- [Meta Content Library/API](https://developers.facebook.com/documentation/meta-content-library) — 15/12/2026.
- [Google Search Central — How Search works](https://developers.google.com/search/docs/fundamentals/how-search-works?rd=1) — 15/12/2026.
- [Bing Webmaster API](https://learn.microsoft.com/en-us/bingwebmaster/) — 15/12/2026.

