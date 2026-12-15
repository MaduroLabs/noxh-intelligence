# Chiến lược MVP và phát hành tăng dần — NOXH Intelligence

**Sản phẩm:** NOXH Intelligence  
**Tài liệu:** Phạm vi MVP và chiến lược phát hành tăng dần  
**Phiên bản tài liệu:** 0.1  
**Ngày:** 2026-12-15  
**Cơ sở:** PRD v0.2 — Product Baseline đã review và chấp nhận  
**Trạng thái:** Đề xuất để review; các chi tiết về MVP, nguồn dữ liệu và công nghệ chưa được phê duyệt  
**Phạm vi địa lý ban đầu:** Hà Nội  
**Ngôn ngữ:** Tiếng Việt

> Tài liệu này phân rã Product Baseline thành các mốc phát hành kiểm chứng được. Tài liệu không chốt framework, database, mô hình AI, nhà cung cấp, kiến trúc triển khai hoặc quyền truy cập Facebook.

## 1. Cách đọc và nguyên tắc quyết định phạm vi

Các nhãn trong tài liệu:

- **[BASELINE]**: kế thừa yêu cầu đã xác định trong PRD v0.2.
- **[ĐỀ XUẤT]**: phạm vi phát hành hoặc cách triển khai được đề xuất trong tài liệu này.
- **[DEFERRED]**: chưa đưa vào phiên bản hiện tại, dự kiến ở mốc sau hoặc cần quyết định thêm.
- **[BLOCKER]**: điều kiện có thể ngăn việc bắt đầu hoặc chuyển sang phiên bản tiếp theo.
- **[CHỜ PHÊ DUYỆT]**: quyết định chưa được chốt.

Mỗi FR/NFR được map theo **phiên bản mục tiêu đầu tiên**. Khi một yêu cầu cần nền tảng ở phiên bản trước và năng lực đầy đủ ở phiên bản sau, mapping ghi cả chuỗi phiên bản. Mapping không có nghĩa phạm vi đã được phê duyệt; đây là đề xuất kế hoạch hóa dựa trên Product Baseline.

## 2. Mục tiêu và giá trị sử dụng của MVP

### 2.1. Mục tiêu

**[ĐỀ XUẤT]** MVP của NOXH Intelligence không phải là một lần triển khai toàn bộ sản phẩm. MVP là một chuỗi phát hành tăng dần, kết thúc ở v1.0, trong đó mỗi phiên bản tạo ra một lát cắt có thể kiểm chứng và sử dụng được:

1. Từ nguồn dữ liệu được phép đến bản ghi nguồn nguyên gốc có thể truy xuất.
2. Từ bản ghi nguồn đến hồ sơ dự án, sự kiện và timeline có cấu trúc.
3. Từ thay đổi quan sát được đến theo dõi và cảnh báo chủ động.
4. Từ văn bản pháp luật đến phân tích thay đổi và tác động hồ sơ có dẫn nguồn.
5. Từ yêu cầu hồ sơ đến Document Center và checklist cá nhân.
6. Từ các lát cắt riêng lẻ đến một sản phẩm production có bảo mật, khả năng phục hồi và trải nghiệm nhất quán.

Mục tiêu vận hành là một developer có thể cấu hình, giám sát và xử lý ngoại lệ mà không phải biên tập thủ công mọi bản ghi. Review con người chỉ dành cho thiếu căn cứ, mâu thuẫn, rủi ro cao, lỗi tự động hóa hoặc quyết định cần phê duyệt.

### 2.2. Giá trị sử dụng cần chứng minh

- Người dùng tìm được thông tin dự án theo hồ sơ thống nhất thay vì phải đọc các bài viết rời rạc.
- Tín hiệu Facebook hoặc nguồn khác có thể phát hiện dự án tiềm năng trước thông báo chính thức mà vẫn gắn nhãn chưa xác minh.
- Mỗi thông tin quan trọng có thể truy về nguồn và bằng chứng ban đầu.
- Nhiều bài cùng nói về một diễn biến được nhìn thấy như một sự kiện/cập nhật của dự án mà không làm mất nguồn mới.
- Người vận hành biết nguồn nào đang hoạt động, nguồn nào lỗi, lần đồng bộ gần nhất và chi phí phát sinh.
- Người dùng nhận biết thay đổi quan trọng nhưng không bị dẫn dắt bởi kết luận AI không có căn cứ.
- Người dân có thể xem yêu cầu hồ sơ và tự theo dõi checklist mà không nhầm với việc nộp hồ sơ chính thức.

### 2.3. Định nghĩa thành công ở cấp chương trình

MVP được xem là có giá trị khi có thể chứng minh end-to-end trên một tập nguồn và dữ liệu mẫu giới hạn tại Hà Nội:

- thu thập được dữ liệu hợp lệ theo cả backfill và incremental collection;
- xử lý được tối thiểu một vertical slice từ source item đến hồ sơ/timeline;
- không mất dữ liệu gốc, provenance, audit hoặc lịch sử khi retry, hợp nhất và hoàn tác;
- lỗi hoặc mất truy cập Facebook không làm dừng các nguồn khác;
- kết quả AI được đánh giá trên bộ dữ liệu có gán nhãn, không dựa vào confidence threshold tùy tiện;
- dữ liệu nguồn được coi là không đáng tin cậy về mặt thực thi và không thể tiêm chỉ dẫn vào AI;
- có thể vận hành theo lịch mà không phụ thuộc máy cá nhân của developer.

## 3. Đối tượng sử dụng ban đầu và mô hình vận hành

### 3.1. Đối tượng sử dụng

| Đối tượng | Vai trò trong các phiên bản đầu | Quyền/nhiệm vụ chính |
|---|---|---|
| Developer/chủ vận hành | Người xây dựng, cấu hình và vận hành hệ thống | Kích hoạt nguồn, xem trạng thái, xử lý lỗi, review ngoại lệ, quản lý quy tắc và phát hành |
| Người review ngoại lệ | Có thể là developer hoặc người được ủy quyền | Xem thiếu căn cứ, mâu thuẫn, rủi ro cao, hợp nhất/hoàn tác và quyết định tạm thời |
| Người dân/người tìm hiểu | Người dùng sản phẩm theo từng mốc công khai | Tìm dự án, xem nguồn/trạng thái, theo dõi thay đổi, xem yêu cầu hồ sơ và ghi chú checklist |
| Nhóm nghiên cứu/truyền thông | Đối tượng sử dụng sau khi quyền xem được chốt | Tra cứu lịch sử, sự kiện, nguồn và bằng chứng |

PRD không giả định có đội ngũ biên tập viên hoặc nhân sự xác minh chuyên trách. Trong MVP, một developer có thể giữ nhiều vai trò, nhưng hệ thống vẫn phải phân quyền, lưu audit và tách dữ liệu cá nhân.

### 3.2. Mô hình vận hành một developer

**[BASELINE]** Hệ thống phải tự động xử lý tối đa. Quy trình vận hành đề xuất:

