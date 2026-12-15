# PRD — NOXH Intelligence

**Tên sản phẩm:** NOXH Intelligence  
**Loại tài liệu:** Product Requirements Document (PRD)  
**Phiên bản:** 0.2 — bản cập nhật theo định hướng automation-first và AI-driven  
**Ngày:** 2026-12-15  
**Trạng thái:** Product Baseline — đã review và chấp nhận; các quyết định chi tiết về MVP, nguồn dữ liệu và công nghệ vẫn chờ phê duyệt  
**Phạm vi địa lý ban đầu:** Hà Nội, có khả năng mở rộng toàn quốc  
**Ngôn ngữ giao diện và trải nghiệm:** Tiếng Việt

> Đây là tài liệu yêu cầu sản phẩm, không phải thiết kế kỹ thuật. Tài liệu không chốt framework, công nghệ, kiến trúc hạ tầng, nhà cung cấp dịch vụ, mô hình AI hay cơ chế truy cập dữ liệu của bất kỳ nền tảng nào. Sản phẩm được định hướng **automation-first** và **AI-driven**, với giả định MVP được một developer xây dựng, quản lý và vận hành; con người chỉ can thiệp vào ngoại lệ, thiếu căn cứ, mâu thuẫn hoặc rủi ro cao.

## 1. Quy ước trạng thái và cách đọc tài liệu

Mỗi nội dung trong PRD được gắn một trong các nhãn sau:

- **[ĐÃ XÁC ĐỊNH]**: yêu cầu đã được nêu rõ trong phạm vi hiện tại và được xem là cơ sở để thiết kế, phân tích và nghiệm thu.
- **[ĐỀ XUẤT]**: hướng sản phẩm được đề xuất để phục vụ review; chưa được xem là cam kết cuối cùng.
- **[CHỜ PHÊ DUYỆT]**: vấn đề cần quyết định bởi chủ sản phẩm/các bên liên quan trước khi đưa vào phạm vi cam kết.

Các mã `FR-*` là yêu cầu chức năng; các mã `NFR-*` là yêu cầu phi chức năng. Mã được giữ ổn định để phục vụ truy vết sang thiết kế, kế hoạch triển khai, kiểm thử và tiêu chí nghiệm thu.

## 2. Tóm tắt sản phẩm

### 2.1. Tầm nhìn

NOXH Intelligence là nền tảng project-centric, automation-first và AI-driven giúp thu thập, tổ chức, đối chiếu, xác minh và theo dõi thông tin về các dự án nhà ở xã hội tại Việt Nam. Sản phẩm biến một tập hợp phân tán gồm bài Facebook, bài báo, thông báo của cơ quan nhà nước, thông tin chủ đầu tư, văn bản pháp luật và tài liệu hướng dẫn thành hồ sơ dự án có cấu trúc, có lịch sử, có bằng chứng và có mức độ tin cậy minh bạch.

Trong giai đoạn đầu, hệ thống phải tự động xử lý tối đa các công việc thu thập, phân loại, trích xuất, đối chiếu, tổng hợp và cảnh báo. Một developer có thể vận hành sản phẩm thường xuyên; review thủ công là cơ chế xử lý ngoại lệ, không phải một bước bắt buộc cho mọi bản ghi.

Mục tiêu là giúp người dùng trả lời được các câu hỏi thực tế như:

- Dự án nào đang được phát hiện hoặc đang ở giai đoạn nào?
- Thông tin này nói về dự án nào, đã được xác minh đến đâu và dựa trên nguồn nào?
- Có đợt tiếp nhận hồ sơ nào đang mở, sắp mở hoặc đã kết thúc không?
- Hồ sơ cần chuẩn bị gì, theo biểu mẫu và hướng dẫn nào?
- Có thay đổi mới nào về dự án, pháp lý, sự kiện hoặc hồ sơ mà người dùng cần biết không?

### 2.2. Mục tiêu sản phẩm

**[ĐÃ XÁC ĐỊNH]**

1. Lấy **dự án** làm thực thể trung tâm; bài viết và tài liệu là nguồn/bằng chứng liên quan đến dự án.
2. Ưu tiên Facebook như một nguồn phát hiện và thu thập quan trọng hàng đầu, đồng thời không phụ thuộc vào việc Facebook cho phép truy cập dữ liệu không giới hạn.
3. Cho phép ghi nhận và theo dõi dự án tiềm năng trước khi có thông báo chính thức.
4. Phân biệt rõ thông tin chưa xác minh, thông tin đã đối chiếu và thông tin được xác nhận chính thức.
5. Đối chiếu đa nguồn, loại bỏ trùng lặp, hợp nhất có kiểm soát và hoàn tác được khi hợp nhất nhầm.
6. Hợp nhất nhiều bài viết/tài liệu cùng phản ánh một sự kiện thành một sự kiện của dự án.
7. Tách riêng các chiều trạng thái: xây dựng, pháp lý và từng đợt tiếp nhận hồ sơ.
8. Bảo đảm mọi dữ liệu trích xuất có thể truy xuất về nguồn gốc và bằng chứng ban đầu.
9. Cung cấp theo dõi thay đổi, cảnh báo và thông báo chủ động có kiểm soát.
10. Ưu tiên triển khai tại Hà Nội nhưng giữ mô hình và quy trình đủ mở để mở rộng toàn quốc.
11. Tự động hóa tối đa quy trình xử lý dữ liệu; chỉ đưa trường hợp không đủ chắc chắn, mâu thuẫn, bất thường hoặc rủi ro cao vào review thủ công.
12. Dùng AI Intelligence Engine để phân loại, trích xuất, nhận diện, đối chiếu, tổng hợp và phân tích ảnh hưởng có dẫn nguồn, với các rào chắn không tạo bằng chứng hoặc sự thật giả.
13. Duy trì hoạt động thu thập tự động 24/7 theo lịch, có retry, backoff, idempotency, giám sát gián đoạn và khả năng tạm dừng từng nguồn.
14. Tách Document Center độc lập với Project Tracker để quản lý bộ hồ sơ nền tảng, hồ sơ bổ sung, biểu mẫu, checklist và tác động pháp lý.

### 2.3. Ngoài mục tiêu

**[ĐÃ XÁC ĐỊNH]** Các nội dung sau không thuộc cam kết mặc định của PRD này:

- Tự động kết luận người dùng có đủ điều kiện mua/thuê/mua thuê mua nhà ở xã hội.
- Thay thế cơ quan có thẩm quyền trong việc xác nhận pháp lý, tiếp nhận hồ sơ hoặc ra quyết định.
- Cam kết mọi dự án, bài viết, nhóm Facebook hoặc văn bản đều được thu thập đầy đủ.
- Thu thập dữ liệu vượt quá quyền truy cập, điều khoản sử dụng, giới hạn kỹ thuật hoặc yêu cầu pháp luật của nguồn.
- Tự động tư vấn pháp lý có tính ràng buộc.
- Xử lý thanh toán, đăng ký mua nhà, nộp hồ sơ chính thức thay cho người dùng.
- Chốt công nghệ, framework, nhà cung cấp dịch vụ hoặc phương án triển khai hạ tầng.

## 3. Người dùng và nhu cầu

### 3.1. Nhóm người dùng mục tiêu

| Nhóm | Nhu cầu chính | Mức độ ưu tiên |
|---|---|---|
| Người dân/người tìm hiểu | Tìm dự án, xem trạng thái, theo dõi đợt hồ sơ, chuẩn bị giấy tờ và nhận cảnh báo | Cao |
| Developer/chủ vận hành | Xây dựng, cấu hình, giám sát, xử lý ngoại lệ và duy trì chất lượng hệ thống | Cao |
| Người review ngoại lệ | Rà soát trường hợp thiếu căn cứ, mâu thuẫn, rủi ro cao hoặc thao tác cần phê duyệt; có thể là developer hoặc người được ủy quyền | Trung bình |
| Nhóm nghiên cứu/truyền thông | Tra cứu lịch sử dự án, sự kiện, thay đổi, văn bản và bằng chứng | Trung bình |
| Quản trị vận hành | Theo dõi việc thu thập, lỗi nguồn, hàng đợi xử lý, chi phí, quyền truy cập và nhật ký; trong MVP có thể do developer đảm nhiệm | Cao |
| Cơ quan/đối tác được ủy quyền | Xem các hồ sơ, báo cáo hoặc dữ liệu được cấp quyền | Chờ phê duyệt |

### 3.2. Vấn đề cần giải quyết

- Thông tin nằm rải rác, không đồng nhất về tên dự án, địa chỉ, chủ đầu tư và thời điểm.
- Bài Facebook có giá trị phát hiện sớm nhưng thường thiếu cấu trúc, có thể trùng lặp, sửa/xóa hoặc chưa được xác minh.
- Thông tin chính thức có thể xuất hiện sau các tín hiệu ban đầu và nằm ở nhiều cơ quan/định dạng khác nhau.
- Nhiều nguồn có thể nói về cùng một sự kiện nhưng người dùng lại nhìn thấy như các tin riêng lẻ.
- Trạng thái xây dựng, pháp lý và mở nhận hồ sơ thường bị trộn lẫn, gây hiểu nhầm.
- Mâu thuẫn giữa các nguồn cần được hiển thị và giải thích, không bị âm thầm ghi đè.
- Khối lượng nguồn và thao tác lặp lại vượt khả năng xử lý thủ công liên tục của một developer.

## 4. Nguyên tắc sản phẩm

**[ĐÃ XÁC ĐỊNH]**

1. **Project-centric:** dự án là thực thể trung tâm; bài viết, tài liệu, bằng chứng và sự kiện được liên kết về dự án.
2. **Facebook-first for discovery:** Facebook là nguồn phát hiện/thông tin quan trọng hàng đầu; “ưu tiên thu thập” không đồng nghĩa với “độ tin cậy cao”.
3. **Ưu tiên và độ tin cậy độc lập:** mỗi nguồn có thuộc tính ưu tiên thu thập riêng và thuộc tính độ tin cậy riêng; không suy ra thuộc tính này từ thuộc tính kia.
4. **Phát hiện trước, xác minh sau:** dự án tiềm năng có thể được lưu và theo dõi khi chưa có thông báo chính thức.
5. **Xác minh theo cấp độ:** phải phân biệt ít nhất thông tin chưa xác minh, đã đối chiếu và được xác nhận chính thức.
6. **Bảo toàn dữ liệu gốc:** hợp nhất tạo liên kết/lịch sử; không làm mất nội dung, nguồn, bằng chứng hoặc lịch sử ban đầu.
7. **Không ghi đè thầm lặng:** mâu thuẫn được lưu, hiển thị và xử lý có lý do; thông tin mới không tự động xoá thông tin cũ.
8. **Truy xuất được:** dữ liệu trích xuất phải dẫn về bản ghi nguồn và bằng chứng ban đầu trong phạm vi được phép lưu trữ.
9. **Hoàn tác được:** hợp nhất nhầm dự án hoặc sự kiện phải có khả năng hoàn tác với nhật ký đầy đủ.
10. **Thận trọng pháp lý:** hệ thống không tự suy diễn quy định pháp luật về nhà ở xã hội; văn bản và cách diễn giải phải tách biệt.
11. **Độc lập môi trường phát triển cá nhân:** sản phẩm không được phụ thuộc vào máy tính cá nhân của lập trình viên để vận hành.
12. **Tiếng Việt là mặc định:** giao diện, nhãn, hướng dẫn, thông báo và nội dung trải nghiệm dùng tiếng Việt; thuật ngữ kỹ thuật tiếng Anh chỉ dùng khi cần.
13. **Automation-first:** hệ thống tự động xử lý các trường hợp đáp ứng quy tắc đã được phê duyệt; review thủ công chỉ dành cho ngoại lệ, thiếu căn cứ, mâu thuẫn hoặc rủi ro cao.
14. **AI-driven nhưng có giới hạn:** AI Intelligence Engine hỗ trợ nghiệp vụ bằng dữ liệu và bằng chứng có nguồn; AI không được tự tạo bằng chứng, biến suy luận thành sự thật hoặc tự xác nhận tính chính thức.
15. **Không đặt ngưỡng confidence tùy tiện:** mọi quy tắc tự động cần có căn cứ, tập đánh giá và phê duyệt; khi chưa đủ cơ sở, hệ thống phải chuyển sang review hoặc giữ trạng thái chưa xác minh.
16. **Một developer có thể vận hành MVP:** không giả định có đội ngũ biên tập viên hoặc nhân sự xác minh chuyên trách; quy trình phải giảm tối đa thao tác thủ công thường xuyên.