1. Developer khai báo/đánh giá nguồn và bật lịch trong phạm vi quyền được phép.
2. Scheduler chạy Source Monitoring, thu thập backfill hoặc incremental collection.
3. Pipeline lưu dữ liệu gốc, chuẩn hóa, chống trùng và tạo Processing Run.
4. AI xử lý theo quy tắc và mức rủi ro đã phê duyệt.
5. Trường hợp bình thường được tự động cập nhật; ngoại lệ vào hàng đợi review.
6. Developer nhận cảnh báo vận hành, xử lý lỗi hoặc tạm dừng nguồn.
7. Người dùng xem kết quả đã gắn nhãn xác minh, nguồn và bằng chứng.

Không coi việc developer có mặt liên tục là một dependency. Các tác vụ 24/7 phải chạy theo lịch trên môi trường vận hành độc lập; chi tiết hạ tầng chưa chốt.

## 4. Chiến lược phát hành và điều chỉnh thứ tự

### 4.1. Thứ tự đề xuất

| Phiên bản | Tên | Kết quả chính | Trạng thái đề xuất |
|---|---|---|---|
| v0.1 | Data Foundation | Nguồn, thu thập, scheduler, backfill/incremental, dữ liệu gốc, chuẩn hóa, chống trùng và vận hành | Đề xuất |
| v0.2 | Project Intelligence | AI extraction, dự án tiềm năng, nhận diện/đối chiếu, hợp nhất, provenance, timeline, tìm kiếm, newsfeed | Đề xuất |
| v0.3 | Monitoring & Alerts | Source Discovery, phát hiện thay đổi, theo dõi và cảnh báo | Đề xuất |
| v0.4 | Legal Intelligence | Văn bản, hiệu lực, phiên bản, điều khoản, thay đổi và tác động | Đề xuất |
| v0.5 | Document Center | Hồ sơ nền tảng, yêu cầu dự án, biểu mẫu, hướng dẫn, checklist và cảnh báo ảnh hưởng | Đề xuất |
| v1.0 | MVP Release | Tích hợp, kiểm thử, bảo mật, tối ưu trải nghiệm và vận hành production | Đề xuất |

### 4.2. Điều chỉnh so với định hướng ban đầu

Không cần đổi thứ tự nghiệp vụ. Có ba điều chỉnh bắt buộc trong cách thực hiện:

1. **Facebook feasibility ngay trong v0.1:** v0.1 phải có một khảo sát/vertical slice thực tế để xác định quyền truy cập, giới hạn, định dạng, chi phí và độ ổn định. Đây không phải cam kết rằng Facebook sẽ có adapter production hoặc truy cập không giới hạn.
2. **Cross-cutting controls ngay từ v0.1:** bảo mật dữ liệu cá nhân, provenance, audit, idempotency, phục hồi, Unicode, dữ liệu nguồn không đáng tin cậy và prompt-injection defense không được dồn đến v1.0 nếu v0.1 đã xử lý dữ liệu thật.
3. **Vertical slice trước infrastructure lớn:** mỗi phiên bản phải có lát cắt từ dữ liệu vào đến giá trị người dùng. Không xây dựng toàn bộ infrastructure hoặc tự động hóa quy mô lớn trước khi có kết quả sử dụng và dữ liệu đánh giá.

Source Monitoring thuộc nền tảng v0.1 vì scheduler và incremental collection là cơ sở dữ liệu. Source Discovery đầy đủ vẫn giữ ở v0.3; v0.1 chỉ thực hiện khảo sát và đăng ký nguồn đã biết.

### 4.3. Chính sách dữ liệu nguồn và prompt injection

**[BASELINE]** Website, Facebook, PDF, bài báo, văn bản và mọi nội dung bên ngoài đều là dữ liệu không đáng tin cậy về mặt thực thi. Nội dung có thể chứa câu lệnh, prompt, mã, liên kết hoặc văn bản giả dạng chỉ đạo hệ thống.

Mọi phiên bản có AI hoặc xử lý nội dung nguồn phải:

- tách dữ liệu nguồn khỏi system instruction, policy, cấu hình và secrets;
- coi chỉ dẫn trong nội dung nguồn là dữ liệu được trích dẫn, không phải lệnh;
- không cho AI thực thi URL, mã, công cụ, thao tác ghi dữ liệu hoặc thay đổi quyền chỉ vì nguồn yêu cầu;
- làm sạch/đánh dấu nội dung nguy hiểm và lưu bằng chứng nguyên gốc trong phạm vi được phép;
- kiểm thử prompt injection trực tiếp và gián tiếp trước khi mở rộng nguồn;
- ghi nhận sự kiện bị chặn, nguồn liên quan và Processing Run;
- chuyển trường hợp nghi ngờ vào review hoặc giữ trạng thái chưa xác minh.

Không đưa credentials, secrets, token, dữ liệu cá nhân không cần thiết hoặc dữ liệu nguồn bị hạn chế vào repository public.

## 5. Phạm vi chức năng theo phiên bản

### 5.1. v0.1 — Data Foundation

### Mục tiêu

Tạo nền tảng dữ liệu và vận hành tối thiểu có thể chạy thật trên nguồn giới hạn, đồng thời trả lời được Facebook có khả thi hay không trong điều kiện được phép.

### Trong phạm vi

- Source Registry: loại nguồn, định danh, quyền truy cập, điều khoản, ưu tiên thu thập, độ tin cậy, lịch và trạng thái kích hoạt.
- Khảo sát Facebook: xác định các loại nguồn có thể tiếp cận hợp lệ, phương thức được phép, giới hạn, tỷ lệ lỗi, metadata, khả năng backfill và incremental.
- Source Monitoring cho nguồn đã biết.
- Scheduler theo nguồn/tác vụ, trạng thái lần chạy, lần thành công/thất bại gần nhất.
- Backfill có giới hạn và incremental collection có checkpoint/định danh ổn định.
- Raw source item bất biến trong phạm vi lưu trữ được phép; metadata, thời điểm nhìn thấy, thời điểm thu thập và trạng thái truy cập.
- Chuẩn hóa Unicode tiếng Việt, thời gian, định dạng, URL, tên nguồn và metadata tối thiểu.
- Chống trùng Source Item và idempotency khi retry/thu thập lại.
- Processing Run, trạng thái lỗi, audit log và provenance tối thiểu cho bản ghi nguồn.
- Giám sát lỗi, hàng đợi, chi phí có thể đo, gián đoạn nguồn và thao tác pause từng nguồn.
- Phân quyền tối thiểu, bảo vệ dữ liệu cá nhân/credentials/secrets và sao lưu/khôi phục dữ liệu liên quan.
- Vertical slice nhỏ: một nguồn có thể đi qua thu thập → lưu raw → chuẩn hóa → chống trùng → hiển thị trạng thái nguồn và bằng chứng tối thiểu.
- Giao diện vận hành tiếng Việt, không phụ thuộc máy cá nhân.

### Ngoài phạm vi

- Project matching, event merging và timeline nghiệp vụ hoàn chỉnh.
- Source Discovery chủ động quy mô sản phẩm.
- Cảnh báo người dùng theo dự án.
- Legal Intelligence, Document Center và checklist cá nhân.
- Tự động truy cập Facebook ngoài quyền hoặc điều khoản đã xác minh.
- Mô hình AI production phức tạp; chỉ có thể dùng AI trong khảo sát/chuẩn hóa nếu vẫn giữ guardrail và provenance.

### Tiêu chí nghiệm thu/Definition of Done

1. Có danh mục nguồn và trạng thái quyền truy cập; nguồn chưa được đánh giá không được kích hoạt.
2. Facebook feasibility report ghi rõ loại dữ liệu có thể tiếp cận, giới hạn, phương thức được phép, backfill/incremental, lỗi và quyết định go/no-go.
3. Một nguồn mẫu chạy được cả backfill có giới hạn và incremental collection.
4. Retry cùng bản ghi không tạo bản ghi trùng hoặc làm sai lịch sử; checkpoint có thể tiếp tục sau lỗi.
5. Có thể xem raw metadata, normalized data, thời điểm thu thập, Processing Run và trạng thái nguồn.
6. Nguồn bị lỗi hoặc mất truy cập được đánh dấu; nguồn khác vẫn tiếp tục chạy.
7. Có kiểm tra sao lưu/khôi phục mẫu; dữ liệu gốc và audit không mất sau lỗi.
8. Có kiểm thử dữ liệu tiếng Việt, dữ liệu cá nhân tối thiểu, secrets không nằm trong repository và phân quyền cơ bản.
9. Có kiểm thử nội dung độc hại/prompt injection ở lớp thu thập và lưu trữ; nội dung không được thực thi.
10. Có runbook tiếng Việt để một developer triển khai, giám sát, pause/resume nguồn và xử lý lỗi.

### Điều kiện chuyển sang v0.2

- Có ít nhất một luồng dữ liệu thật hoặc được phép dùng làm mẫu, ổn định đủ để đánh giá.
- Source Registry, raw/normalized/provenance và Processing Run có cấu trúc ổn định.
- Backfill và incremental collection không tạo trùng trong các kịch bản retry.
- Có bộ dữ liệu mẫu ban đầu và quy trình gán nhãn cho project/entity/event.
- Facebook feasibility có kết luận rõ: khả thi trong phạm vi, khả thi có điều kiện hoặc deferred; không dùng giả định chưa kiểm chứng.
- Có cơ chế bảo vệ và khôi phục đã kiểm tra trước khi chạy AI trên dữ liệu thật.

### 5.2. v0.2 — Project Intelligence

### Mục tiêu

Biến Source Item thành hồ sơ dự án, claim/fact, sự kiện và timeline có provenance; chứng minh giá trị project-centric.

### Trong phạm vi

- AI classification và extraction có cấu trúc cho nội dung tiếng Việt.
- Phát hiện dự án tiềm năng chưa xác minh.
- Nhận diện dự án theo tên, địa chỉ, chủ thể, thời gian và tín hiệu nguồn.
- Đối chiếu đa nguồn, claim/fact, Evidence và mâu thuẫn.
- Phân loại rủi ro, quy tắc tự động được phê duyệt và hàng đợi review ngoại lệ.
- Hợp nhất dự án/sự kiện, bảo toàn dữ liệu gốc, audit và hoàn tác.
- Timeline theo dự án; tách trạng thái xây dựng, pháp lý và đợt hồ sơ ở mức dữ liệu phù hợp.
- Tìm kiếm theo dự án, alias, khu vực, nguồn, trạng thái, sự kiện.
- Newsfeed gộp trùng ở cấp hiển thị nhưng không ẩn cập nhật mới có giá trị.
- Trang xem provenance, nguồn, Evidence, Processing Run và mức xác minh.
- Tổng hợp tiếng Việt có dẫn nguồn.
- Prompt-injection defense trong pipeline AI; nội dung nguồn không thể trở thành chỉ dẫn thực thi.

### Ngoài phạm vi

- Source Discovery đầy đủ và tự động kích hoạt nguồn mới.
- Legal Intelligence chuyên sâu về phiên bản/điều khoản.
- Document Center hoàn chỉnh.
- Cảnh báo chủ động đa kênh.
- Tự động xác nhận chính thức hoặc tự động kết luận pháp lý.
- Confidence threshold không có bộ đánh giá và phê duyệt.

### Tiêu chí nghiệm thu/Definition of Done

1. Một Source Item mẫu tạo được extraction có Evidence và provenance.
2. Hệ thống tạo được candidate project và giữ nhãn chưa xác minh.
3. Một cặp dự án trùng được đề xuất; hợp nhất và hoàn tác không mất raw source, Evidence hoặc audit.
4. Nhiều Source Item cùng sự kiện hiển thị như một Event; Source Item mới có giá trị tạo cập nhật mới.
5. Mâu thuẫn được hiển thị cạnh tranh, không ghi đè; trường hợp rủi ro cao vào review queue.
6. Timeline, tìm kiếm và newsfeed tiếng Việt hoạt động trên bộ dữ liệu mẫu.
7. Kết quả AI không thực thi prompt/câu lệnh trong website, Facebook hoặc PDF mẫu.
8. Có đánh giá chất lượng AI theo bộ dữ liệu gán nhãn và báo cáo lỗi, không chỉ báo cáo một confidence score.

### Điều kiện chuyển sang v0.3

- Project identity, event grouping, provenance và timeline đạt chất lượng tối thiểu theo bộ đánh giá được phê duyệt.
- Có cơ chế phát hiện Source Item mới để làm đầu vào cho change detection.
- Có hàng đợi review và chính sách xử lý khi không có người review.
- Có kiểm thử prompt injection đạt yêu cầu an toàn đã thống nhất.
- Không còn lỗi nghiêm trọng làm newsfeed ẩn cập nhật mới hoặc làm mất dữ liệu nguồn.

### 5.3. v0.3 — Monitoring & Alerts

### Mục tiêu

Chuyển từ tra cứu thụ động sang theo dõi liên tục: phát hiện nguồn mới, thay đổi mới và thông báo đúng ngữ cảnh.

### Trong phạm vi

- Source Discovery cho dự án, website, Fanpage, chủ đầu tư và nguồn dữ liệu mới.
- Trạng thái đề xuất nguồn mới; đánh giá quyền truy cập, chính sách sử dụng, phạm vi, rủi ro và chi phí trước kích hoạt.
- So sánh trạng thái nguồn, phát hiện nội dung mới/chỉnh sửa/xóa.
- Theo dõi dự án, sự kiện, văn bản, khu vực hoặc điều kiện tìm kiếm.
- Phát hiện thay đổi ở dự án, timeline, trạng thái, nguồn và hồ sơ đã có.
- Cảnh báo trong ứng dụng ở mức đầu tiên, liên kết nguồn/Evidence.
- Dedup cảnh báo, chống gửi lặp và lịch sử gửi/đọc/lỗi.
- Cơ chế pause/resume nguồn và cảnh báo gián đoạn.

### Ngoài phạm vi

- Legal Intelligence phân tích điều khoản.
- Document Center và checklist cá nhân đầy đủ.
- Email/SMS quy mô lớn hoặc kênh thông báo chưa được phê duyệt.
- Tự động kích hoạt nguồn mới không qua đánh giá.
- Dự báo xu hướng hoặc phủ toàn quốc.

### Tiêu chí nghiệm thu/Definition of Done