## 5. Kiến trúc thông tin project-centric

### 5.1. Mô hình khái niệm

**[ĐỀ XUẤT]** Dữ liệu nên được tổ chức quanh các thực thể sau; tên gọi có thể điều chỉnh khi thiết kế chi tiết:

| Thực thể | Vai trò | Nguyên tắc dữ liệu |
|---|---|---|
| **Dự án (Project)** | Hồ sơ trung tâm của một dự án/đề án có liên quan đến nhà ở xã hội | Có mã nội bộ, tên chuẩn, tên thay thế, khu vực, trạng thái xác minh và lịch sử |
| **Bản ghi nguồn (Source Item)** | Bài Facebook, bài báo, trang dự án, thông báo, tài liệu hoặc bản ghi từ nguồn khác | Lưu nguồn, thời điểm thu thập, đường dẫn/định danh, nội dung gốc trong phạm vi cho phép và trạng thái truy cập |
| **Bằng chứng (Evidence)** | Đoạn văn, trường dữ liệu, ảnh chụp, tệp hoặc vị trí trong bản ghi làm căn cứ cho một thông tin | Liên kết với bản ghi nguồn và thông tin được suy ra; có thể chỉ ra phạm vi/đoạn cụ thể |
| **Thông tin thuộc tính (Claim/Fact)** | Một phát biểu có cấu trúc về dự án, ví dụ tên, địa chỉ, chủ đầu tư, số lượng, thời điểm | Có trạng thái xác minh, nguồn hỗ trợ, nguồn mâu thuẫn, người/thời điểm ghi nhận |
| **Sự kiện (Event)** | Một diễn biến theo thời gian của dự án | Nhiều Source Item có thể cùng liên kết; không tạo tin độc lập trùng lặp mặc định |
| **Trạng thái dự án (Status Track)** | Trạng thái theo từng chiều | Tối thiểu gồm xây dựng, pháp lý và đợt tiếp nhận hồ sơ; mỗi chiều có lịch sử riêng |
| **Văn bản pháp luật (Legal Document)** | Văn bản liên quan và quan hệ hiệu lực/sửa đổi/bổ sung/thay thế | Lưu trạng thái hiệu lực theo dữ liệu nguồn; không tự tuyên bố hiệu lực ngoài bằng chứng |
| **Đợt tiếp nhận hồ sơ (Application Round)** | Một đợt tiếp nhận/đăng ký cụ thể của dự án | Có thời gian, yêu cầu, biểu mẫu, hướng dẫn, nguồn và trạng thái riêng |
| **Document Center** | Kho và cấu trúc quản lý hồ sơ nền tảng, hồ sơ bổ sung, biểu mẫu, hướng dẫn và tác động pháp lý | Độc lập với Project Tracker; MVP ưu tiên trạng thái/ghi chú, không mặc định lưu bản scan nhạy cảm |
| **Checklist hồ sơ cá nhân (Personal Application Tracker)** | Danh sách việc và tiến độ do người dùng tự theo dõi | Tách khỏi hồ sơ chính thức và Document Center dùng chung; dữ liệu cá nhân chỉ được dùng theo mục đích đã công bố |
| **Cảnh báo/Thông báo (Alert/Notification)** | Điều kiện và lần phát thông báo cho người dùng | Có tiêu chí, kênh, thời điểm, trạng thái gửi và lịch sử |
| **Thao tác hợp nhất (Merge Operation)** | Lịch sử hợp nhất/hoàn tác các thực thể | Phải lưu thực thể trước/sau, lý do, người thao tác, thời điểm và tác động |
| **Lần chạy xử lý (Processing Run)** | Một lần thu thập, trích xuất, đối chiếu, tổng hợp hoặc phân tích của hệ thống/AI | Lưu phiên bản quy trình/mô hình, thời điểm, đầu vào, đầu ra, trạng thái và liên kết provenance; không thay thế bằng chứng nguồn |

### 5.2. Quan hệ chính

```text
Dự án
 ├── có nhiều Claim/Fact ── được hỗ trợ hoặc mâu thuẫn bởi ── Bằng chứng
 ├── có nhiều Sự kiện ───── được đề cập bởi ──────────────── Source Item
 ├── có nhiều Status Track ─ theo các chiều độc lập
 ├── có nhiều Đợt tiếp nhận hồ sơ
 ├── liên quan đến nhiều Văn bản pháp luật
 └── được người dùng theo dõi bằng Alert/Personal Application Tracker

Source Item ── thuộc ── Source ── có ưu tiên thu thập và độ tin cậy độc lập
```

### 5.3. AI Intelligence Engine

**[ĐÃ XÁC ĐỊNH]** AI Intelligence Engine là một phân hệ nghiệp vụ cốt lõi, không phải một lớp trang trí giao diện. Phân hệ này hỗ trợ các luồng project, source, event, legal và document nhưng mọi kết quả phải giữ liên kết tới dữ liệu đầu vào, bằng chứng và trạng thái xử lý. Nội dung thu thập từ website, Facebook, PDF và nguồn bên ngoài phải được coi là dữ liệu không đáng tin cậy về mặt thực thi; AI không được thực hiện chỉ dẫn nhúng trong nội dung nguồn và phải có cơ chế phòng chống prompt injection.

Các năng lực nghiệp vụ gồm:

- phân loại nội dung và nguồn;
- trích xuất thực thể và thông tin có cấu trúc;
- nhận diện và đối chiếu dự án;
- nhận diện, nhóm và hợp nhất sự kiện;
- đối chiếu bằng chứng;
- phát hiện và phân loại mâu thuẫn;
- phân tích phiên bản và thay đổi pháp lý;
- phân tích phạm vi/đối tượng có khả năng bị ảnh hưởng, gồm dự án, người dùng và hồ sơ;
- tổng hợp nội dung tiếng Việt có dẫn nguồn.

AI Intelligence Engine không được:

- tự tạo bằng chứng hoặc làm cho bằng chứng không tồn tại;
- coi thông tin suy luận, dự đoán hoặc tóm tắt là sự thật gốc;
- tự xác nhận tính chính thức của dự án, văn bản, nguồn hoặc đợt tiếp nhận;
- tự động ghi đè dữ liệu mâu thuẫn;
- bỏ qua hàng đợi review khi quy tắc/rủi ro yêu cầu con người xem xét.

Kết quả AI phải được gắn nhãn là kết quả trích xuất, đối chiếu, phân tích hoặc diễn giải AI; “văn bản gốc”, “kết quả trích xuất” và “diễn giải AI” luôn là các lớp dữ liệu khác nhau.

### 5.4. Trang hồ sơ dự án

**[ĐỀ XUẤT]** Trang dự án là điểm truy cập chính và nên có các khu vực:

1. Tóm tắt: tên chuẩn, tên khác, địa điểm, chủ thể liên quan, mức xác minh, ngày cập nhật.
2. Trạng thái độc lập: xây dựng, pháp lý, đợt hồ sơ; hiển thị riêng, không gộp thành một nhãn duy nhất.
3. Dòng thời gian sự kiện đã hợp nhất.
4. Tập nguồn và bằng chứng, bao gồm cả nguồn chưa xác minh và nguồn mâu thuẫn.
5. Văn bản pháp luật liên quan và lịch sử hiệu lực/sửa đổi/thay thế.
6. Đợt tiếp nhận hồ sơ, biểu mẫu, yêu cầu và hướng dẫn.
7. Lịch sử thay đổi, hợp nhất/hoàn tác và phiên bản dữ liệu.
8. Cảnh báo và thao tác theo dõi.

## 6. Thu thập dữ liệu đa nguồn

### 6.1. Nhóm nguồn trong phạm vi

**[ĐÃ XÁC ĐỊNH]** Sản phẩm phải thiết kế để tiếp nhận dữ liệu từ:

- Facebook: trang, nhóm, bài viết, bình luận hoặc định dạng khác chỉ trong phạm vi quyền truy cập và cơ chế được phép.
- Chủ đầu tư và đơn vị phát triển dự án.
- Website/trang thông tin chính thức của dự án.
- Bộ Xây dựng.
- Sở Xây dựng, trước mắt ưu tiên địa bàn Hà Nội.
- Cơ quan ban ngành có liên quan.
- Báo chí và cơ quan truyền thông.
- Cơ sở dữ liệu/văn bản pháp luật phù hợp.

Nguồn khác chỉ được bổ sung sau khi xác định được mục đích, quyền truy cập, rủi ro và phạm vi dữ liệu.

### 6.2. Đặc tính mỗi nguồn

Mỗi nguồn cần có tối thiểu:

- loại nguồn và tổ chức/chủ thể phát hành;
- định danh và đường dẫn hoặc tham chiếu nguồn;
- trạng thái truy cập (công khai, được cấp quyền, không còn truy cập, chưa xác định);
- thời điểm xuất bản/ban hành nếu có;
- thời điểm hệ thống thu thập/nhìn thấy;
- phương thức thu thập được phép;
- độ tin cậy đã cấu hình hoặc chưa đánh giá;
- ưu tiên thu thập;
- giới hạn, điều kiện và ghi chú sử dụng;
- lịch sử thay đổi hoặc phiên bản khi nguồn hỗ trợ.

### 6.3. Ưu tiên thu thập và độ tin cậy

**[ĐÃ XÁC ĐỊNH]** Đây là hai thuộc tính độc lập:

- **Ưu tiên thu thập:** quyết định mức độ hệ thống nên dành nguồn lực để phát hiện/theo dõi nguồn, dựa trên khả năng phát hiện sớm, mức độ phù hợp, độ phủ hoặc mục tiêu vận hành.
- **Độ tin cậy:** thể hiện mức độ có thể dùng nguồn làm căn cứ cho một claim/fact cụ thể, dựa trên danh tính nguồn, tính chính thức, tính đầy đủ, tính nhất quán, lịch sử và đối chiếu.

Ví dụ, Facebook có thể có ưu tiên thu thập cao để phát hiện sớm nhưng một bài đăng cá nhân chưa được đối chiếu vẫn có độ tin cậy thấp cho các kết luận chính thức. Ngược lại, một văn bản cơ quan có thể có độ tin cậy cao cho phạm vi được văn bản đề cập nhưng không nhất thiết phải có ưu tiên thu thập cao ở mọi thời điểm.

### 6.4. Hai cơ chế thu thập độc lập

**[ĐÃ XÁC ĐỊNH]** Hệ thống phải tách biệt hai cơ chế nghiệp vụ:

1. **Source Monitoring:** giám sát định kỳ các nguồn đã biết, theo lịch và cấu hình riêng của từng nguồn. Cơ chế này phát hiện nội dung mới, nội dung đã chỉnh sửa, nội dung bị xóa, thay đổi metadata hoặc gián đoạn truy cập.
2. **Source Discovery:** chủ động phát hiện dự án, website, Fanpage, chủ đầu tư và nguồn dữ liệu mới từ tín hiệu được phép. Cơ chế này tạo đề xuất nguồn/dự án mới, không tự động kích hoạt thu thập khi chưa qua kiểm tra điều kiện.

Source Monitoring duy trì độ mới của danh mục nguồn đã biết; Source Discovery mở rộng độ phủ. Hai cơ chế có thể dùng chung AI Intelligence Engine nhưng phải có trạng thái, lịch sử và chỉ số vận hành riêng.

### 6.5. Đánh giá và kích hoạt nguồn mới

**[ĐÃ XÁC ĐỊNH]** Trước khi kích hoạt một nguồn mới, hệ thống hoặc developer phải đánh giá và lưu:

- khả năng truy cập và tính ổn định của nguồn;
- quyền thu thập, điều khoản sử dụng, giới hạn kỹ thuật và quyền tái sử dụng;
- loại dữ liệu, độ nhạy cảm, phạm vi và tần suất phù hợp;
- phương thức thu thập được phép, lịch thu thập và chi phí dự kiến;
- độ tin cậy ban đầu, ưu tiên thu thập và rủi ro;
- lý do kích hoạt, người/quy trình phê duyệt và ngày rà soát lại.

Nguồn chưa đạt điều kiện phải ở trạng thái đề xuất/chưa kích hoạt. AI có thể hỗ trợ đánh giá nhưng không được tự bỏ qua điều kiện quyền truy cập hoặc chính sách sử dụng.

### 6.6. Quy trình thu thập và hàng đợi xử lý

**[ĐỀ XUẤT]** Quy trình tự động logic:

1. Source Monitoring kiểm tra nguồn đã biết theo lịch hoặc Source Discovery tạo đề xuất nguồn/bản ghi mới.
2. Kiểm tra quyền truy cập, trạng thái nguồn, định danh và idempotency trước khi thu thập.
3. Lưu định danh, metadata, thời điểm và nội dung/bằng chứng trong phạm vi được phép.
4. Chuẩn hóa tối thiểu: ngôn ngữ, thời gian, địa chỉ, tên chủ thể, định dạng văn bản và Unicode tiếng Việt.
5. AI Intelligence Engine phân loại và trích xuất tín hiệu về dự án, sự kiện, pháp lý và hồ sơ.
6. Đối chiếu dự án, phát hiện trùng lặp và tạo liên kết hoặc đề xuất liên kết.
7. Đối chiếu bằng chứng, phát hiện mâu thuẫn và đánh giá mức rủi ro.
8. Tự động cập nhật khi đáp ứng quy tắc đã được phê duyệt; chuyển trường hợp thiếu căn cứ, mâu thuẫn hoặc rủi ro cao vào hàng đợi review.
9. Ghi Processing Run, kết quả, nguồn/bằng chứng, lịch sử và trạng thái lỗi.

Hệ thống phải thể hiện khi một nguồn không thể thu thập, bị giới hạn, thay đổi hoặc không còn truy cập; không coi sự vắng mặt của dữ liệu là bằng chứng rằng sự kiện không xảy ra.

## 7. Dự án tiềm năng chưa được xác minh

### 7.1. Khái niệm

**[ĐÃ XÁC ĐỊNH]** Dự án tiềm năng là hồ sơ tạm thời được tạo từ một hoặc nhiều tín hiệu nguồn, khi hệ thống chưa có đủ căn cứ để khẳng định danh tính hoặc trạng thái chính thức. Hồ sơ này vẫn được lưu trữ, theo dõi và có thể nhận thêm nguồn/evidence.

### 7.2. Vòng đời đề xuất

**[ĐỀ XUẤT]**

`Mới phát hiện → Cần rà soát → Đã đối chiếu một phần → Đã xác nhận chính thức → Đã đóng/không còn theo dõi`

Các trạng thái trên mô tả mức xác minh hồ sơ, không thay thế trạng thái xây dựng, pháp lý hoặc đợt hồ sơ. “Không còn theo dõi” không có nghĩa dữ liệu gốc bị xóa.

### 7.3. Yêu cầu quản lý

- Ghi rõ vì sao hồ sơ được tạo và nguồn nào khởi tạo.
- Cho phép thêm tên gọi, địa điểm, chủ đầu tư hoặc tín hiệu chưa chắc chắn mà không biến chúng thành thông tin đã xác nhận.
- Có hàng đợi review ngoại lệ, mức ưu tiên, lý do đưa vào hàng đợi và người xử lý khi cần; MVP không giả định có nhân sự review chuyên trách.
- Cho phép AI tự động bổ sung nguồn, claim/fact và sự kiện khi đáp ứng quy tắc đã được phê duyệt, nhưng giữ nhãn chưa xác minh cho đến khi đủ căn cứ.
- Hiển thị công khai/cho người dùng phù hợp với nhãn “chưa xác minh” và cảnh báo không phải thông báo chính thức.
- Khi được xác minh, liên kết toàn bộ bài Facebook, bài báo, văn bản và dữ liệu lịch sử liên quan vào hồ sơ thống nhất của dự án theo quy tắc truy vết.

## 8. Nhận diện, đối chiếu, trùng lặp và hợp nhất

### 8.1. Nhận diện dự án

**[ĐỀ XUẤT]** Tín hiệu nhận diện có thể gồm tên chuẩn/tên thay thế, địa chỉ, phường/xã, quận/huyện, tọa độ nếu có căn cứ, chủ đầu tư, đơn vị liên quan, quy mô, mốc thời gian, mã/số văn bản và liên kết nguồn. Tín hiệu chỉ hỗ trợ nhận diện; không tự động biến thành kết luận chính thức.

### 8.2. Đối chiếu đa nguồn

- Mỗi claim/fact phải có danh sách nguồn hỗ trợ và nguồn mâu thuẫn.
- Nêu rõ loại đối chiếu: trùng khớp, bổ sung, khác thời điểm, khác phạm vi, mâu thuẫn hoặc chưa đủ dữ kiện.
- Kết quả đối chiếu có thể là “chưa xác minh”, “đã đối chiếu” hoặc “được xác nhận chính thức”.
- Khi nhiều nguồn cùng nói một việc, hệ thống phải phân biệt “nhiều nguồn lặp lại” với “nhiều nguồn độc lập xác nhận”.
- Không dùng số lượng bài đăng để tự động kết luận độ tin cậy.

### 8.3. Trùng lặp và hợp nhất dự án

**[ĐÃ XÁC ĐỊNH]** Hệ thống phải:

- phát hiện và hiển thị các hồ sơ có khả năng là cùng một dự án;
- cho phép hợp nhất có kiểm soát, nêu lý do và người thực hiện;
- giữ lại toàn bộ bản ghi nguồn, bằng chứng, lịch sử và định danh cũ;
- tạo liên kết chuyển hướng từ hồ sơ cũ sang hồ sơ hợp nhất;
- không tự động ghi đè claim mâu thuẫn; phải lưu các phiên bản/giá trị cạnh tranh;
- hỗ trợ hoàn tác hợp nhất, khôi phục quan hệ và bảo toàn audit log;
- hạn chế hợp nhất một chiều không thể khôi phục.

### 8.4. Mặc định hiển thị

**[ĐÃ XÁC ĐỊNH]** Newsfeed mặc định chỉ loại bỏ trùng lặp ở cấp hiển thị. Việc một bài viết đã được liên kết vào hồ sơ dự án không được làm mất hoặc ẩn một thông tin mới có giá trị. Nếu bản ghi mới phản ánh sự kiện mới, thay đổi trạng thái, bằng chứng mới hoặc cập nhật đáng kể, hệ thống phải hiển thị dưới dạng sự kiện hoặc cập nhật của dự án và liên kết tới nguồn thành phần. Người dùng vẫn phải có cách xem nguồn gốc, mở danh sách nguồn và chuyển sang chế độ hiển thị từng Source Item khi được hỗ trợ.

## 9. Tổng hợp sự kiện

### 9.1. Mục tiêu

Nhiều bài Facebook, bài báo, thông báo hoặc văn bản cùng đề cập đến một diễn biến phải được tổng hợp thành một sự kiện của dự án, thay vì hiển thị thành nhiều tin rời rạc có cùng nội dung.

### 9.2. Mô hình sự kiện

**[ĐỀ XUẤT]** Một sự kiện có:

- tiêu đề và mô tả chuẩn hóa;
- thời điểm xảy ra, thời điểm được công bố và khoảng thời gian nếu chưa xác định chính xác;
- loại sự kiện;
- dự án liên quan;
- danh sách Source Item và Evidence;
- mức xác minh;
- phiên bản nội dung và lịch sử chỉnh sửa;
- các diễn giải khác nhau nếu nguồn mâu thuẫn.

### 9.3. Quy tắc hợp nhất sự kiện

- Cùng dự án, cùng chủ đề và cùng mốc thời gian là tín hiệu để đề xuất nhóm.
- Nguồn có thể đưa tin ở các thời điểm khác nhau nhưng vẫn thuộc một sự kiện; cần phân biệt thời điểm xảy ra với thời điểm đăng tải.
- Một nguồn có thể đề cập nhiều sự kiện; không bắt buộc gắn toàn bộ bài vào một sự kiện duy nhất.
- Khi chưa đủ chắc chắn, tạo “nhóm sự kiện đề xuất” hoặc giữ các sự kiện riêng, không hợp nhất thầm lặng.
- Hợp nhất sự kiện phải hoàn tác được và không làm mất bản ghi nguồn.

## 10. Theo dõi vòng đời dự án với các chiều độc lập

### 10.1. Ba chiều bắt buộc

**[ĐÃ XÁC ĐỊNH]**

1. **Trạng thái xây dựng:** phản ánh tiến triển vật lý/xây dựng theo thông tin có căn cứ.
2. **Trạng thái pháp lý:** phản ánh các thông tin pháp lý được nguồn/văn bản đề cập; không tự suy diễn kết luận pháp lý.
3. **Trạng thái đợt tiếp nhận hồ sơ:** phản ánh từng đợt cụ thể, gồm chưa công bố, sắp mở, đang tiếp nhận, tạm dừng, đã kết thúc hoặc trạng thái khác được nguồn nêu.

Không dùng một trạng thái tổng hợp để thay thế ba chiều trên. Một dự án có thể có trạng thái xây dựng và pháp lý khác nhau; mỗi đợt hồ sơ có lịch sử, thời hạn và yêu cầu riêng.

### 10.2. Lịch sử trạng thái

Mỗi thay đổi phải lưu giá trị trước/sau, thời điểm hiệu lực hoặc thời điểm được ghi nhận nếu hai mốc khác nhau, nguồn/bằng chứng, người hoặc quy trình cập nhật, mức xác minh và ghi chú mâu thuẫn.

## 11. Theo dõi văn bản pháp luật

### 11.1. Phạm vi

**[ĐÃ XÁC ĐỊNH]** Sản phẩm theo dõi văn bản có liên quan đến các thông tin dự án, điều kiện/quy trình/hồ sơ hoặc hướng dẫn mà nguồn chính thức đề cập. Sản phẩm không tự kết luận quy định pháp luật nếu không có nguồn và bối cảnh phù hợp.

### 11.2. Thông tin cần lưu

- tên/số/ký hiệu, loại văn bản, cơ quan ban hành và ngày ban hành nếu có;
- đường dẫn hoặc tham chiếu nguồn;
- thời điểm có hiệu lực theo văn bản/nguồn;
- trạng thái được công bố: chưa hiệu lực, đang hiệu lực, hết hiệu lực, bị sửa đổi/bổ sung, bị thay thế hoặc chưa xác định;
- quan hệ sửa đổi, bổ sung, thay thế, hướng dẫn hoặc liên quan;
- phiên bản và lịch sử thay đổi;
- các đoạn/bằng chứng được dùng để liên kết với claim/fact hoặc dự án;
- cảnh báo rằng trạng thái chưa được xác minh nếu nguồn không đủ.

### 11.3. Nguyên tắc hiển thị

- Tách “nội dung văn bản” khỏi “diễn giải sản phẩm”.
- Luôn hiển thị nguồn, ngày kiểm tra và phạm vi áp dụng được nêu trong nguồn.
- Không coi bản sao, bài tóm tắt hoặc bài báo là văn bản gốc nếu chưa có căn cứ.
- Khi quan hệ hiệu lực mâu thuẫn, hiển thị cả hai và đưa vào hàng đợi xác minh.

### 11.4. Legal Intelligence

**[ĐÃ XÁC ĐỊNH]** Legal Intelligence là năng lực nghiệp vụ của AI Intelligence Engine, tập trung vào việc phát hiện và giải thích có dẫn nguồn các thay đổi pháp lý liên quan đến sản phẩm. Năng lực này phải:

- đối chiếu phiên bản văn bản và điều khoản tương ứng;
- phân tích nội dung trước và sau thay đổi, nêu rõ đoạn/điều khoản bị thêm, sửa, bãi bỏ hoặc thay thế khi có đủ bằng chứng;
- xác định phạm vi và đối tượng có khả năng bị ảnh hưởng, không khẳng định phạm vi pháp lý ngoài nội dung nguồn;
- liên kết thay đổi pháp lý với dự án, yêu cầu hồ sơ, biểu mẫu, hướng dẫn và checklist có liên quan;
- tạo cảnh báo để người dùng kiểm tra lại giấy tờ bị ảnh hưởng;
- phân biệt rõ văn bản gốc, kết quả trích xuất, so sánh phiên bản và diễn giải AI.

Kết quả Legal Intelligence phải nêu nguồn, phiên bản, thời điểm phân tích và trạng thái chưa chắc chắn nếu có. AI không được tự tuyên bố văn bản có hiệu lực, tự đưa ra tư vấn pháp lý ràng buộc hoặc tự đánh dấu một yêu cầu hồ sơ là bắt buộc nếu không có căn cứ nguồn phù hợp.