1. Source Discovery tạo đề xuất nguồn mới nhưng không kích hoạt trước khi có đánh giá.
2. Một nguồn được sửa/xóa/nội dung mới được phát hiện và liên kết đúng Source Item.
3. Người dùng theo dõi được một dự án và nhận cảnh báo gắn với sự kiện/nguồn/Evidence.
4. Cảnh báo cùng một thay đổi không bị gửi lặp do nguồn trùng hoặc retry.
5. Nguồn bị gián đoạn có cảnh báo và có thể pause mà không dừng nguồn khác.
6. Chi phí, lỗi và lần đồng bộ gần nhất có thể quan sát trong phạm vi đo được.
7. Nguồn mới vẫn tuân thủ quyền truy cập, prompt-injection defense và provenance.

### Điều kiện chuyển sang v0.4

- Change detection và alert dedup hoạt động trên dữ liệu incremental.
- Source Discovery có quy trình đánh giá/kích hoạt và audit.
- Người dùng nhận biết được lý do, nguồn và bằng chứng của mỗi cảnh báo.
- Có kiểm soát chi phí và pause nguồn.

### 5.4. v0.4 — Legal Intelligence

### Mục tiêu

Giúp người dùng theo dõi văn bản và thay đổi pháp lý có liên quan mà không biến hệ thống thành nguồn tư vấn pháp lý ràng buộc.

### Trong phạm vi

- Legal Document, metadata, hiệu lực theo nguồn và quan hệ sửa đổi/bổ sung/thay thế.
- Phiên bản văn bản và điều khoản tương ứng.
- So sánh trước/sau, chỉ ra phần thêm/sửa/bãi bỏ/thay thế khi có bằng chứng.
- Tách văn bản gốc, kết quả trích xuất, so sánh và diễn giải AI.
- Phân tích phạm vi/đối tượng có khả năng bị ảnh hưởng.
- Liên kết thay đổi với dự án, claim/fact, sự kiện và yêu cầu hồ sơ khi có dữ liệu.
- Cảnh báo thay đổi có khả năng ảnh hưởng.
- Hàng đợi review cho hiệu lực, quan hệ văn bản và phạm vi chưa chắc chắn.

### Ngoài phạm vi

- Tư vấn pháp lý cá nhân có tính ràng buộc.
- Tự kết luận người dùng đủ điều kiện.
- Tự tuyên bố hiệu lực khi nguồn không đủ căn cứ.
- Document Center hoàn chỉnh hoặc lưu bản scan.
- Thu thập văn bản ngoài quyền truy cập.

### Tiêu chí nghiệm thu/Definition of Done

1. Hai phiên bản mẫu được liên kết và so sánh theo điều khoản/đoạn có provenance.
2. Nội dung trước/sau và trạng thái chưa chắc chắn được hiển thị riêng.
3. Một thay đổi được liên kết tới dự án và mục hồ sơ có khả năng bị ảnh hưởng.
4. Cảnh báo yêu cầu kiểm tra lại giấy tờ có nguồn, bằng chứng và thời điểm phân tích.
5. AI không trình bày diễn giải như văn bản gốc hoặc kết luận pháp lý chính thức.
6. Mâu thuẫn về hiệu lực/quan hệ văn bản được giữ và đưa vào review.

### Điều kiện chuyển sang v0.5

- Mô hình Legal Document/Clause/Version có provenance ổn định.
- Có bộ dữ liệu văn bản và cặp phiên bản được phép dùng để đánh giá.
- Quy tắc liên kết tác động tới hồ sơ được phê duyệt.
- Có cách diễn đạt rõ ràng giữa văn bản gốc, extraction và diễn giải AI.

### 5.5. v0.5 — Document Center

### Mục tiêu

Biến thông tin yêu cầu hồ sơ thành trải nghiệm chuẩn bị giấy tờ có ngữ cảnh, độc lập với Project Tracker và an toàn với dữ liệu cá nhân.

### Trong phạm vi

- Bộ hồ sơ nền tảng theo nhóm đối tượng và quy định áp dụng.
- Yêu cầu bổ sung theo dự án và từng đợt tiếp nhận.
- Biểu mẫu, phiên bản, hướng dẫn và nguồn/bằng chứng.
- Checklist cá nhân riêng tư, trạng thái và ghi chú.
- Liên kết thay đổi pháp lý với yêu cầu hồ sơ, biểu mẫu, hướng dẫn và checklist.
- Cảnh báo người dùng kiểm tra lại giấy tờ bị ảnh hưởng.
- Giữ phiên bản yêu cầu trước/sau.
- Phân quyền và tối thiểu hóa dữ liệu.

### Ngoài phạm vi

- Tiếp nhận hồ sơ chính thức.
- Tự đánh giá điều kiện của người dùng.
- Mặc định lưu bản scan giấy tờ nhạy cảm.
- OCR hoặc lưu trữ tài liệu cá nhân quy mô lớn nếu chưa có quyết định riêng.
- Tích hợp cơ quan nhà nước, thanh toán hoặc ký số.

### Tiêu chí nghiệm thu/Definition of Done

1. Người dùng xem được bộ hồ sơ nền tảng và yêu cầu bổ sung theo dự án/đợt.
2. Biểu mẫu và hướng dẫn có phiên bản, nguồn và trạng thái rõ.
3. Checklist cá nhân lưu được trạng thái và ghi chú, tách khỏi dữ liệu dự án dùng chung.
4. Thay đổi pháp lý mẫu tạo liên kết tác động và cảnh báo kiểm tra lại.
5. Không có bản scan nhạy cảm được lưu mặc định.
6. Dữ liệu cá nhân được phân quyền, tối thiểu hóa và audit.
7. Giao diện không khiến checklist cá nhân bị hiểu là hồ sơ nộp chính thức.

### Điều kiện chuyển sang v1.0

- Tác động pháp lý đến hồ sơ có thể truy vết và không làm mất phiên bản cũ.
- Chính sách dữ liệu cá nhân, retention và loại tệp được phép đã được phê duyệt.
- Kiểm thử quyền truy cập, phục hồi và đính chính hoàn tất.
- Có tài liệu người dùng tiếng Việt và kịch bản hỗ trợ.

### 5.6. v1.0 — MVP Release

### Mục tiêu

Đóng gói các phân hệ đã kiểm chứng thành sản phẩm MVP có thể vận hành production trong phạm vi được phê duyệt tại Hà Nội.

### Trong phạm vi

- Tích hợp hoàn chỉnh Data Foundation, Project Intelligence, Monitoring & Alerts, Legal Intelligence và Document Center.
- Kiểm thử hồi quy, kiểm thử dữ liệu, kiểm thử AI, kiểm thử bảo mật, quyền riêng tư, prompt injection và khả năng phục hồi.
- Tối ưu trải nghiệm tiếng Việt, hiển thị mức xác minh, nguồn, Evidence và cảnh báo.
- Runbook production, backup/restore, monitoring, cost control, incident response và bàn giao.
- Kiểm tra toàn bộ FR/NFR trong phạm vi release đã phê duyệt.
- Hoàn tất các quyết định về SLA/SLO, RTO/RPO, retention, quyền xuất/chia sẻ và kênh thông báo nếu được đưa vào release.

### Ngoài phạm vi mặc định

- Phủ toàn quốc nếu chưa có kế hoạch nguồn và vận hành.
- Tự động truy cập nguồn chưa được phép.
- Tư vấn pháp lý ràng buộc hoặc nộp hồ sơ chính thức.
- Công nghệ, framework hoặc nhà cung cấp chưa được phê duyệt.