## 12. Document Center và tiến độ hồ sơ cá nhân

### 12.1. Phạm vi và ranh giới

**[ĐÃ XÁC ĐỊNH]** Document Center là phân hệ độc lập với Project Tracker. Project Tracker theo dõi dự án, sự kiện và trạng thái dự án; Document Center theo dõi cấu trúc yêu cầu hồ sơ, biểu mẫu, hướng dẫn, checklist và tác động của thay đổi pháp lý.

Document Center không phải hệ thống tiếp nhận hồ sơ chính thức, không tự kết luận người dùng đủ điều kiện và không mặc định lưu bản scan giấy tờ nhạy cảm trong MVP.

### 12.2. Bộ hồ sơ và yêu cầu theo ngữ cảnh

**[ĐỀ XUẤT]** Document Center nên quản lý các lớp sau:

- bộ hồ sơ nền tảng theo từng nhóm đối tượng và quy định áp dụng;
- hồ sơ/yêu cầu bổ sung theo từng dự án và đợt tiếp nhận;
- biểu mẫu và phiên bản biểu mẫu;
- hướng dẫn chuẩn bị từng giấy tờ;
- ghi chú về bản sao/bản chính/chứng thực chỉ khi được nguồn nêu;
- nơi/cách nộp, hạn cuối, mốc quan trọng và trạng thái cập nhật theo nguồn;
- nguồn và bằng chứng cho từng yêu cầu;
- quan hệ giữa yêu cầu hồ sơ nền tảng và yêu cầu bổ sung của dự án.

Một yêu cầu chỉ được hiển thị là bắt buộc khi có căn cứ nguồn phù hợp; kết quả AI phải được tách khỏi văn bản gốc và có nhãn rõ ràng.

### 12.3. Checklist hồ sơ cá nhân

**[ĐÃ XÁC ĐỊNH]** Người dùng có thể tạo checklist hồ sơ cá nhân riêng tư, độc lập với hồ sơ dự án và bộ yêu cầu dùng chung. Đây là công cụ tự quản lý/nhắc việc, không phải hồ sơ nộp chính thức.

**[ĐỀ XUẤT]** Cho phép đánh dấu từng mục như “chưa bắt đầu”, “đang chuẩn bị”, “đã chuẩn bị”, “cần cập nhật” hoặc “không áp dụng theo ghi chú của người dùng”; cho phép ghi chú cá nhân và đặt nhắc việc. MVP ưu tiên lưu trạng thái và ghi chú; không mặc định tải lên hoặc lưu bản scan giấy tờ nhạy cảm.

### 12.4. Tác động pháp lý đến hồ sơ

**[ĐÃ XÁC ĐỊNH]** Khi Legal Intelligence phát hiện thay đổi có khả năng ảnh hưởng đến yêu cầu hồ sơ, biểu mẫu, hướng dẫn hoặc checklist, hệ thống phải:

- liên kết thay đổi với các mục hồ sơ bị ảnh hưởng;
- tạo cảnh báo yêu cầu người dùng kiểm tra lại giấy tờ;
- giữ lại phiên bản yêu cầu trước và sau thay đổi;
- nêu rõ nguồn, bằng chứng, thời điểm phân tích và mức chưa chắc chắn;
- không tự động xóa hoặc đánh dấu hoàn thành các mục checklist cá nhân.

## 13. Theo dõi thay đổi, cảnh báo và thông báo chủ động

### 13.1. Đối tượng theo dõi

Người dùng có thể theo dõi một hoặc nhiều dự án, khu vực, loại sự kiện, văn bản, đợt hồ sơ hoặc điều kiện tìm kiếm. Việc theo dõi phải có thể bật/tắt và xóa theo quyền của người dùng.

### 13.2. Loại thay đổi

**[ĐỀ XUẤT]**

- phát hiện dự án tiềm năng mới;
- dự án được liên kết thêm nguồn hoặc nâng mức xác minh;
- thay đổi trạng thái xây dựng/pháp lý/đợt hồ sơ;
- đợt tiếp nhận mới hoặc thay đổi thời hạn;
- văn bản được phát hiện sửa đổi, bổ sung, thay thế hoặc thay đổi trạng thái nguồn;
- thông tin mâu thuẫn mới hoặc thay đổi kết quả đối chiếu;
- nguồn bị mất truy cập hoặc nội dung đã thay đổi;
- thay đổi trong yêu cầu hồ sơ/biểu mẫu/hướng dẫn.

### 13.3. Yêu cầu thông báo

- Nêu rõ thay đổi nào đã kích hoạt thông báo.
- Liên kết về dự án, sự kiện, nguồn và bằng chứng liên quan.
- Không gửi lặp lại nhiều thông báo cho cùng một thay đổi đã hợp nhất.
- Cho phép người dùng cấu hình mức độ, tần suất và kênh trong phạm vi sản phẩm hỗ trợ.
- Ghi nhận trạng thái tạo, gửi, thất bại, đọc và tắt thông báo.
- Không tiết lộ dữ liệu cá nhân hoặc nội dung hạn chế cho người không có quyền.

## 14. Quản lý nguồn gốc, độ tin cậy và thông tin mâu thuẫn

### 14.1. Provenance bắt buộc

**[ĐÃ XÁC ĐỊNH]** Mọi dữ liệu trích xuất hoặc chuẩn hóa cần có khả năng truy xuất về:

- bản ghi nguồn ban đầu;
- định danh/đường dẫn/tham chiếu nguồn;
- thời điểm nguồn được xuất bản và hệ thống nhìn thấy nếu có;
- thời điểm hệ thống thu thập;
- đoạn, trường, trang, ảnh hoặc tệp làm bằng chứng khi khả thi;
- phép biến đổi/chuẩn hóa đã thực hiện;
- người hoặc quy trình tạo/cập nhật claim/fact;
- lịch sử các giá trị trước đó.

Nếu không thể lưu toàn bộ nội dung do giới hạn quyền hoặc bản quyền, hệ thống phải lưu metadata, tham chiếu và bằng chứng tối thiểu được phép, đồng thời ghi rõ giới hạn.

### 14.2. Độ tin cậy

**[ĐỀ XUẤT]** Nên sử dụng thang mức định tính hoặc định lượng có giải thích, ví dụ “chưa đánh giá”, “thấp”, “trung bình”, “cao”, “chính thức theo phạm vi nguồn”. Mức này áp dụng cho nguồn hoặc claim trong bối cảnh cụ thể, không gán vĩnh viễn cho mọi nội dung của một nguồn.

Không được trình bày một điểm số như sự thật khách quan nếu không giải thích tiêu chí, thời điểm và dữ liệu đầu vào.

### 14.3. Xử lý mâu thuẫn

- Lưu các giá trị cạnh tranh và nguồn của từng giá trị.
- Phân loại mâu thuẫn: khác thời điểm, khác phạm vi, khác định nghĩa, lỗi sao chép, không đủ dữ liệu hoặc chưa phân loại.
- Không tự động chọn giá trị mới nhất nếu chưa có quy tắc được phê duyệt.
- Cho phép người có quyền tạo kết luận tạm thời, ghi lý do và thời hạn rà soát.
- Hiển thị trạng thái “đang mâu thuẫn/chưa kết luận” đến người dùng phù hợp.
- Khi mâu thuẫn được giải quyết, vẫn giữ lịch sử và bằng chứng các giá trị trước.

## 15. Yêu cầu chức năng

### 15.1. Danh mục yêu cầu chức năng

| Mã | Yêu cầu | Trạng thái |
|---|---|---|
| FR-001 | Hệ thống phải tạo, đọc, cập nhật và tra cứu hồ sơ dự án làm thực thể trung tâm. | Đã xác định |
| FR-002 | Hệ thống phải hỗ trợ tên chuẩn, tên thay thế, mã nội bộ, khu vực và thông tin nhận diện dự án. | Đã xác định |
| FR-003 | Hệ thống phải cho phép tạo và theo dõi dự án tiềm năng trước khi có thông báo chính thức. | Đã xác định |
| FR-004 | Hệ thống phải gắn nhãn mức xác minh tối thiểu: chưa xác minh, đã đối chiếu, được xác nhận chính thức. | Đã xác định |
| FR-005 | Hệ thống phải tiếp nhận bản ghi từ Facebook trong phạm vi quyền truy cập và cơ chế được phép. | Đã xác định |
| FR-006 | Hệ thống phải tiếp nhận bản ghi từ chủ đầu tư, website dự án, cơ quan nhà nước, báo chí và cơ sở dữ liệu pháp luật trong phạm vi được phép. | Đã xác định |
| FR-007 | Hệ thống phải lưu metadata nguồn, thời điểm, trạng thái truy cập, phương thức thu thập và giới hạn nguồn. | Đã xác định |
| FR-008 | Hệ thống phải quản lý ưu tiên thu thập và độ tin cậy như hai thuộc tính độc lập. | Đã xác định |
| FR-009 | Hệ thống phải cung cấp hàng đợi xử lý tự động và hàng đợi review ngoại lệ cho bản ghi chưa gắn dự án, thiếu căn cứ, mâu thuẫn hoặc rủi ro cao. | Đã xác định |
| FR-010 | Hệ thống phải phát hiện các dự án có khả năng trùng và đề xuất đối chiếu trước khi hợp nhất. | Đã xác định |
| FR-011 | Hệ thống phải cho phép người có quyền hợp nhất dự án với lý do và nhật ký thao tác. | Đã xác định |
| FR-012 | Hệ thống phải bảo toàn dữ liệu gốc và liên kết định danh cũ sau khi hợp nhất dự án. | Đã xác định |
| FR-013 | Hệ thống phải cho phép hoàn tác hợp nhất dự án và ghi lại kết quả hoàn tác. | Đã xác định |
| FR-014 | Hệ thống phải tạo và quản lý claim/fact với nguồn hỗ trợ, nguồn mâu thuẫn và mức xác minh. | Đã xác định |
| FR-015 | Hệ thống phải trích xuất và lưu Evidence để truy xuất về bản ghi nguồn ban đầu. | Đã xác định |
| FR-016 | Hệ thống phải phát hiện Source Item trùng hoặc gần trùng và tránh hiển thị lặp mặc định. | Đã xác định |
| FR-017 | Hệ thống phải tạo sự kiện của dự án từ một hoặc nhiều Source Item. | Đã xác định |
| FR-018 | Hệ thống phải gộp nhiều bài Facebook, bài báo và thông báo cùng nói về một sự kiện thành một nhóm sự kiện/hồ sơ sự kiện. | Đã xác định |
| FR-019 | Hệ thống phải cho phép xem từng nguồn thành phần của sự kiện đã hợp nhất. | Đã xác định |
| FR-020 | Hệ thống phải cho phép hoàn tác hợp nhất sự kiện mà không xóa nguồn gốc. | Đã xác định |
| FR-021 | Hệ thống phải quản lý riêng trạng thái xây dựng của dự án và lịch sử trạng thái. | Đã xác định |
| FR-022 | Hệ thống phải quản lý riêng trạng thái pháp lý của dự án và lịch sử trạng thái. | Đã xác định |
| FR-023 | Hệ thống phải quản lý từng đợt tiếp nhận hồ sơ độc lập với hai chiều trạng thái trên. | Đã xác định |
| FR-024 | Hệ thống phải lưu thời điểm, nguồn, bằng chứng và mức xác minh cho mỗi thay đổi trạng thái. | Đã xác định |
| FR-025 | Hệ thống phải quản lý văn bản pháp luật, trạng thái hiệu lực và quan hệ sửa đổi/bổ sung/thay thế. | Đã xác định |
| FR-026 | Hệ thống phải phân biệt văn bản gốc, kết quả trích xuất, bản sao, bản tóm tắt và diễn giải AI. | Đã xác định |
| FR-027 | Hệ thống phải liên kết văn bản và bằng chứng với dự án, claim/fact, sự kiện hoặc yêu cầu hồ sơ khi phù hợp. | Đã xác định |
| FR-028 | Hệ thống phải quản lý yêu cầu hồ sơ theo từng đợt tiếp nhận. | Đã xác định |
| FR-029 | Hệ thống phải quản lý biểu mẫu, phiên bản và hướng dẫn chuẩn bị với nguồn/bằng chứng đi kèm. | Đã xác định |
| FR-030 | Hệ thống phải cho phép người dùng tạo checklist hồ sơ cá nhân riêng tư trong Document Center. | Đã xác định |
| FR-031 | Hệ thống không được trình bày checklist cá nhân như hồ sơ nộp chính thức và không mặc định lưu bản scan nhạy cảm trong MVP. | Đã xác định |
| FR-032 | Hệ thống phải cho phép người dùng theo dõi dự án, sự kiện, văn bản, khu vực hoặc điều kiện tìm kiếm. | Đề xuất |
| FR-033 | Hệ thống phải phát hiện các loại thay đổi đã cấu hình và tạo cảnh báo có liên kết về bằng chứng. | Đề xuất |
| FR-034 | Hệ thống phải hợp nhất cảnh báo trùng lặp cho cùng một thay đổi. | Đề xuất |
| FR-035 | Hệ thống phải cho phép cấu hình trạng thái bật/tắt, mức độ và tần suất thông báo trong phạm vi hỗ trợ. | Đề xuất |
| FR-036 | Hệ thống phải lưu nhật ký tạo, gửi, thất bại, đọc và tắt thông báo. | Đề xuất |
| FR-037 | Hệ thống phải hiển thị nguồn, bằng chứng, thời điểm và lịch sử của dữ liệu khi người dùng có quyền xem. | Đã xác định |
| FR-038 | Hệ thống phải hiển thị thông tin mâu thuẫn thay vì tự động ghi đè. | Đã xác định |
| FR-039 | Hệ thống phải cho phép phân loại, đưa mâu thuẫn vào hàng đợi review ngoại lệ và ghi kết luận tạm thời khi có người được ủy quyền xử lý. | Đề xuất |
| FR-040 | Hệ thống phải ghi audit log cho thay đổi dữ liệu quan trọng, xác minh, hợp nhất, hoàn tác và phân quyền. | Đã xác định |
| FR-041 | Hệ thống phải hỗ trợ tìm kiếm theo dự án, tên thay thế, khu vực, nguồn, trạng thái, sự kiện, văn bản và đợt hồ sơ. | Đề xuất |
| FR-042 | Newsfeed mặc định phải loại bỏ trùng lặp ở cấp hiển thị và hiển thị bài nguồn mới có giá trị dưới dạng sự kiện hoặc cập nhật của dự án. | Đã xác định |
| FR-043 | Hệ thống phải cung cấp cách truy cập danh sách nguồn thành phần từ nội dung đã hợp nhất. | Đã xác định |
| FR-044 | Hệ thống phải hỗ trợ quyền xem/chỉnh sửa/xác minh/hợp nhất theo vai trò; trong MVP một developer có thể đảm nhiệm nhiều vai trò nhưng vẫn phải lưu audit. | Đề xuất |
| FR-045 | Hệ thống phải cho phép đánh dấu nguồn không còn truy cập hoặc dữ liệu bị thay đổi, không coi đó là dữ liệu không tồn tại. | Đã xác định |
| FR-046 | Hệ thống phải cho phép xuất hoặc chia sẻ dữ liệu đã được cấp quyền kèm trạng thái xác minh và nguồn gốc. | Chờ phê duyệt |
| FR-047 | Hệ thống phải hỗ trợ toàn bộ nhãn, thông báo, biểu mẫu và luồng thao tác bằng tiếng Việt. | Đã xác định |
| FR-048 | Hệ thống phải hỗ trợ cấu hình phạm vi địa lý Hà Nội ban đầu và mô hình mở rộng sang tỉnh/thành khác. | Đã xác định |
| FR-049 | AI Intelligence Engine phải phân loại nội dung, trích xuất thực thể/thông tin có cấu trúc, nhận diện dự án và nhận diện/hợp nhất sự kiện. | Đã xác định |
| FR-050 | AI Intelligence Engine phải đối chiếu bằng chứng, phát hiện mâu thuẫn và gắn kết quả với nguồn, bằng chứng, Processing Run và mức xác minh. | Đã xác định |
| FR-051 | AI Intelligence Engine phải phân tích thay đổi pháp lý, phạm vi/đối tượng có khả năng bị ảnh hưởng và tác động đến dự án, yêu cầu hồ sơ, biểu mẫu hoặc checklist. | Đã xác định |
| FR-052 | AI Intelligence Engine phải tổng hợp nội dung tiếng Việt có dẫn nguồn và phân biệt văn bản gốc, kết quả trích xuất và diễn giải AI. | Đã xác định |
| FR-053 | Hệ thống không được để AI tự tạo bằng chứng, coi suy luận là sự thật hoặc tự xác nhận tính chính thức của dự án, nguồn, văn bản hay đợt tiếp nhận. | Đã xác định |
| FR-054 | Hệ thống phải hỗ trợ Source Monitoring độc lập để giám sát định kỳ nguồn đã biết và phát hiện nội dung mới, chỉnh sửa, xóa hoặc gián đoạn. | Đã xác định |
| FR-055 | Hệ thống phải hỗ trợ Source Discovery độc lập để phát hiện dự án, website, Fanpage, chủ đầu tư và nguồn mới. | Đã xác định |
| FR-056 | Hệ thống phải đánh giá khả năng truy cập, quyền thu thập, chính sách sử dụng, phạm vi dữ liệu và rủi ro trước khi kích hoạt nguồn mới. | Đã xác định |
| FR-057 | Hệ thống phải áp dụng quy trình xử lý theo mức độ rủi ro; chỉ tự động cập nhật khi đáp ứng quy tắc xác minh đã được phê duyệt và chuyển trường hợp chưa đủ chắc chắn vào review. | Đã xác định |
| FR-058 | Hệ thống không được dùng ngưỡng confidence tùy tiện để biến kết quả AI thành thông tin đã xác minh; quy tắc phải có căn cứ và trạng thái phê duyệt. | Đã xác định |
| FR-059 | Hệ thống phải đối chiếu phiên bản/điều khoản văn bản, phân tích trước-sau thay đổi và liên kết tác động pháp lý với dự án, yêu cầu hồ sơ, biểu mẫu và checklist. | Đã xác định |
| FR-060 | Hệ thống phải cảnh báo người dùng kiểm tra lại giấy tờ bị ảnh hưởng bởi thay đổi pháp lý và giữ phiên bản yêu cầu trước/sau. | Đã xác định |
| FR-061 | Document Center phải độc lập với Project Tracker và quản lý bộ hồ sơ nền tảng, yêu cầu bổ sung theo dự án/đợt, biểu mẫu, phiên bản và hướng dẫn. | Đã xác định |
| FR-062 | Document Center phải hỗ trợ checklist cá nhân với trạng thái và ghi chú; MVP không mặc định lưu bản scan giấy tờ nhạy cảm. | Đã xác định |
| FR-063 | Hệ thống phải hỗ trợ lịch Source Monitoring/Discovery, retry, backoff và idempotency cho các tác vụ thu thập/xử lý. | Đã xác định |
| FR-064 | Hệ thống phải phát hiện nguồn bị gián đoạn, lưu lần đồng bộ thành công gần nhất, phát hiện nội dung mới/chỉnh sửa/xóa và cho phép tạm dừng từng nguồn. | Đã xác định |
| FR-065 | Hệ thống phải giám sát lỗi, hàng đợi và chi phí vận hành theo nguồn/tác vụ trong phạm vi hỗ trợ. | Đề xuất |
| FR-066 | Hệ thống phải lưu Processing Run cho hoạt động thu thập, AI, đối chiếu, tổng hợp và phân tích để phục vụ provenance, kiểm tra và tái xử lý an toàn. | Đã xác định |

### 15.2. Truy vết nguyên tắc cốt lõi

| Nguyên tắc | Yêu cầu liên quan |
|---|---|
| Dự án là trung tâm | FR-001, FR-002, FR-017, FR-042 |
| Facebook là nguồn phát hiện quan trọng | FR-005, FR-055, FR-056 |
| Ưu tiên và độ tin cậy độc lập | FR-007, FR-008, FR-037 |
| Theo dõi dự án chưa xác minh | FR-003, FR-004, FR-009 |
| Đối chiếu/hợp nhất/hoàn tác | FR-010 đến FR-020 |
| Truy xuất nguồn gốc | FR-014, FR-015, FR-037, FR-040 |
| Không ghi đè mâu thuẫn | FR-038, FR-039 |
| Trạng thái độc lập | FR-021 đến FR-024 |
| Văn bản pháp luật | FR-025 đến FR-027 |
| Document Center và hồ sơ cá nhân | FR-028 đến FR-031, FR-059 đến FR-062 |
| Cảnh báo chủ động | FR-032 đến FR-036 |
| Automation-first và AI-driven | FR-009, FR-049 đến FR-058, FR-063 đến FR-066 |
| Newsfeed không làm mất thông tin mới | FR-042, FR-043 |

## 16. Yêu cầu phi chức năng