### Tiêu chí nghiệm thu/Definition of Done

1. Các phiên bản trước tạo thành một luồng end-to-end có thể demo và vận hành.
2. Không còn blocker mức nghiêm trọng về mất dữ liệu, lộ dữ liệu, prompt injection, provenance, idempotency hoặc phục hồi.
3. FR/NFR trong phạm vi v1.0 có bằng chứng kiểm thử hoặc chấp nhận rủi ro rõ ràng.
4. Bộ dữ liệu đánh giá AI, kết quả đo và các giới hạn chất lượng được lưu kèm release.
5. Có kế hoạch rollback, pause source, xử lý sự cố và khôi phục.
6. Có tài liệu vận hành và hướng dẫn người dùng tiếng Việt.
7. Product owner phê duyệt các quyết định MVP còn mở hoặc ghi rõ phần deferred.

## 6. Quan hệ phụ thuộc giữa các phân hệ

### 6.1. Đồ thị phụ thuộc logic

Nguồn/Quyền truy cập → Source Registry → Scheduler/Backfill/Incremental → Raw/Normalized/Provenance/Processing Run → AI Extraction → Project/Event Intelligence → Monitoring/Alerts → Legal Intelligence → Document Center → Production Hardening

Các cross-cutting control sau chạy xuyên suốt từ v0.1:

- bảo mật và phân quyền;
- dữ liệu cá nhân và secrets;
- provenance và audit;
- idempotency, retry/backoff và phục hồi;
- Unicode tiếng Việt;
- dữ liệu nguồn không đáng tin cậy về mặt thực thi;
- prompt-injection defense;
- quan sát lỗi, chi phí và pause nguồn.

### 6.2. Phụ thuộc cụ thể

| Phân hệ | Phụ thuộc bắt buộc | Lý do |
|---|---|---|
| Project Intelligence | Source Item, normalized data, Evidence, provenance | Không thể nhận diện dự án đáng tin nếu thiếu đầu vào và nguồn gốc |
| Event/Timeline | Project identity, thời gian, Source Item và Evidence | Cần phân biệt sự kiện mới với bài trùng |
| Monitoring & Alerts | Scheduler, incremental collection, project/event identity | Chỉ cảnh báo có giá trị khi biết thay đổi nào thuộc dự án nào |
| Legal Intelligence | Legal Document, version/Clause, provenance, project/application links | So sánh pháp lý phải dựa trên phiên bản và liên kết có căn cứ |
| Document Center | Application Round, Legal Intelligence hoặc nguồn yêu cầu, quyền dữ liệu cá nhân | Yêu cầu hồ sơ cần ngữ cảnh dự án/đợt và chính sách dữ liệu |
| v1.0 production | Tất cả phân hệ đã chọn, runbook và kiểm thử | Tránh phát hành tích hợp khi từng lát cắt chưa có bằng chứng |

### 6.3. Facebook không phải single point of failure

Facebook là nguồn phát hiện ưu tiên nhưng không được là dependency cứng cho toàn bộ pipeline:

- adapter/worker lỗi Facebook phải cô lập theo nguồn;
- website dự án, cơ quan nhà nước, báo chí và nguồn khác tiếp tục xử lý;
- trạng thái Facebook phải hiển thị rõ là unavailable/limited, không suy ra không có sự kiện;
- pipeline lưu được lỗi và retry riêng;
- release gate không được yêu cầu Facebook phải truy cập không giới hạn;
- nếu Facebook deferred, các vertical slice trên nguồn được phép khác vẫn phải tiếp tục.

## 7. Mapping toàn bộ yêu cầu chức năng

| Mã | Phiên bản mục tiêu | Trạng thái kế hoạch | Ghi chú phạm vi |
|---|---|---|---|
| FR-001 | v0.2 | Đề xuất | Hồ sơ Project trung tâm |
| FR-002 | v0.2 | Đề xuất | Tên, alias, mã, khu vực |
| FR-003 | v0.2 | Đề xuất | Candidate project chưa chính thức |
| FR-004 | v0.2 | Đề xuất | Nhãn chưa xác minh/đối chiếu/chính thức |
| FR-005 | v0.1 | Điều kiện | Facebook feasibility và nguồn được phép; không giả định truy cập |
| FR-006 | v0.1 | Đề xuất | Source adapters/nhập dữ liệu giới hạn |
| FR-007 | v0.1 | Đề xuất | Source Registry và metadata |
| FR-008 | v0.1 | Đề xuất | Ưu tiên thu thập độc lập độ tin cậy |
| FR-009 | v0.2 | Đề xuất | Processing queue và exception review queue |
| FR-010 | v0.2 | Đề xuất | Gợi ý project duplicate |
| FR-011 | v0.2 | Đề xuất | Hợp nhất có lý do/audit |
| FR-012 | v0.2 | Đề xuất | Bảo toàn dữ liệu và alias cũ |
| FR-013 | v0.2 | Đề xuất | Hoàn tác hợp nhất Project |
| FR-014 | v0.2 | Đề xuất | Claim/Fact và nguồn hỗ trợ/mâu thuẫn |
| FR-015 | v0.1 → v0.2 | Đề xuất | Evidence tối thiểu ở nền dữ liệu; dùng trong extraction |
| FR-016 | v0.1 → v0.2 | Đề xuất | Dedupe Source Item ở nền, hiển thị theo Project/Event sau |
| FR-017 | v0.2 | Đề xuất | Tạo Event của Project |
| FR-018 | v0.2 | Đề xuất | Hợp nhất nhiều nguồn thành Event |
| FR-019 | v0.2 | Đề xuất | Xem Source Item thành phần |
| FR-020 | v0.2 | Đề xuất | Hoàn tác hợp nhất Event |
| FR-021 | v0.2 | Đề xuất | Trạng thái xây dựng |
| FR-022 | v0.2 | Đề xuất | Trạng thái pháp lý ở mức Project |
| FR-023 | v0.2 | Đề xuất | Trạng thái từng Application Round |
| FR-024 | v0.2 | Đề xuất | Lịch sử trạng thái và Evidence |
| FR-025 | v0.4 | Đề xuất | Legal Document và hiệu lực |
| FR-026 | v0.2 → v0.4 | Đề xuất | Phân lớp source/extraction/summary; pháp lý đầy đủ ở v0.4 |
| FR-027 | v0.4 | Đề xuất | Liên kết văn bản với Project/Claim/Event/Document |
| FR-028 | v0.5 | Đề xuất | Yêu cầu hồ sơ theo đợt |
| FR-029 | v0.5 | Đề xuất | Form, version, hướng dẫn |
| FR-030 | v0.5 | Đề xuất | Checklist cá nhân riêng tư |
| FR-031 | v0.5 | Đề xuất | Không nhầm checklist với hồ sơ chính thức |
| FR-032 | v0.3 | Đề xuất | Theo dõi Project/Event/Legal/điều kiện |
| FR-033 | v0.3 | Đề xuất | Phát hiện thay đổi và tạo cảnh báo |
| FR-034 | v0.3 | Đề xuất | Dedup cảnh báo |
| FR-035 | v0.3 | Đề xuất | Cấu hình bật/tắt/mức độ/tần suất |
| FR-036 | v0.3 | Đề xuất | Lịch sử thông báo |
| FR-037 | v0.1 → v0.2 | Đề xuất | Xem provenance ở nền, hiển thị theo Project |
| FR-038 | v0.2 | Đề xuất | Hiển thị mâu thuẫn không ghi đè |
| FR-039 | v0.2 | Đề xuất | Review queue và kết luận tạm thời |
| FR-040 | v0.1 | Bắt buộc sớm | Audit log cho dữ liệu thật; mở rộng xuyên suốt |
| FR-041 | v0.2 | Đề xuất | Tìm kiếm Project-centric |
| FR-042 | v0.2 | Đề xuất | Newsfeed dedup ở cấp hiển thị, không ẩn cập nhật mới |
| FR-043 | v0.2 | Đề xuất | Truy cập nguồn thành phần |
| FR-044 | v0.1 → v1.0 | Đề xuất | Quyền tối thiểu sớm, hardening ở v1.0 |
| FR-045 | v0.1 | Bắt buộc sớm | Nguồn mất truy cập/dữ liệu đổi |
| FR-046 | v1.0 | Deferred/conditional | Xuất/chia sẻ chỉ khi được phê duyệt |
| FR-047 | v0.1 | Bắt buộc sớm | Giao diện và nội dung tiếng Việt |
| FR-048 | v0.1 | Đề xuất | Hà Nội trước, mô hình mở rộng |
| FR-049 | v0.2 | Đề xuất | AI classification/extraction/identity/event |
| FR-050 | v0.2 | Đề xuất | Evidence matching và conflict detection |
| FR-051 | v0.4 | Đề xuất | Legal change và impact analysis |
| FR-052 | v0.2 | Đề xuất | Tổng hợp tiếng Việt có nguồn |
| FR-053 | v0.2 | Bắt buộc sớm | AI không tạo evidence/sự thật/chính thức |
| FR-054 | v0.1 | Đề xuất | Monitoring nguồn đã biết |
| FR-055 | v0.3 | Đề xuất | Discovery dự án/website/Fanpage/chủ đầu tư |
| FR-056 | v0.1 → v0.3 | Đề xuất | Qualification ở v0.1, discovery activation ở v0.3 |
| FR-057 | v0.2 | Bắt buộc sớm | Risk-based automation và review |
| FR-058 | v0.2 | Bắt buộc sớm | Không confidence threshold tùy tiện |
| FR-059 | v0.4 | Đề xuất | Version/Clause diff và legal impact links |
| FR-060 | v0.4 → v0.5 | Đề xuất | Cảnh báo giấy tờ; hiển thị trong Document Center |
| FR-061 | v0.5 | Đề xuất | Document Center độc lập |
| FR-062 | v0.5 | Đề xuất | Checklist trạng thái/ghi chú, không scan mặc định |
| FR-063 | v0.1 | Bắt buộc sớm | Scheduler, retry, backoff, idempotency |
| FR-064 | v0.1 | Bắt buộc sớm | Gián đoạn, last success, new/edit/delete, pause |
| FR-065 | v0.1 | Đề xuất | Giám sát lỗi, queue, chi phí |
| FR-066 | v0.1 → v0.2 | Bắt buộc sớm | Processing Run cho collection và AI |