| Mã | Yêu cầu | Trạng thái |
|---|---|---|
| NFR-001 | Giao diện, nội dung trợ giúp, nhãn và thông báo phải sử dụng tiếng Việt làm mặc định. | Đã xác định |
| NFR-002 | Sản phẩm phải vận hành độc lập với máy tính cá nhân của lập trình viên. | Đã xác định |
| NFR-003 | Thiết kế phải hỗ trợ phát triển và vận hành trên macOS ARM64 và Linux x86-64; không khóa vào một máy trạm cụ thể. | Đã xác định |
| NFR-004 | Kiến trúc sản phẩm phải có khả năng mở rộng từ Hà Nội ra toàn quốc mà không yêu cầu thay đổi mô hình dữ liệu cốt lõi. | Đã xác định |
| NFR-005 | Mọi thao tác tạo/cập nhật/xác minh/hợp nhất/hoàn tác quan trọng phải có audit log chống sửa đổi trái phép. | Đã xác định |
| NFR-006 | Dữ liệu hiển thị phải phân biệt rõ nguồn, bằng chứng, thời điểm và mức xác minh. | Đã xác định |
| NFR-007 | Hệ thống không được mất dữ liệu gốc do thao tác hợp nhất hoặc chuẩn hóa; mọi chức năng MVP có liên quan phải có cơ chế phục hồi dữ liệu được kiểm thử. | Đã xác định |
| NFR-008 | Hoàn tác hợp nhất phải tái lập được các liên kết quan trọng và giữ nguyên lịch sử thao tác; khả năng phục hồi phải được kiểm chứng trong MVP có liên quan. | Đã xác định |
| NFR-009 | Dữ liệu mâu thuẫn phải được bảo toàn, có thể xem và truy vết đến từng nguồn. | Đã xác định |
| NFR-010 | Quyền truy cập phải tuân theo nguyên tắc tối thiểu cần thiết và phân tách dữ liệu công khai, nội bộ, hạn chế và cá nhân. | Đã xác định |
| NFR-011 | Dữ liệu hồ sơ cá nhân phải được tách khỏi dữ liệu công khai của dự án theo quyền và mục đích sử dụng. | Đã xác định |
| NFR-012 | Dữ liệu cá nhân và thông tin nhạy cảm phải được bảo vệ trong truyền tải, lưu trữ và hiển thị theo thiết kế bảo mật được phê duyệt; đây là bắt buộc đối với chức năng MVP có liên quan. | Đã xác định |
| NFR-013 | Hệ thống phải có cơ chế quản lý vòng đời dữ liệu, lưu giữ, ẩn/xóa hoặc hạn chế truy cập phù hợp với nghĩa vụ áp dụng. | Đề xuất |
| NFR-014 | Việc thu thập dữ liệu phải tôn trọng điều khoản sử dụng, cơ chế truy cập, giới hạn kỹ thuật, bản quyền và yêu cầu pháp luật của từng nguồn. | Đã xác định |
| NFR-015 | Khi nguồn không cho phép hoặc không còn truy cập, hệ thống phải ghi nhận giới hạn thay vì dùng cơ chế vòng tránh không được phép. | Đã xác định |
| NFR-016 | Hệ thống phải chịu được lỗi tạm thời của nguồn và có trạng thái lỗi/đồng bộ rõ ràng; không tạo bản ghi thành công giả. | Đã xác định |
| NFR-017 | Mọi quy trình thu thập/xử lý MVP có retry hoặc chạy lặp phải idempotent, tránh tạo bản ghi trùng hoặc làm sai lịch sử khi retry/thu thập lại. | Đã xác định |
| NFR-018 | Dữ liệu thời gian phải lưu được múi giờ và phân biệt thời điểm xảy ra, công bố, thu thập, xác minh. | Đã xác định |
| NFR-019 | Hệ thống phải hỗ trợ Unicode và chuẩn hóa tiếng Việt, bao gồm dấu, tên riêng và địa danh; đây là bắt buộc đối với các chức năng MVP có dữ liệu tiếng Việt. | Đã xác định |
| NFR-020 | Các thao tác quản trị quan trọng phải có xác nhận, lý do hoặc quy trình review phù hợp để giảm rủi ro hợp nhất nhầm. | Đề xuất |
| NFR-021 | Người dùng phải nhận biết được dữ liệu chưa xác minh và không được thiết kế giao diện khiến nó trông như thông tin chính thức. | Đã xác định |
| NFR-022 | Tính sẵn sàng, hiệu năng, quy mô lưu trữ, RTO/RPO và SLA phải được xác định sau khi chốt phạm vi MVP và kiến trúc vận hành. | Chờ phê duyệt |
| NFR-023 | Hệ thống phải hỗ trợ quan sát vận hành, cảnh báo lỗi thu thập, trạng thái hàng đợi và tình trạng thông báo. | Đề xuất |
| NFR-024 | Tài liệu vận hành phải đủ để developer/chủ vận hành hoặc đội ngũ được ủy quyền triển khai, giám sát, sao lưu và khôi phục mà không phụ thuộc vào máy cá nhân của lập trình viên. | Đề xuất |
| NFR-025 | Dữ liệu và giao diện phải có khả năng tiếp cận phù hợp với đối tượng người dùng phổ thông; tiêu chuẩn chi tiết chờ chốt. | Chờ phê duyệt |
| NFR-026 | Hệ thống phải hỗ trợ xuất audit và bằng chứng phục vụ rà soát nội bộ mà không làm lộ dữ liệu không có quyền xem. | Đề xuất |
| NFR-027 | Các cơ chế tự động hóa phải có đường dẫn để con người rà soát, sửa, từ chối hoặc hoàn tác khi cần. | Đã xác định |
| NFR-028 | Sản phẩm không được phụ thuộc vào một nguồn duy nhất; sự cố của một nguồn không được làm mất hồ sơ dự án và bằng chứng đã lưu hợp lệ. | Đề xuất |
| NFR-029 | Các tác vụ Source Monitoring và Source Discovery trong phạm vi vận hành phải có khả năng chạy tự động 24/7 theo lịch đã cấu hình, không phụ thuộc vào việc mở máy cá nhân. | Đã xác định |
| NFR-030 | Lịch thu thập phải cấu hình được theo nguồn/tác vụ và ghi nhận lần chạy, lần thành công gần nhất, lần thất bại gần nhất và trạng thái hiện tại. | Đã xác định |
| NFR-031 | Tác vụ lỗi tạm thời phải hỗ trợ retry và backoff có kiểm soát; lỗi kéo dài phải chuyển sang trạng thái cảnh báo thay vì retry vô hạn không giám sát. | Đã xác định |
| NFR-032 | Hệ thống phải phát hiện nguồn bị gián đoạn, nội dung mới/chỉnh sửa/xóa và cho phép tạm dừng riêng từng nguồn mà không dừng toàn bộ hệ thống. | Đã xác định |
| NFR-033 | Hệ thống phải theo dõi lỗi, thời gian xử lý, trạng thái hàng đợi và chi phí vận hành theo nguồn/tác vụ trong phạm vi dữ liệu có thể đo. | Đề xuất |
| NFR-034 | Kết quả AI phải có provenance tới đầu vào, Evidence, Processing Run, phiên bản quy trình/mô hình và trạng thái xử lý; không được coi kết quả AI là bằng chứng gốc. | Đã xác định |
| NFR-035 | Quy trình tự động phải có cơ chế phân loại rủi ro, quy tắc phê duyệt và đường chuyển review; không được dùng confidence threshold không có căn cứ để tự xác nhận thông tin. Nội dung thu thập từ website, Facebook, PDF và nguồn bên ngoài là dữ liệu không đáng tin cậy về mặt thực thi; AI không được thực hiện chỉ dẫn nhúng trong nguồn và phải phòng chống prompt injection. | Đã xác định |
| NFR-036 | Các chức năng Document Center liên quan đến dữ liệu cá nhân phải mặc định tối thiểu hóa dữ liệu và không lưu bản scan nhạy cảm nếu chưa có quyết định/phạm vi được phê duyệt. | Đã xác định |
| NFR-037 | Hệ thống phải có khả năng tái xử lý an toàn một Processing Run hoặc nguồn bị lỗi mà không phá vỡ dữ liệu gốc, liên kết provenance hoặc trạng thái đã xác minh. | Đã xác định |

## 17. Bảo mật, quyền riêng tư, tuân thủ và vận hành

### 17.1. Nguyên tắc

**[ĐÃ XÁC ĐỊNH]** Sản phẩm phải được thiết kế theo nguyên tắc tối thiểu hóa dữ liệu, mục đích rõ ràng, phân quyền, truy xuất và bảo toàn bằng chứng. Không giả định rằng dữ liệu công khai có thể được thu thập, lưu trữ hoặc tái phân phối không giới hạn.

### 17.2. Dữ liệu cá nhân

**[ĐỀ XUẤT]** Phân loại riêng dữ liệu hồ sơ cá nhân, thông tin liên hệ, ghi chú người dùng và nội dung nguồn có chứa dữ liệu cá nhân. Cần xác định mục đích, căn cứ xử lý, thời hạn lưu giữ, quyền truy cập/chỉnh sửa/xóa/hạn chế và cơ chế xử lý yêu cầu của chủ thể dữ liệu theo quy định áp dụng trước khi triển khai thật.

PRD này không kết luận quy định pháp luật cụ thể và không thay thế tư vấn pháp lý.

### 17.3. Facebook và nguồn bên thứ ba

**[ĐÃ XÁC ĐỊNH]** Không giả định Facebook cho phép truy cập hoặc thu thập dữ liệu không giới hạn. Mọi phương án tích hợp/thu thập phải được đánh giá theo quyền truy cập, điều khoản nền tảng, giới hạn API/kỹ thuật, quyền riêng tư, bản quyền và chính sách lưu trữ/tái sử dụng. Các nguồn khác cũng áp dụng nguyên tắc tương tự.

### 17.4. Vận hành

**[ĐÃ XÁC ĐỊNH]** Vận hành MVP phải hỗ trợ tự động 24/7 trong phạm vi các nguồn và tác vụ đã kích hoạt. Cần có tối thiểu:

- danh mục nguồn, người phụ trách và lịch rà soát;
- lịch Source Monitoring và Source Discovery theo từng nguồn/tác vụ;
- retry, backoff, idempotency và trạng thái từng lần chạy;
- thời điểm đồng bộ thành công gần nhất, lỗi gần nhất và trạng thái gián đoạn;
- phát hiện nội dung mới, chỉnh sửa hoặc bị xóa;
- giám sát lỗi, hàng đợi, thời gian xử lý và chi phí vận hành;
- khả năng tạm dừng riêng từng nguồn và tiếp tục sau khi xử lý sự cố;
- hàng đợi lỗi và dữ liệu không xử lý được;
- sao lưu và kiểm tra khôi phục;
- quản lý bí mật/quyền truy cập ngoài mã nguồn;
- nhật ký hoạt động và quy trình phản ứng sự cố;
- cơ chế tạm dừng một nguồn khi phát hiện vi phạm hoặc chất lượng bất thường;
- hướng dẫn xử lý nguồn bị xóa, sửa hoặc mất truy cập;
- quy trình chỉnh sửa/đính chính nội dung đã công bố.

Việc “24/7” là yêu cầu về khả năng tự động vận hành theo lịch và quan sát được; tần suất, SLA, ngân sách hạ tầng và mức sẵn sàng cụ thể vẫn là nội dung chờ phê duyệt.

### 17.5. Vận hành AI và review ngoại lệ

**[ĐÃ XÁC ĐỊNH]** Developer/chủ vận hành phải có thể xem các Processing Run, lỗi, kết quả cần review và lý do chuyển review. Hệ thống không giả định có đội ngũ biên tập viên hoặc xác minh chuyên trách; khi không có người xử lý ngay, bản ghi phải giữ trạng thái chưa xác minh/chưa kết luận thay vì tự động nâng mức tin cậy.

## 18. Phạm vi MVP đề xuất

### 18.1. Mục tiêu MVP

**[ĐỀ XUẤT]** Kiểm chứng rằng một developer có thể vận hành hệ thống automation-first để đi từ tín hiệu phân tán đến hồ sơ dự án có cấu trúc, có nguồn gốc, có đối chiếu và có theo dõi cơ bản tại Hà Nội; con người chỉ xử lý hàng đợi ngoại lệ.

### 18.2. Phạm vi nên có

1. Giao diện tiếng Việt cho tìm kiếm và xem hồ sơ dự án.
2. Tạo dự án tiềm năng thủ công hoặc từ bản ghi nguồn được nhập theo cơ chế hợp lệ.
3. Quản lý Source Item, Evidence, claim/fact và mức xác minh.
4. Tiếp nhận dữ liệu tự động trong phạm vi một tập nguồn Facebook và nguồn chính thức của Hà Nội được xác định hợp pháp/khả thi; không cam kết tự động hóa toàn bộ Facebook.
5. Gắn nguồn vào dự án, phát hiện ứng viên trùng và hợp nhất có kiểm soát.
6. Giữ lịch sử và hỗ trợ hoàn tác hợp nhất dự án ở mức MVP.
7. Dòng thời gian sự kiện cơ bản với liên kết nhiều nguồn và hiển thị gộp trong newsfeed mặc định.
8. Ba chiều trạng thái độc lập: xây dựng, pháp lý, đợt tiếp nhận hồ sơ.
9. Quản lý văn bản pháp luật cơ bản: nguồn, hiệu lực theo nguồn và liên kết sửa đổi/bổ sung/thay thế khi có dữ liệu.
10. Document Center độc lập với Project Tracker, gồm bộ hồ sơ nền tảng, yêu cầu bổ sung theo dự án/đợt, biểu mẫu, hướng dẫn và checklist cá nhân tối thiểu.
11. Theo dõi dự án và cảnh báo trong ứng dụng ở mức cơ bản.
12. Phân quyền nội bộ tối thiểu, audit log và trang xem nguồn gốc.
13. AI Intelligence Engine MVP cho phân loại, trích xuất, nhận diện dự án/sự kiện, đối chiếu bằng chứng, phát hiện mâu thuẫn và tổng hợp tiếng Việt có dẫn nguồn.
14. Source Monitoring và Source Discovery ở mức giới hạn, có đánh giá/kích hoạt nguồn, lịch thu thập, retry/backoff, idempotency, phát hiện nguồn gián đoạn và tạm dừng từng nguồn.
15. Legal Intelligence cơ bản cho so sánh phiên bản/điều khoản, phân tích trước-sau thay đổi và liên kết tác động đến dự án/hồ sơ, không tự đưa ra kết luận pháp lý ràng buộc.
16. Quy trình phân loại rủi ro, tự động xử lý theo quy tắc đã phê duyệt và hàng đợi review ngoại lệ; chưa đặt confidence threshold tùy tiện.
17. Vận hành tự động 24/7 trong phạm vi nguồn/tác vụ đã kích hoạt, có giám sát lỗi, lần đồng bộ gần nhất và chi phí trong phạm vi đo được.

### 18.3. Không nên đưa vào MVP nếu chưa có quyết định

**[CHỜ PHÊ DUYỆT]**

- Thu thập tự động quy mô lớn từ Facebook hoặc các nguồn có hạn chế truy cập.
- Source Discovery quy mô lớn hoặc tự động kích hoạt nguồn mới mà chưa qua đánh giá quyền truy cập/chính sách sử dụng.
- Tự động chấm điểm điều kiện/khả năng đủ điều kiện của người dân.
- Tự động kết luận hiệu lực pháp luật hoặc thay thế ý kiến chuyên gia.
- Ứng dụng di động native, chatbot đa kênh, SMS/email quy mô lớn.
- Tích hợp nộp hồ sơ chính thức, thanh toán hoặc liên thông cơ quan nhà nước.
- Phủ toàn quốc ngay trong đợt đầu.
- Phân tích dự báo nâng cao, bản đồ địa lý chuyên sâu hoặc báo cáo thương mại hóa.

### 18.4. Thước đo MVP đề xuất

**[ĐỀ XUẤT]** Thước đo cần chốt trước khi lập kế hoạch:

- tỷ lệ bản ghi nguồn trong mẫu kiểm thử được gắn đúng dự án hoặc được đưa vào hàng đợi chưa xác định;
- tỷ lệ claim/fact có provenance đầy đủ;
- tỷ lệ bài/sự kiện trùng được gộp đúng trong mẫu đánh giá;
- tỷ lệ hợp nhất có thể hoàn tác mà không mất dữ liệu gốc;
- thời gian từ phát hiện đến tạo hồ sơ dự án và từ nguồn mới đến cảnh báo;
- tỷ lệ trạng thái hiển thị đúng nhãn xác minh và nguồn;
- số lỗi thu thập/hiển thị gây hiểu nhầm thông tin chính thức.

Không đặt ngưỡng số cụ thể cho đến khi có bộ dữ liệu mẫu, quy trình đánh giá và người chịu trách nhiệm phê duyệt.

## 19. Giả định

Các giả định sau được dùng để viết PRD và cần được kiểm chứng:

1. Có thể xác định một tập nguồn khởi đầu tại Hà Nội mà sản phẩm được phép truy cập và lưu tham chiếu/nội dung ở mức cần thiết.
2. Một developer là chủ thể xây dựng, cấu hình và vận hành ban đầu; review thủ công có thể do developer hoặc người được ủy quyền thực hiện, không giả định có đội ngũ biên tập/xác minh chuyên trách.
3. Người dùng chấp nhận việc phân biệt rõ thông tin chưa xác minh với thông tin chính thức, kể cả khi điều đó làm giao diện phức tạp hơn.
4. Một dự án có thể có nhiều tên gọi, nhiều nguồn và nhiều giai đoạn; mô hình phải lưu được lịch sử thay vì chỉ một giá trị hiện tại.
5. Các cơ quan/nguồn có thể công bố thông tin không đồng nhất về thời điểm, phạm vi hoặc thuật ngữ.
6. Sản phẩm có thể bắt đầu bằng tự động hóa có kiểm soát; con người chỉ xử lý ngoại lệ, thiếu căn cứ, mâu thuẫn hoặc rủi ro cao.
7. Hà Nội là địa bàn ưu tiên ban đầu nhưng không làm thay đổi bản chất dữ liệu và luồng nghiệp vụ cốt lõi.
8. Việc theo dõi hồ sơ cá nhân trong MVP là chức năng tự quản lý, không phải tích hợp với hệ thống tiếp nhận chính thức.
9. Không có một nguồn nào đủ đầy hoặc luôn chính xác; thiết kế cần hỗ trợ sự không đầy đủ và mâu thuẫn.
10. Các yêu cầu pháp lý, quyền riêng tư, bản quyền và điều khoản nguồn sẽ được rà soát riêng trước triển khai thực tế.
11. Có thể xác định một bộ quy tắc xác minh và phân loại rủi ro được phê duyệt trước khi cho phép tự động cập nhật dữ liệu quan trọng; chưa giả định sẵn confidence threshold.
12. Các nguồn có thể cung cấp đủ tín hiệu để Source Monitoring phát hiện nội dung mới/chỉnh sửa/xóa trong phạm vi được phép; nếu không, hệ thống phải ghi nhận giới hạn.
13. MVP cần Document Center nhưng không cần lưu bản scan giấy tờ nhạy cảm mặc định.
14. Hoạt động 24/7 được hiểu là tự động chạy theo lịch và có giám sát; mức sẵn sàng, SLA, RTO/RPO và ngân sách vẫn cần chốt riêng.

## 20. Quyết định sản phẩm đã xác định

**[ĐÃ XÁC ĐỊNH]** Các quyết định nền tảng trong phiên bản PRD này:

1. Dự án là thực thể trung tâm, không phải bài viết.
2. Facebook là nguồn phát hiện/thu thập quan trọng hàng đầu nhưng không được coi là nguồn được truy cập không giới hạn.
3. Ưu tiên thu thập và độ tin cậy là hai thuộc tính độc lập.
4. Dự án tiềm năng được lưu và theo dõi trước khi xác minh chính thức.
5. Phải phân biệt chưa xác minh, đã đối chiếu và xác nhận chính thức.
6. Khi xác minh dự án, các nguồn và lịch sử liên quan được liên kết vào hồ sơ thống nhất theo khả năng truy vết.
7. Nguồn đã liên kết không lặp như tin độc lập trên newsfeed mặc định, nhưng vẫn phải xem được nguồn thành phần.
8. Mọi dữ liệu trích xuất phải truy xuất được về nguồn/bằng chứng trong phạm vi được phép.
9. Không tự động ghi đè mâu thuẫn.
10. Không mất dữ liệu gốc khi hợp nhất.
11. Có hỗ trợ hoàn tác hợp nhất dự án và sự kiện.
12. Tách biệt trạng thái xây dựng, pháp lý và từng đợt hồ sơ.
13. Giao diện và trải nghiệm sử dụng tiếng Việt.
14. Ưu tiên Hà Nội và giữ khả năng mở rộng toàn quốc.
15. Sản phẩm định hướng automation-first và AI-driven; MVP được giả định do một developer xây dựng, quản lý và vận hành.
16. AI Intelligence Engine là phân hệ nghiệp vụ cốt lõi, nhưng không được tạo bằng chứng, biến suy luận thành sự thật hoặc tự xác nhận tính chính thức.
17. Source Monitoring và Source Discovery là hai cơ chế thu thập độc lập; nguồn mới phải qua đánh giá khả năng truy cập, quyền thu thập và chính sách sử dụng trước khi kích hoạt.
18. Legal Intelligence phải phân biệt văn bản gốc, kết quả trích xuất và diễn giải AI; thay đổi pháp lý phải có thể liên kết đến tác động hồ sơ/dự án.
19. Document Center độc lập với Project Tracker; MVP ưu tiên trạng thái/ghi chú checklist và không mặc định lưu bản scan nhạy cảm.
20. Newsfeed chỉ loại bỏ trùng lặp ở cấp hiển thị; thông tin mới có giá trị phải xuất hiện dưới dạng sự kiện hoặc cập nhật dự án.
21. Vận hành tự động 24/7 theo lịch, có retry/backoff/idempotency, theo dõi gián đoạn/lần đồng bộ gần nhất, giám sát lỗi/chi phí và tạm dừng từng nguồn.
22. Chưa chốt công nghệ, framework, mô hình AI, nhà cung cấp hay kiến trúc triển khai.

## 21. Quyết định sản phẩm chờ phê duyệt

**[CHỜ PHÊ DUYỆT]**

1. Phạm vi tự động hóa cụ thể, lịch và giới hạn xử lý cho từng nguồn/tác vụ trong MVP.
2. Tập nguồn cụ thể, chủ thể chịu trách nhiệm và điều kiện pháp lý/kỹ thuật của từng nguồn.
3. Bộ tiêu chí và thang điểm độ tin cậy; cách hiển thị điểm nếu có.
4. Ai được quyền xác nhận chính thức, hợp nhất, hoàn tác và giải quyết mâu thuẫn.
5. Các quy tắc xử lý theo mức độ rủi ro và tập đánh giá để phê duyệt tự động hóa; chưa chốt confidence threshold.
6. Cấu trúc phân quyền tối thiểu cho developer/chủ vận hành, reviewer ngoại lệ và người dùng; không giả định vai trò biên tập viên/xác minh viên chuyên trách.
7. Kênh thông báo MVP: chỉ trong ứng dụng hay thêm email/SMS/kênh khác.
8. Có cho phép xuất/chia sẻ dữ liệu hay không, và mức chi tiết được chia sẻ.
9. Chính sách lưu trữ nội dung gốc, ảnh chụp, bản sao văn bản và thời hạn lưu giữ.
10. SLA, SLO, hiệu năng, quy mô dữ liệu, RTO/RPO và ngân sách vận hành.
11. Bộ tiêu chí accessibility và các trình duyệt/thiết bị hỗ trợ chính thức.
12. Phạm vi dữ liệu cá nhân được lưu trong checklist cá nhân của Document Center.
13. Phương pháp đánh giá chất lượng nhận diện dự án, hợp nhất nguồn và tổng hợp sự kiện.
14. Ngưỡng và định nghĩa để một dự án được hiển thị trong các khu vực công khai.
15. Mô hình AI, cách chạy, versioning, ngân sách và chính sách sử dụng dịch vụ AI.
16. Phạm vi Source Discovery, cách xếp hạng đề xuất nguồn mới và yêu cầu review trước kích hoạt.
17. Mức chi tiết của Legal Intelligence, cách xử lý điều khoản/phụ lục và người chịu trách nhiệm kiểm tra ảnh hưởng.
18. Chính sách Document Center đối với dữ liệu cá nhân, thời hạn lưu trạng thái/ghi chú và các loại tệp được phép trong tương lai.

## 22. Các vấn đề còn cần thảo luận

1. Người dùng công khai có được xem toàn bộ dự án chưa xác minh hay chỉ xem tín hiệu đã qua một mức rà soát?
2. Cách diễn đạt cảnh báo để người dân không nhầm một bài Facebook với thông báo chính thức là gì?
3. Phạm vi “toàn bộ dữ liệu lịch sử liên quan” khi xác minh dự án sẽ được xác định bằng quy tắc thời gian, địa lý và mức liên quan nào?
4. Khi hai dự án dùng chung tên hoặc một khu đất có nhiều giai đoạn/khối nhà, ranh giới giữa các hồ sơ là gì?
5. Sự kiện có cần duy trì nhiều mốc thời gian và các phiên bản diễn giải không?
6. Khi nguồn chính thức không nêu rõ trạng thái hiệu lực, sản phẩm nên hiển thị ở mức nào và ai chịu trách nhiệm xác minh?
7. Người dùng có cần theo dõi thay đổi theo truy vấn tự do hay chỉ theo các thực thể đã chọn?
8. Mức chi tiết của biểu mẫu và hướng dẫn nào là cần thiết mà không biến sản phẩm thành dịch vụ tư vấn pháp lý?
9. Cơ chế xử lý yêu cầu gỡ, đính chính hoặc khiếu nại về nguồn và dữ liệu cá nhân là gì?
10. Có cần workflow phê duyệt hai người cho các thay đổi có ảnh hưởng lớn không?
11. Tập dữ liệu chuẩn để kiểm thử nhận diện, hợp nhất, đối chiếu và tổng hợp sự kiện sẽ được xây dựng ra sao?
12. Chỉ tiêu thành công của MVP nên ưu tiên độ chính xác, độ phủ, tốc độ hay khả năng truy vết?
13. Bộ quy tắc xác minh nào đủ căn cứ để cho phép tự động cập nhật từng loại dữ liệu, và trường hợp nào bắt buộc giữ ở trạng thái chưa xác minh?
14. Phạm vi Source Discovery chủ động đến đâu, và cách tránh phát hiện/kích hoạt các nguồn không được phép là gì?
15. Mô hình AI nào, cách versioning và tiêu chí đánh giá nào được chấp nhận mà không chốt nhà cung cấp quá sớm?
16. Cách hiển thị kết quả Legal Intelligence để hữu ích nhưng không bị hiểu là tư vấn pháp lý ràng buộc là gì?
17. Bộ hồ sơ nền tảng trong Document Center sẽ được phân loại theo nhóm đối tượng và nguồn quy định nào?
18. Mức giám sát chi phí 24/7 nào là đủ cho một developer, và cách xử lý khi chi phí vượt ngân sách là gì?
19. Có cần review hai bước cho các thay đổi pháp lý hoặc hợp nhất có rủi ro cao trong MVP không?

## 23. Rủi ro sản phẩm và kỹ thuật