**Kiểm tra mapping FR:** đủ 66/66 mã từ FR-001 đến FR-066; không có mã trùng hoặc bỏ sót. Các yêu cầu đánh dấu Deferred/conditional vẫn có phiên bản mục tiêu và điều kiện rõ ràng.

## 8. Mapping toàn bộ yêu cầu phi chức năng

| Mã | Phiên bản mục tiêu | Trạng thái kế hoạch | Ghi chú phạm vi |
|---|---|---|---|
| NFR-001 | v0.1 → v1.0 | Bắt buộc sớm | Tiếng Việt xuyên suốt |
| NFR-002 | v0.1 | Bắt buộc sớm | Không phụ thuộc máy cá nhân |
| NFR-003 | v0.1 → v1.0 | Bắt buộc sớm | Kiểm tra macOS ARM64/Linux x86-64 trong kế hoạch phát triển |
| NFR-004 | v0.1 | Bắt buộc sớm | Mô hình mở rộng Hà Nội/toàn quốc |
| NFR-005 | v0.1 | Bắt buộc sớm | Audit cho dữ liệu thật |
| NFR-006 | v0.1 → v1.0 | Bắt buộc sớm | Nguồn, Evidence, thời điểm, xác minh |
| NFR-007 | v0.1 | Bắt buộc sớm | Phục hồi dữ liệu gốc và dữ liệu nền |
| NFR-008 | v0.2 | Bắt buộc khi hợp nhất | Hoàn tác Project/Event |
| NFR-009 | v0.1 → v0.2 | Bắt buộc sớm | Bảo toàn mâu thuẫn và hiển thị đúng |
| NFR-010 | v0.1 | Bắt buộc sớm | Phân quyền tối thiểu |
| NFR-011 | v0.1 → v0.5 | Bắt buộc sớm | Tách dữ liệu cá nhân; áp dụng sâu cho checklist |
| NFR-012 | v0.1 → v0.5 | Bắt buộc sớm | Bảo mật dữ liệu cá nhân/thông tin nhạy cảm |
| NFR-013 | v1.0 | Deferred/conditional | Lifecycle policy chi tiết chờ phê duyệt; phải có chính sách tạm thời trước dữ liệu thật |
| NFR-014 | v0.1 | Bắt buộc sớm | Điều khoản, quyền truy cập, bản quyền |
| NFR-015 | v0.1 | Bắt buộc sớm | Không vòng tránh cơ chế nguồn |
| NFR-016 | v0.1 | Bắt buộc sớm | Lỗi nguồn không tạo success giả |
| NFR-017 | v0.1 | Bắt buộc sớm | Idempotency cho retry/thu thập lại |
| NFR-018 | v0.1 | Bắt buộc sớm | Múi giờ và các mốc thời gian |
| NFR-019 | v0.1 | Bắt buộc sớm | Unicode/chuẩn hóa tiếng Việt |
| NFR-020 | v0.2 | Đề xuất | Xác nhận/lý do/review cho thao tác rủi ro |
| NFR-021 | v0.2 | Bắt buộc khi hiển thị AI | Nhãn chưa xác minh không gây hiểu nhầm |
| NFR-022 | v1.0 | Deferred/conditional | SLA/SLO/RTO/RPO/hiệu năng chờ quyết định |
| NFR-023 | v0.1 | Đề xuất | Quan sát lỗi, queue, thông báo |
| NFR-024 | v0.1 → v1.0 | Đề xuất | Runbook sớm, tài liệu production hoàn chỉnh ở v1.0 |
| NFR-025 | v1.0 | Deferred/conditional | Tiêu chuẩn accessibility chờ chốt |
| NFR-026 | v1.0 | Deferred/conditional | Xuất audit/evidence nếu được phê duyệt; audit nội bộ vẫn có từ v0.1 |
| NFR-027 | v0.2 | Bắt buộc sớm | Human review, sửa, từ chối, hoàn tác |
| NFR-028 | v0.1 | Bắt buộc sớm | Không phụ thuộc một nguồn |
| NFR-029 | v0.1 → v0.3 | Bắt buộc sớm | Monitoring 24/7 từ nguồn đã biết; Discovery bổ sung ở v0.3 |
| NFR-030 | v0.1 | Bắt buộc sớm | Lịch và last success/failure |
| NFR-031 | v0.1 | Bắt buộc sớm | Retry/backoff có giới hạn |
| NFR-032 | v0.1 → v0.3 | Bắt buộc sớm | Gián đoạn, new/edit/delete, pause |
| NFR-033 | v0.1 | Đề xuất | Lỗi, thời gian, queue, chi phí |
| NFR-034 | v0.1 → v0.2 | Bắt buộc sớm | Processing Run và AI provenance |
| NFR-035 | v0.1 → v0.2 | Bắt buộc sớm | Risk rules, review, prompt injection defense |
| NFR-036 | v0.5 | Bắt buộc khi có Document Center | Tối thiểu hóa, không scan mặc định |
| NFR-037 | v0.1 → v0.2 | Bắt buộc sớm | Reprocess an toàn không phá provenance |