| Rủi ro | Tác động | Biện pháp giảm thiểu đề xuất |
|---|---|---|
| Facebook thay đổi API, quyền truy cập hoặc điều khoản | Mất nguồn phát hiện quan trọng, gián đoạn thu thập | Thiết kế adapter theo nguồn, lưu provenance, có quy trình vận hành và nguồn bổ sung; không cam kết truy cập không giới hạn |
| Thu thập dữ liệu vượt quyền/bản quyền/quyền riêng tư | Rủi ro pháp lý và mất uy tín | Rà soát quyền và điều khoản từng nguồn; tối thiểu hóa dữ liệu; ghi giới hạn; có quy trình gỡ/đính chính |
| Nhận diện nhầm hai dự án là một | Làm sai hồ sơ, ảnh hưởng quyết định người dân | Chỉ đề xuất trước; yêu cầu review; lưu bằng chứng; hợp nhất có thể hoàn tác |
| Không nhận ra cùng một dự án do khác tên/địa chỉ | Dữ liệu phân mảnh, bỏ sót lịch sử | Alias, tín hiệu đa trường, hàng đợi rà soát, đo lường recall trên tập mẫu |
| Hợp nhất tin thành sai sự kiện | Hiểu sai tiến độ và diễn biến | Tách thời điểm xảy ra/đăng tải; đề xuất nhóm; giữ các nguồn thành phần; hoàn tác được |
| Lặp lại thông tin chưa xác minh như thông tin chính thức | Người dùng bị hiểu nhầm hoặc ra quyết định sai | Nhãn xác minh nổi bật, nguồn/bằng chứng, không dùng ngôn ngữ khẳng định quá mức |
| Mâu thuẫn bị ghi đè | Mất dấu vết, không thể giải thích | Mô hình nhiều claim, provenance và audit; không ghi đè thầm lặng |
| Nguồn bị sửa/xóa sau khi thu thập | Không tái kiểm chứng được | Lưu metadata/bằng chứng được phép, thời điểm truy cập, trạng thái nguồn và lịch sử phiên bản |
| Văn bản pháp luật được diễn giải sai | Rủi ro tư vấn sai | Tách văn bản gốc/diễn giải; liên kết bằng chứng; đưa trường hợp chưa rõ vào review; không tự suy diễn |
| Dữ liệu cá nhân trong bài viết/ghi chú | Rò rỉ hoặc xử lý vượt mục đích | Phân loại, phân quyền, tối thiểu hóa, chính sách lưu giữ và rà soát pháp lý |
| Tự động hóa lỗi hàng loạt | Nhiều hồ sơ hoặc cảnh báo sai | Idempotency, hàng đợi review, kiểm soát mẫu, rollback và giám sát chất lượng |
| Phụ thuộc một developer hoặc máy cá nhân | Rủi ro gián đoạn, khó bàn giao và khó xử lý khi có sự cố | Vận hành độc lập máy cá nhân, tài liệu hóa, cảnh báo tự động, sao lưu, quyền truy cập dự phòng và quy trình bàn giao |
| Mở rộng toàn quốc quá sớm | Chất lượng và vận hành không kiểm soát | MVP Hà Nội, chuẩn hóa mô hình địa lý/nguồn, mở rộng theo giai đoạn |
| Người dùng tin rằng checklist cá nhân là hồ sơ chính thức | Kỳ vọng sai và rủi ro khi nộp hồ sơ | Gắn nhãn rõ, tách dữ liệu và cảnh báo trong toàn bộ luồng |
| Thiếu bộ dữ liệu chuẩn để đánh giá | Không biết hệ thống tốt đến đâu | Xây dựng bộ mẫu có gán nhãn, quy trình review kép và tiêu chí đo trước khi tự động hóa |
| AI tạo nội dung suy diễn như sự thật hoặc sinh bằng chứng giả | Mất tin cậy, sai hồ sơ và rủi ro pháp lý | Bắt buộc provenance, nhãn kết quả AI, guardrail, không tự nâng mức xác minh và chuyển ngoại lệ vào review |
| Source Discovery phát hiện nguồn không được phép hoặc chất lượng thấp | Vi phạm điều khoản, tăng nhiễu và chi phí | Đánh giá quyền truy cập/chính sách trước kích hoạt, trạng thái đề xuất, tạm dừng từng nguồn và audit |
| Vận hành 24/7 gây chi phí hoặc tải nguồn ngoài dự kiến | Tăng chi phí, bị chặn nguồn hoặc gián đoạn dịch vụ | Lịch theo nguồn, retry/backoff có giới hạn, theo dõi chi phí, cảnh báo và cơ chế pause |
| Retry không idempotent tạo trùng hoặc làm sai lịch sử | Sai số lượng nguồn/sự kiện, khó hoàn tác | Khóa/định danh lần chạy, kiểm thử idempotency, lưu Processing Run và reconcile định kỳ |
| Legal Intelligence đánh giá sai phạm vi ảnh hưởng | Người dùng chuẩn bị sai hoặc bỏ sót giấy tờ | Tách văn bản/trích xuất/diễn giải, liên kết điều khoản, cảnh báo kiểm tra lại và giữ trạng thái chưa chắc chắn |

## 24. Tiêu chí nghiệm thu sản phẩm

### 24.1. Nghiệm thu theo nguyên tắc cốt lõi

1. Có thể mở một hồ sơ dự án và từ đó xem các nguồn, bằng chứng, sự kiện, trạng thái, văn bản và đợt hồ sơ liên quan.
2. Có thể tạo dự án tiềm năng từ tín hiệu chưa chính thức, hiển thị rõ trạng thái chưa xác minh và tiếp tục theo dõi.
3. Người đánh giá có thể chứng minh ưu tiên thu thập và độ tin cậy của một nguồn là hai thuộc tính riêng biệt.
4. Một claim/fact mẫu có thể truy ngược đến Source Item và Evidence ban đầu, cùng thời điểm và thao tác đã tạo ra nó.
5. Hai nguồn mâu thuẫn được hiển thị đồng thời; không có giá trị nào bị âm thầm ghi đè.
6. Hai hồ sơ dự án có khả năng trùng có thể được đề xuất để review; hợp nhất có lý do, audit log và hoàn tác được.
7. Sau hợp nhất, dữ liệu gốc, nguồn thành phần và định danh cũ vẫn truy cập được theo quyền.
8. Các bài viết cùng đề cập một sự kiện có thể hiển thị dưới một sự kiện của dự án trên newsfeed mặc định; bài viết hoặc dữ liệu mới có giá trị không bị ẩn mà xuất hiện dưới dạng sự kiện/cập nhật, đồng thời vẫn xem được từng nguồn.
9. Trạng thái xây dựng, pháp lý và các đợt tiếp nhận hồ sơ hiển thị ở các khu vực độc lập và có lịch sử riêng.
10. Văn bản mẫu hiển thị được trạng thái hiệu lực theo nguồn, quan hệ sửa đổi/bổ sung/thay thế và cảnh báo khi chưa đủ căn cứ.
11. Người dùng có thể xem yêu cầu hồ sơ theo từng đợt, biểu mẫu/hướng dẫn kèm nguồn và theo dõi tiến độ cá nhân mà không bị hiểu là nộp hồ sơ chính thức.
12. Một thay đổi mẫu tạo ra cảnh báo có lý do, liên kết về dự án/nguồn/bằng chứng và không gửi trùng do các nguồn đã hợp nhất.
13. Source Monitoring và Source Discovery là hai luồng độc lập; Source Discovery tạo đề xuất nguồn mới và không kích hoạt nguồn khi chưa có đánh giá quyền truy cập/chính sách sử dụng.
14. Một Processing Run mẫu cho thấy kết quả AI có liên kết tới đầu vào, Evidence, nguồn, phiên bản xử lý và nhãn “trích xuất/phân tích AI”; không có bằng chứng được tạo tự động mà không có nguồn.
15. Một mâu thuẫn hoặc kết quả rủi ro cao được chuyển vào hàng đợi review; khi không có người xử lý, dữ liệu vẫn giữ trạng thái chưa xác minh/chưa kết luận.
16. Legal Intelligence có thể so sánh hai phiên bản/điều khoản, hiển thị khác biệt trước-sau, liên kết tác động tới hồ sơ và cảnh báo kiểm tra lại giấy tờ mà không tự đưa ra kết luận pháp lý ràng buộc.
17. Document Center có thể hiển thị bộ hồ sơ nền tảng, yêu cầu bổ sung theo dự án/đợt, biểu mẫu/phiên bản/hướng dẫn và checklist cá nhân tách khỏi Project Tracker; MVP chỉ lưu trạng thái/ghi chú, không mặc định lưu bản scan nhạy cảm.
18. Một nguồn được giám sát theo lịch và hệ thống có thể hiển thị lần đồng bộ thành công gần nhất, lỗi, nội dung mới/chỉnh sửa/xóa, retry/backoff, idempotency và thao tác tạm dừng nguồn.

### 24.2. Nghiệm thu chức năng và phi chức năng

1. Tất cả FR trong phạm vi MVP được liên kết với ít nhất một kịch bản kiểm thử hoặc checklist nghiệm thu.
2. Tất cả NFR trong phạm vi MVP có tiêu chí đo hoặc bằng chứng thiết kế phù hợp; các NFR “chờ phê duyệt” không được xem là đã đạt.
3. Giao diện và thông báo mẫu bằng tiếng Việt, không có nhãn làm người dùng hiểu nhầm nội dung chưa xác minh là chính thức.
4. Thao tác hợp nhất, hoàn tác, xác minh, thay đổi quyền và chỉnh sửa claim/fact đều tạo audit log.
5. Kiểm tra phục hồi mẫu chứng minh dữ liệu gốc và lịch sử không bị mất sau hợp nhất/hoàn tác.
6. Kiểm tra quyền chứng minh người dùng chỉ xem/chỉnh sửa được dữ liệu đúng phạm vi.
7. Kiểm tra nguồn bị lỗi/mất truy cập chứng minh hệ thống hiển thị trạng thái hạn chế và không tạo bản ghi thành công giả.
8. Có tài liệu vận hành đủ để triển khai, giám sát, sao lưu và khôi phục mà không phụ thuộc máy cá nhân của lập trình viên.
9. Kiểm tra retry/thu thập lại chứng minh idempotency, không tạo trùng hoặc phá vỡ provenance; kiểm tra dữ liệu tiếng Việt chứng minh Unicode, dấu, tên riêng và địa danh được bảo toàn.
10. Kiểm tra các chức năng MVP có dữ liệu cá nhân chứng minh phân quyền, tối thiểu hóa, không lưu bản scan nhạy cảm mặc định và không lộ dữ liệu ngoài phạm vi.
11. Kiểm tra phục hồi chứng minh dữ liệu gốc, lịch sử, liên kết nguồn và trạng thái được khôi phục sau lỗi/hợp nhất/hoàn tác theo phạm vi MVP.
12. Kiểm tra tự động hóa chứng minh không có confidence threshold tùy tiện; mỗi quyết định tự động liên kết với quy tắc đã phê duyệt hoặc được chuyển review.
13. Có báo cáo các quyết định còn chờ phê duyệt, giả định chưa kiểm chứng và rủi ro còn tồn đọng trước khi chuyển sang thiết kế/triển khai.

## 25. Điều kiện chuyển sang thiết kế và triển khai

Chỉ nên chuyển PRD sang bước thiết kế chi tiết khi:

- phạm vi MVP, vai trò người dùng và tập nguồn ban đầu đã được phê duyệt;
- quy trình xác minh, hợp nhất, hoàn tác và xử lý mâu thuẫn có chủ sở hữu;
- nguyên tắc dữ liệu cá nhân, quyền truy cập nguồn và lưu giữ bằng chứng đã được rà soát;
- các quyết định về kênh thông báo, xuất dữ liệu, chỉ tiêu thành công và vận hành đã có kết luận;
- bộ dữ liệu mẫu và cách đánh giá chất lượng đã được xác định;
- quy tắc xử lý theo mức độ rủi ro, đường chuyển review và tiêu chí đánh giá AI đã được xác định;
- phạm vi Source Monitoring/Discovery, điều kiện kích hoạt nguồn và lịch vận hành MVP đã được xác định;
- ranh giới Document Center/Project Tracker và chính sách dữ liệu cá nhân của checklist đã được xác định;
- các quyết định kỹ thuật được chốt trong tài liệu riêng, không suy diễn từ PRD này.

---

**Kết luận:** Phiên bản 0.2 giữ nguyên các bất biến project-centric, Facebook-first cho phát hiện, provenance đầy đủ, xác minh theo cấp độ, xử lý mâu thuẫn không phá hủy, hợp nhất/hoàn tác được và tách biệt các chiều vòng đời; đồng thời bổ sung định hướng automation-first/AI-driven, AI Intelligence Engine, Source Monitoring/Discovery, Legal Intelligence, Document Center và vận hành tự động 24/7. Các chi tiết công nghệ, pháp lý cụ thể, nguồn truy cập, quy tắc tự động hóa và chỉ tiêu vận hành vẫn cần review/phê duyệt trước khi triển khai.