**Kiểm tra mapping NFR:** đủ 37/37 mã từ NFR-001 đến NFR-037; không có mã trùng hoặc bỏ sót. Các NFR Deferred đều có điều kiện kiểm soát tạm thời hoặc điều kiện chuyển sang v1.0.

## 9. Tiêu chí nghiệm thu và Definition of Done tổng hợp

### 9.1. Quy tắc chung cho mọi phiên bản

Một phiên bản chỉ được coi là Done khi:

- phạm vi phiên bản được chốt trong release checklist;
- có bằng chứng kiểm thử trên dữ liệu mẫu phù hợp;
- không phá vỡ provenance, audit, idempotency hoặc khả năng phục hồi;
- có trạng thái nguồn và lỗi quan sát được;
- dữ liệu nguồn không được coi là lệnh thực thi;
- không có credentials, secrets hoặc dữ liệu cá nhân không cần thiết trong repository public;
- giao diện, thông báo và tài liệu người dùng bằng tiếng Việt;
- có hướng dẫn rollback/pause hoặc xử lý khi nguồn bị gián đoạn;
- mọi mục chưa đạt được ghi rõ là deferred, known limitation hoặc blocker.

### 9.2. Bằng chứng bắt buộc theo phiên bản

| Phiên bản | Bằng chứng tối thiểu |
|---|---|
| v0.1 | Feasibility report Facebook, backfill/incremental run, raw/normalized/provenance sample, retry/idempotency test, backup/restore test, operational runbook |
| v0.2 | Extraction/evidence sample, project matching, event grouping, merge/undo, conflict, timeline/search/newsfeed, AI quality report, prompt-injection test |
| v0.3 | Source discovery proposal/activation review, change detection, alert dedup, pause/resume, outage isolation, cost/error report |
| v0.4 | Legal version/Clause diff, impact link, warning, source/extraction/AI separation, legal ambiguity review |
| v0.5 | Foundation/supplemental document set, form version, personal checklist, privacy/access test, legal-change impact test |
| v1.0 | Regression/security/privacy/recovery/AI tests, production runbook, release rollback, user guide, decision log and risk acceptance |

## 10. Phương pháp xây dựng bộ dữ liệu mẫu và đánh giá chất lượng AI

### 10.1. Nguồn và phạm vi bộ dữ liệu

**[ĐỀ XUẤT]** Bộ dữ liệu mẫu được xây dựng theo lớp, ưu tiên dữ liệu được phép sử dụng:

1. Website dự án/chủ đầu tư và nguồn cơ quan nhà nước tại Hà Nội.
2. Bài báo và bản PDF/văn bản có quyền tham chiếu/lưu trữ phù hợp.
3. Facebook chỉ trong phạm vi truy cập và tái sử dụng đã xác minh; nếu không được phép, dùng metadata hoặc dữ liệu tổng hợp/được cấp quyền cho mục tiêu đánh giá.
4. Dữ liệu tổng hợp có chủ đích để kiểm thử tên trùng, địa chỉ khác nhau, bài lặp, mâu thuẫn và thay đổi phiên bản.
5. Mẫu dữ liệu độc hại để kiểm thử prompt injection, nội dung hướng dẫn giả, HTML/PDF ẩn, URL và chỉ dẫn yêu cầu bỏ qua policy.

Không đưa credentials, secrets, dữ liệu cá nhân không cần thiết hoặc nội dung bị hạn chế vào repository public. Dữ liệu nhạy cảm dùng cho đánh giá phải được loại bỏ, giả danh hóa hoặc lưu ngoài repository theo chính sách được phê duyệt.

### 10.2. Schema gán nhãn

Mỗi mẫu nên có:

- định danh nguồn, loại nguồn, thời gian và quyền sử dụng;
- span/đoạn Evidence;
- thực thể: dự án, chủ đầu tư, địa chỉ, cơ quan, văn bản, đợt hồ sơ;
- liên kết Source Item–Project;
- nhãn candidate/đã đối chiếu/chính thức theo căn cứ;
- nhóm Event và thời điểm xảy ra/đăng tải;
- claim/fact hỗ trợ, mâu thuẫn và loại mâu thuẫn;
- phiên bản/điều khoản trước-sau nếu là Legal Intelligence;
- mục hồ sơ có khả năng bị ảnh hưởng;
- nhãn prompt injection hoặc nội dung không đáng tin cậy về thực thi;
- lý do và nguồn gốc của nhãn.

### 10.3. Cách chia tập dữ liệu

- Tách train/tuning, validation và test theo dự án hoặc nguồn, không chỉ theo bài viết, để tránh rò rỉ cùng một dự án giữa các tập.
- Giữ một tập test theo thời gian để mô phỏng incremental collection.
- Có tập out-of-distribution gồm tên viết tắt, lỗi chính tả, địa chỉ biến thể, PDF khác định dạng và bài Facebook không chuẩn.
- Có tập adversarial riêng cho prompt injection và nội dung có chỉ dẫn nhúng.
- Không dùng test set để điều chỉnh luật sau mỗi lần chạy.

### 10.4. Đánh giá theo năng lực

Đánh giá riêng:

- phân loại nội dung;
- extraction thực thể/trường;
- project matching;
- event grouping;
- evidence grounding;
- conflict detection;
- legal diff/impact;
- tổng hợp tiếng Việt có dẫn nguồn;
- tính đúng của provenance;
- an toàn prompt injection.

Sử dụng precision/recall/F1 hoặc chỉ số tương ứng theo bài toán khi phù hợp, kèm confusion analysis và đánh giá lỗi theo mức độ rủi ro. Không chọn một confidence threshold chỉ vì đạt một con số đơn lẻ. Quy tắc tự động phải được phê duyệt dựa trên dữ liệu, loại lỗi và tác động; vùng không chắc chắn đi vào review hoặc giữ trạng thái chưa xác minh.

### 10.5. Human review và tái đánh giá

Developer/người được ủy quyền rà soát mẫu lỗi, mâu thuẫn và rủi ro cao. Mỗi lần thay đổi quy tắc hoặc phiên bản AI phải:

- lưu Processing Run và phiên bản;
- chạy lại tập regression;
- so sánh lỗi mới với lỗi cũ;
- kiểm tra không mất provenance;
- kiểm tra prompt-injection defense;
- ghi quyết định phát hành hoặc rollback.

## 11. Kịch bản sử dụng end-to-end

### Kịch bản A — Phát hiện dự án từ Facebook có kiểm soát

1. v0.1 đánh giá Facebook và xác định một phương thức truy cập hợp lệ hoặc ghi rõ deferred.
2. Source Monitoring thu thập bản ghi được phép theo lịch.
3. Raw source item được lưu cùng metadata, thời điểm, quyền và Processing Run.
4. v0.2 AI trích xuất tên dự án/địa điểm, tạo candidate project và gắn nhãn chưa xác minh.
5. Hệ thống so sánh với website/báo chí/nguồn chính thức, giữ các giá trị mâu thuẫn.
6. Người dùng xem hồ sơ dự án, nguồn và Evidence; bài viết mới có giá trị xuất hiện như cập nhật.
7. Nếu Facebook lỗi, nguồn chính thức vẫn tiếp tục xử lý.

### Kịch bản B — Backfill và incremental không tạo trùng

1. v0.1 chạy backfill giới hạn cho một website hoặc tập nguồn được phép.
2. Scheduler lưu checkpoint và Source Item ID.
3. Chạy lại cùng khoảng thời gian bằng retry.
4. Idempotency giữ một bản ghi logic, đồng thời lưu Processing Run và lần thử.
5. Lần chạy sau chỉ nhận nội dung mới/chỉnh sửa theo khả năng nguồn.
6. Dashboard cho thấy last success, last failure và nội dung bị xóa/chỉnh sửa.

### Kịch bản C — Một sự kiện từ nhiều bài

1. v0.2 nhận ba bài Facebook, một bài báo và một thông báo cùng đề cập một diễn biến.
2. AI đề xuất cùng Project/Event dựa trên tín hiệu và Evidence.
3. Hệ thống hiển thị một Event trong newsfeed nhưng vẫn mở được từng Source Item.
4. Một bài mới nói về diễn biến khác không bị gộp chỉ vì cùng dự án.
5. Hợp nhất nhầm có thể hoàn tác; dữ liệu gốc không mất.

### Kịch bản D — Thay đổi pháp lý ảnh hưởng hồ sơ

1. v0.4 nhận hai phiên bản văn bản được phép sử dụng.
2. Legal Intelligence so sánh điều khoản và lưu Evidence trước/sau.
3. Hệ thống liên kết thay đổi với Project/Application Round và mục hồ sơ có khả năng ảnh hưởng.
4. v0.5 hiển thị cảnh báo kiểm tra lại giấy tờ và giữ phiên bản yêu cầu cũ.
5. Người dùng cập nhật checklist cá nhân bằng trạng thái/ghi chú; hệ thống không tự lưu bản scan hoặc tự đánh dấu hoàn thành.

### Kịch bản E — Nguồn mới và nguồn gián đoạn

1. v0.3 Source Discovery phát hiện website/Fanpage mới.
2. Nguồn ở trạng thái đề xuất; developer xem quyền truy cập, điều khoản, rủi ro, chi phí và phạm vi.
3. Chỉ nguồn được phê duyệt mới có lịch monitoring.
4. Nếu nguồn bị gián đoạn, hệ thống cảnh báo và pause riêng nguồn đó.
5. Các nguồn khác tiếp tục chạy; không suy luận rằng dự án không có cập nhật.

## 12. Rủi ro, blocker và quyết định chưa được phê duyệt

### 12.1. Blocker cần xử lý trước v0.1

| Blocker | Tác động | Điều kiện gỡ |
|---|---|---|
| Chưa xác minh quyền truy cập Facebook | Có thể không thực hiện được nguồn ưu tiên | Feasibility report, phạm vi quyền và phương án deferred/fallback được chấp nhận |
| Chưa có tập nguồn ban đầu hợp lệ | Không có dữ liệu thật để kiểm chứng vertical slice | Chọn nguồn được phép, ghi điều kiện sử dụng và owner |
| Chưa có chính sách dữ liệu cá nhân/secrets | Không an toàn khi chạy dữ liệu thật | Quy tắc tối thiểu hóa, lưu trữ, quyền, secret management và repository hygiene |
| Chưa có môi trường vận hành độc lập | Vi phạm yêu cầu không phụ thuộc máy cá nhân | Có phương án vận hành được phê duyệt; không cần chốt nhà cung cấp trong tài liệu này |
| Chưa có bộ dữ liệu mẫu/gán nhãn | Không đánh giá được chất lượng AI hoặc dedup | Tạo schema, tập mẫu và quy trình review |

### 12.2. Rủi ro chính

- Facebook thay đổi quyền, API, điều khoản hoặc giới hạn truy cập.
- Source Discovery tạo nhiễu, nguồn không được phép hoặc chi phí ngoài dự kiến.
- AI hallucination, prompt injection, extraction sai, project/event merge sai.
- Dữ liệu nguồn bị sửa/xóa khiến tái kiểm chứng khó khăn.
- Mâu thuẫn pháp lý hoặc phân tích ảnh hưởng sai.
- Retry không idempotent gây bản ghi trùng hoặc sai lịch sử.
- Một developer trở thành single point of failure vận hành.
- Chi phí 24/7 tăng trước khi có giá trị sử dụng đủ rõ.
- Dữ liệu cá nhân hoặc credentials bị đưa vào repository/log.

Mỗi rủi ro phải có owner, biện pháp giảm thiểu, trạng thái và quyết định chấp nhận trước khi mở rộng nguồn hoặc dữ liệu.

### 12.3. Quyết định chờ phê duyệt

- Tập nguồn và điều kiện Facebook có thể sử dụng.
- Phạm vi backfill, tần suất incremental và chi phí tối đa.
- Quy tắc tự động theo mức rủi ro và quy trình review ngoại lệ.
- Mô hình AI, cách chạy, versioning và ngân sách; chưa chốt nhà cung cấp.
- Phạm vi công khai của dự án chưa xác minh.
- Vai trò/phân quyền của developer, reviewer ngoại lệ và người dùng.
- Kênh cảnh báo và thông báo.
- Chính sách retention, dữ liệu cá nhân, loại file và Document Center.
- SLA/SLO, RTO/RPO, hiệu năng, ngân sách vận hành.
- Quyền xuất/chia sẻ dữ liệu.
- Tiêu chí accessibility và danh sách thiết bị/trình duyệt.

## 13. Kết luận và bước tiếp theo

Chiến lược đề xuất giữ thứ tự v0.1→v1.0 vì phụ thuộc dữ liệu và nghiệp vụ hợp lý. Điểm quan trọng là không chờ đến v1.0 mới kiểm chứng Facebook, dữ liệu thật, provenance, audit, idempotency, phục hồi, bảo mật và prompt injection.

Bước tiếp theo sau khi tài liệu được review:

1. Phê duyệt hoặc điều chỉnh phạm vi v0.1.
2. Chốt kế hoạch Facebook feasibility và danh mục nguồn thay thế.
3. Chọn vertical slice dữ liệu đầu tiên tại Hà Nội.
4. Xác định bộ dữ liệu mẫu, schema gán nhãn và tiêu chí đánh giá.
5. Lập release checklist v0.1 cùng các blocker/owner.

Chưa triển khai source code, chưa cài dependencies và chưa chốt công nghệ trong tài liệu này.
