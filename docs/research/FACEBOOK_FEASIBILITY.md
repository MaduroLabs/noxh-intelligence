# FACEBOOK FEASIBILITY — Đánh giá tính khả thi

- Sản phẩm: NOXH Intelligence
- Ngày kiểm tra tài liệu: 15/12/2026
- Phạm vi: Facebook/Meta phục vụ phát hiện, thu thập và theo dõi thông tin NOXH, ưu tiên Hà Nội
- Trạng thái: Research Draft, chưa có quyền truy cập hoặc phê duyệt tích hợp

## 1. Kết luận điều hành

Facebook là nguồn ưu tiên cao cho discovery và tín hiệu sớm, nhưng không thể coi là một kho dữ liệu công khai có thể thu thập không giới hạn.

Kết luận khả thi hiện tại:

- **Fanpage do NOXH Intelligence hoặc đối tác có quyền quản lý**: khả thi nhất qua Graph API, sau khi xác nhận token, permission, App Review/advanced access và chính sách dữ liệu.
- **Fanpage không thuộc quyền quản lý**: chỉ khả thi trong phạm vi endpoint, quyền và chương trình truy cập mà Meta hiện cho phép. Không suy ra quyền đọc đầy đủ chỉ từ việc trang là public.
- **Group Facebook không thuộc quyền quản trị**: chưa có bằng chứng trong khảo sát cho một phương án consumer Facebook được phép đọc toàn bộ nội dung. Không đề xuất scraping, đăng nhập tự động hoặc vượt quyền.
- **Tìm kiếm bài viết/dự án mới trên toàn Facebook**: chưa xác minh được một API tìm kiếm công khai, ổn định và không giới hạn phù hợp cho sản phẩm. Discovery phải kết hợp URL được cung cấp, liên kết từ website/báo chí, nguồn được ủy quyền và nhập liệu thủ công.
- **Phương án chính**: Graph API trong phạm vi được Meta phê duyệt + nguồn web chính thức song song.
- **Phương án dự phòng**: chủ trang cung cấp quyền/luồng chia sẻ hợp lệ; người dùng nhập URL và bằng chứng; chủ động dùng website, văn bản và báo chí để không làm đình trệ toàn hệ thống.

Trạng thái chung: tài liệu Meta và các URL chính thức đã được kiểm tra ngày 15/12/2026; quyền cụ thể của một ứng dụng NOXH Intelligence chưa được cấp và chưa được kiểm chứng bằng PoC.

Phân biệt trạng thái kiểm chứng trong tài liệu này:

- `DOC-CHECKED`: đã đọc tài liệu Meta/chính sách/API reference.
- `URL-CHECKED`: URL Page/Group/website xuất hiện qua nguồn tham chiếu hoặc chỉ mục.
- `CONTENT-DIRECT`: đã mở và đọc nội dung tại URL trong lần khảo sát.
- `ACCESS-CHECKED`: đã xác minh quyền/token/endpoint cụ thể cho chủ thể và ứng dụng.
- `POC-PASS`: đã chạy PoC có kiểm soát với nguồn và quyền cụ thể.

Lần khảo sát này có `DOC-CHECKED` cho tài liệu Meta và một số `URL-CHECKED` cho nguồn Facebook, nhưng không có `ACCESS-CHECKED` hoặc `POC-PASS` cho ứng dụng NOXH Intelligence.

## 2. Bằng chứng kỹ thuật đã kiểm tra

| Chủ đề | Điều đã kiểm tra | Hệ quả cho sản phẩm | Trạng thái |
|---|---|---|---|
| Graph API | Tài liệu Page reference hiện hiển thị Graph API v27.0; dữ liệu phụ thuộc token, feature và permission | Có thể xây adapter API, nhưng mọi field/endpoint phải được kiểm tra theo app và version hiện hành | `DOC-CHECKED`; chưa có app PoC |
| Page Feed / Published Posts | Tài liệu Page Feed/Published Posts nêu yêu cầu permission và Page Public Content Access trong các trường hợp không sở hữu; có giới hạn số bài/response và nội dung shared post có thể không hiển thị | Không cam kết backfill đầy đủ toàn bộ lịch sử Fanpage; phải lưu `coverage` và lý do thiếu | Đã kiểm chứng tài liệu |
| Quyền đọc Page | Tài liệu tham chiếu các quyền như `pages_read_engagement`, `pages_read_user_content`, `pages_show_list` và page access token tùy trường dữ liệu | Token/permission là dữ liệu cấu hình nhạy cảm; phải có kiểm tra quyền trước mỗi job | Đã kiểm chứng tài liệu; tên/quyền có thể đổi theo version |
| Page Public Content Access | Meta yêu cầu cơ chế/điều kiện riêng cho một số trường hợp truy cập nội dung công khai của Page | App Review và điều kiện sản phẩm là blocker trước khi tự động hóa Page không sở hữu | Đã kiểm chứng tài liệu |
| App Review | Meta yêu cầu review cho permission/feature, có thể gồm business verification, advanced access, mô tả use case và tài liệu kiểm thử | Không đưa tích hợp Facebook vào production chỉ vì Graph API tồn tại | Đã kiểm chứng tài liệu |
| Rate limits | Meta áp dụng giới hạn theo app/token/business use case, có header/chỉ báo và yêu cầu giảm/tản request khi bị throttling | Cần retry có backoff, circuit breaker, quota theo nguồn và giám sát chi phí; không polling dồn | Đã kiểm chứng tài liệu |
| Bài hết hạn/bị xóa | Tài liệu Page Post nêu bài hết hạn có thể không còn xem được qua Graph API; một số loại nội dung/video có hạn chế riêng | Không được suy luận ngay là “đã xóa”; cần phân biệt `deleted_or_unavailable`, `permission_lost`, `fetch_error` | Đã kiểm chứng tài liệu |
| Consumer Groups API | Tài liệu `/{user-id}/groups` hiện ghi rõ feature đã bị loại sau Graph API v3.2; tài liệu Workplace Group là một sản phẩm khác | Không giả định có API hiện hành để đọc toàn bộ Group consumer; không dùng Workplace docs làm bằng chứng | `DOC-CHECKED`; quyền consumer Group cho use case này không có |
| Meta Content Library/API | Meta mô tả đây là công cụ/API truy vấn public content trong môi trường Secure Research Environment, truy cập có kiểm soát và dành cho researcher đủ điều kiện | Chỉ xem là kênh conditional cho chương trình nghiên cứu đủ điều kiện; không coi là dịch vụ commercial được cấp sẵn cho NOXH Intelligence | `DOC-CHECKED`; eligibility/application chưa kiểm chứng |
| Search engine indexing | Google/Bing có thể lập chỉ mục URL, title, text/snippet; việc được index không bảo đảm đầy đủ hoặc quyền đọc nội dung hiện tại | Chỉ dùng indexed URL/snippet cho discovery; không dùng snippet làm Evidence của bài Facebook | `DOC-CHECKED`; không phải Facebook access |
| Thu thập tự động ngoài API | Meta công khai phản đối automated scraping không được phép và nêu đây là vi phạm điều khoản | Không dùng scraping, browser automation, credential sharing, proxy né hạn chế hoặc vượt kiểm soát | Đã kiểm chứng chính sách công khai |

## 3. Khả năng theo loại đối tượng

### 3.1 Fanpage do chủ thể có quyền quản lý

Đây là nhánh có khả năng kiểm chứng tốt nhất. Quy trình đề xuất:

1. Chủ trang hoặc tổ chức sở hữu đăng ký/ủy quyền ứng dụng theo cơ chế Meta.
2. Kiểm tra app role, token, permission và Page access token bằng một PoC tối thiểu.
3. Xin App Review/advanced access nếu use case yêu cầu.
4. Chỉ bật Source Monitoring sau khi kiểm tra được trường dữ liệu thực tế, giới hạn, thời gian backfill và điều kiện lưu trữ.

Dữ liệu có thể kỳ vọng, tùy quyền và endpoint: post ID, URL, thời gian, text, attachment metadata, liên kết, một phần thông tin ảnh/video và trạng thái phản hồi. Không cam kết tải hoặc lưu toàn bộ media nếu quyền, điều khoản hoặc endpoint không cho phép.

### 3.2 Fanpage không thuộc quyền quản lý

Không có kết luận “public là được đọc toàn bộ”. Page Feed/Published Posts và Page reference của Meta cho thấy quyền, Page Public Content Access, token, loại trường và giới hạn đều có vai trò. Với mỗi Fanpage cần ghi nhận:

- URL/Page ID và chủ thể;
- quyền đã được cấp, token type và thời hạn;
- endpoint/field đã test thành công;
- khoảng backfill thực tế;
- trường bị thiếu do permission, endpoint hoặc loại nội dung;
- điều khoản và điều kiện dừng.

Nếu không có quyền hợp lệ, nguồn chỉ ở trạng thái candidate. Không dùng HTML scraping để thay thế API.

### 3.3 Group Facebook

Group là nguồn phát hiện có giá trị nhưng rủi ro quyền và riêng tư cao hơn. URL [một nhóm được nguồn bên thứ ba dẫn](https://www.facebook.com/groups/186703868391489) đã được ghi nhận trong Source Registry, nhưng nội dung nhóm chưa được đọc trực tiếp và URL chưa đủ để xác nhận quyền thu thập.

Tài liệu Meta hiện hành về `/{user-id}/groups` ghi rõ tính năng này đã bị loại sau Graph API v3.2. Tài liệu Workplace về Group không áp dụng để khẳng định quyền đọc consumer Facebook Group. Vì vậy, trạng thái mặc định của Group consumer trong sản phẩm là `candidate`/`manual-only` cho đến khi có cơ chế Meta và quyền cụ thể được xác minh.

Chính sách sản phẩm:

- Không tự động đọc Group không thuộc quyền quản trị nếu chưa có cơ chế Meta cho phép và sự chấp thuận cần thiết.
- Không thu thập nội dung nhóm riêng tư, dữ liệu thành viên hoặc thông tin cá nhân ngoài phạm vi cần thiết.
- Cho phép người dùng gửi URL bài viết, ảnh chụp hoặc PDF làm bằng chứng thủ công; ghi rõ nguồn và người cung cấp.
- Không để Group là dependency bắt buộc của pipeline nguồn chính thức.

### 3.4 Danh mục Facebook thực tế và mức kiểm chứng

Các nguồn sau được mở rộng trong Source Registry. “Fanpage dự án” được tách khỏi “website dự án”: trong lần khảo sát này chưa có URL Fanpage dự án nào đạt mức xác minh trực tiếp, nên không tự tạo URL theo tên dự án.

| Loại | URL/tên | Bằng chứng và trạng thái | Xử lý đề xuất |
|---|---|---|---|
| Fanpage chủ đầu tư | [Viglacera Official](https://www.facebook.com/viglacera.official) | URL được tài liệu chính thức của Viglacera dẫn; `URL-CHECKED`, chưa `CONTENT-DIRECT`, chưa `ACCESS-CHECKED` | P0 discovery; chỉ monitor sau khi quyền/endpoint được xác minh |
| Group NOXH Hà Nội | [Group 186703868391489](https://www.facebook.com/groups/186703868391489) | URL được nguồn bên thứ ba dẫn; `URL-CHECKED`, nội dung và quyền chưa kiểm chứng | P0 discovery/manual; R4 |
| Group theo khu/dự án | [Group 616951003253188](https://www.facebook.com/groups/616951003253188) | URL được tài liệu hướng dẫn có liên quan Pháp Vân–Tứ Hiệp dẫn; chưa xác minh đây là Group NOXH chuyên biệt | Candidate P0; không tự động đọc |
| Group theo dự án CT3 Kim Chung | Tên Group được bài viết nhắc tới, nhưng chưa có URL Facebook trực tiếp | `DOC-CHECKED` qua bài bên thứ ba; URL `UNVERIFIED` | Chờ URL do người dùng/chủ nguồn cung cấp; không suy đoán URL |
| Fanpage truyền thông chuyên ngành | [Báo Đầu tư](https://www.facebook.com/baodautu.vn) | URL được nguồn tham chiếu và bài của Báo Đầu tư dẫn; danh tính hiện tại/quyền API chưa `CONTENT-DIRECT`/`ACCESS-CHECKED` | Candidate P1; dùng discovery/đối chiếu |
| Fanpage truyền thông | [VTV24](https://www.facebook.com/tintucvtv24) | URL được kênh nội dung/nguồn chỉ mục dẫn; direct Facebook chưa đọc | Candidate P1; dùng website/video chính thức làm fallback |
| Website dự án, không phải Fanpage | [CT3 Kim Chung](https://ct3kimchung.com/) | URL dự án được chỉ mục; nội dung hiển thị “đang trong quá trình cập nhật”; không suy ra có Fanpage liên quan | Đăng ký website candidate riêng; không gắn nhãn Facebook |

Các dòng candidate không làm tăng mức tin cậy của nội dung. Nếu một Fanpage được chủ đầu tư xác nhận, độ tin cậy claim vẫn phải đánh giá theo claim và bằng chứng; không tự động nâng lên R1.

## 4. Tìm kiếm và phát hiện dự án mới

Các giả định sau **không được sử dụng** nếu chưa kiểm chứng:

- Graph API có thể tìm kiếm mọi bài viết theo từ khóa.
- Có thể đọc toàn bộ nội dung Group/Fanpage bất kỳ.
- Một Page search hoặc kết quả trên giao diện Facebook tương đương API được phép.

Discovery khả thi theo từng tầng:

1. Theo dõi các Fanpage đã biết và được cấp quyền.
2. Nhận URL Facebook từ liên kết trên website chủ đầu tư, bài báo, cổng Hà Nội hoặc nhập liệu thủ công.
3. Dùng Source Discovery trên website/báo chí/văn bản để tìm tên chủ đầu tư, dự án và liên kết Facebook.
4. Đưa URL Facebook mới vào hàng đợi đánh giá quyền, chính sách sử dụng và phương thức thu thập.

AI chỉ có thể trích xuất tín hiệu và đề xuất candidate; không tự biến một bài Facebook thành dự án chính thức.

### 4.1. Công cụ tìm kiếm bên ngoài và liên kết được lập chỉ mục

Khả năng thực tế của kênh này là phát hiện, không phải thu thập nội dung Facebook:

1. Google/Bing có thể trả về URL, title và snippet của Page, Group hoặc bài Facebook nếu nội dung đã được lập chỉ mục và được hiển thị cho crawler.
2. Kết quả có thể trễ, thiếu, bị thay đổi hoặc chỉ chứa snippet; Google không có registry trung tâm của toàn bộ web và việc index không bảo đảm kết quả luôn xuất hiện.
3. Bing Webmaster API chủ yếu phục vụ chủ website đã đăng ký/quản lý, không phải API đọc Facebook tùy ý.
4. Khi direct Facebook bị chặn bởi đăng nhập/robots, hệ thống chỉ lưu discovery record gồm query, URL, title/snippet, thời điểm và `INDEXED_ONLY`; không coi snippet là raw content hoặc Evidence.
5. Khi mở được URL bằng cơ chế hợp lệ, phải chuyển sang Source Item và ghi rõ `CONTENT-DIRECT`, `ACCESS-CHECKED` hay chưa đạt.

### 4.2. Dịch vụ dữ liệu được ủy quyền

Meta Content Library và Content Library API hiện được Meta mô tả là môi trường có kiểm soát cho researcher đủ điều kiện, với Secure Research Environment và quy trình đăng ký. Đây là một hướng khảo sát có điều kiện, không phải quyền mặc định của một sản phẩm commercial hoặc của một developer cá nhân.

FAQ của Meta ghi rằng hiện không thu phí cho quyền truy cập/tính toán trong Content Library web interface hoặc API trên Secure Research Environment, nhưng điều này không loại bỏ điều kiện eligibility, xét duyệt, hợp đồng và giới hạn phạm vi sử dụng. Không dùng thông tin “không thu phí” để dự toán tổng chi phí vận hành, lưu trữ, xử lý AI hoặc tuân thủ của NOXH Intelligence.

Tiêu chí trước khi xem xét dịch vụ bên ngoài:

- có tài liệu chính thức về eligibility, phạm vi dữ liệu và use case;
- có hợp đồng/điều khoản cho phép sử dụng và lưu bằng chứng trong NOXH Intelligence;
- không cần bypass đăng nhập, scraping trái phép hoặc credential sharing;
- có cơ chế xóa, hạn chế, audit và xử lý dữ liệu cá nhân;
- có thể cung cấp source item identity, thời điểm/phiên bản và phạm vi thiếu dữ liệu;
- chi phí, quota, outage và điều kiện dừng được ghi nhận.

Trong lần khảo sát này chưa có dịch vụ bên thứ ba nào được chọn hoặc xác nhận đủ điều kiện.

## 5. Nội dung, media và metadata

| Loại dữ liệu | Đánh giá khả thi | Quy tắc MVP |
|---|---|---|
| Text/caption | Có thể có tùy endpoint/quyền | Lưu raw evidence hoặc phần được phép, kết quả trích xuất và provenance tách biệt |
| URL/post ID/thời gian | Post/Page ID hoặc canonical URL có thể là định danh nguồn; thời gian chỉ là thuộc tính quan sát | Không dùng thời điểm quan sát làm thành phần của Source Item Identity; tách Source Item, Content Version và Observation |
| Ảnh | Có thể có attachment metadata/URL tùy quyền | Không tải lại vô hạn; lưu hash/metadata và link bằng chứng nếu được phép |
| Video | Có hạn chế theo loại video và quyền sở hữu Page | Chỉ lưu metadata/trích đoạn được phép; không cam kết lấy video nguồn |
| Bình luận/thông tin người dùng | Nhạy cảm và phụ thuộc permission | MVP không cần thu thập đại trà; minimize dữ liệu cá nhân |
| Bài chỉnh sửa/xóa | Có thể không còn trả về hoặc thay đổi nội dung | Lưu snapshot/hash khi quan sát; dùng trạng thái không chắc chắn; nhiều lần không truy cập được không tự chứng minh đã xóa |

### 5.1. Quy tắc xác nhận nội dung bị xóa

Các trạng thái phải tách riêng:

- `fetch_error`: timeout, DNS, 5xx, lỗi parser hoặc lỗi hạ tầng.
- `permission_lost`: token/permission/feature không còn cho phép đọc.
- `unavailable_or_deleted`: không đọc được nhưng chưa đủ căn cứ phân biệt.
- `deleted_confirmed`: chỉ dùng khi endpoint/cơ chế của nguồn trả tín hiệu xóa rõ ràng, hoặc quy tắc xác minh đã được phê duyệt cho nguồn cho phép xác nhận qua nhiều bằng chứng độc lập.

Một chuỗi nhiều lần 403/401, timeout, không trả post, thay đổi visibility hoặc bị robots chặn chỉ chứng minh “không quan sát được ở thời điểm đó”. Nó không tự chứng minh nội dung bị xóa. Raw snapshot trước đó phải được giữ, không ghi đè hoặc xóa theo suy luận.

## 6. Chi phí, giới hạn và độ ổn định

Chưa có đủ dữ liệu để ước tính chi phí tiền tệ cho Facebook vì phụ thuộc app review, business verification, quyền, quy mô Page, tần suất và chi phí hạ tầng/AI. Các chi phí cần lập ngân sách sau PoC:

- thời gian và công sức xin quyền/App Review;
- vận hành token, kiểm tra quyền và xử lý phiên bản API;
- request quota/rate limit và retry;
- lưu trữ raw evidence/media nếu được phép;
- OCR, transcription hoặc AI extraction cho ảnh/video;
- xử lý review thủ công các trường hợp thiếu căn cứ;
- chi phí dịch vụ dữ liệu bên ngoài nếu có, sau khi xác minh quyền bán lại và điều khoản Meta.

Không lựa chọn nhà cung cấp dữ liệu bên ngoài ở giai đoạn này. Nếu khảo sát một dịch vụ, bắt buộc phải có bằng chứng về nguồn gốc ủy quyền, phạm vi dữ liệu, quyền sử dụng lại, khả năng xóa dữ liệu theo yêu cầu và điều khoản Meta.

## 7. Kênh/dịch vụ được phép và bị loại trừ

| Kênh/dịch vụ | Trạng thái sử dụng | Điều kiện |
|---|---|---|
| Meta Graph API | Được ưu tiên | Đúng endpoint/version, token và permission; App Review/advanced access nếu cần; lưu quota và audit |
| Meta App Review và Business Verification | Điều kiện để mở quyền | Use case, app roles, tài liệu kiểm thử và yêu cầu dữ liệu phải được Meta chấp thuận |
| Graph API Explorer | Chỉ dùng thử nghiệm | Chỉ dùng với app/user có vai trò phù hợp; không coi kết quả Explorer là quyền production |
| Luồng do chủ Page/đối tác ủy quyền | Có thể dùng | Có xác nhận chủ thể, phạm vi dữ liệu, thời hạn và cách thu hồi quyền |
| Dịch vụ dữ liệu bên thứ ba | Chưa chọn, chỉ khảo sát | Phải chứng minh được quyền thu thập hợp lệ, nguồn gốc dữ liệu, quyền sử dụng lại, xóa dữ liệu và tuân thủ Meta; nếu thiếu một điều kiện thì loại |
| Scraping HTML, browser automation, credential sharing, proxy né hạn chế | Loại trừ | Không phải phương án thay thế hợp lệ cho Graph API hoặc quyền của chủ nguồn |

## 8. Phương án triển khai theo thứ tự ưu tiên

### Phương án chính — official API và quyền được ủy quyền

- Dùng Graph API cho Page được sở hữu/ủy quyền hoặc trường hợp Meta cho phép.
- PoC nhỏ trên một Page do đối tác/chủ đầu tư xác nhận.
- Kiểm tra backfill ngắn, incremental, sửa/xóa, quota và trường dữ liệu trước khi mở rộng.

### Phương án dự phòng — phối hợp với chủ nguồn

- Chủ Page cung cấp quyền hợp lệ hoặc chuyển tiếp thông báo qua kênh được đồng ý.
- Chủ nguồn cung cấp URL, export hoặc danh sách bài cần theo dõi.
- Mọi dữ liệu vẫn lưu provenance và phạm vi xác minh, không coi đầu vào phối hợp là bằng chứng chính thức nếu chưa đối chiếu.

### Phương án thủ công — không phụ thuộc API

- Người dùng nhập URL bài viết/Page/Group, ghi chú, ảnh chụp hoặc PDF.
- Hệ thống tạo bản ghi nguồn và đưa vào AI extraction/review queue.
- Không lưu credentials; không yêu cầu người dùng chia sẻ mật khẩu hoặc token cá nhân.

### Phương án bù — nguồn ngoài Facebook

- Cổng Hà Nội, Sở Xây dựng, Bộ Xây dựng, văn bản Chính phủ, NHCSXH, website chủ đầu tư và báo chí.
- Đây là đường dữ liệu độc lập để lỗi Facebook không làm đình trệ các luồng khác.

## 9. Điều kiện Go/No-Go cho PoC Facebook

### Go có kiểm soát khi

- Có một Page/đối tác xác nhận quyền và chủ thể.
- Tài liệu Meta hiện hành khớp với permission/endpoint được thử.
- App review/advanced access cần thiết đã được phê duyệt hoặc PoC chỉ dùng app role hợp lệ.
- Có log token/quota, retry/backoff, pause source và audit.
- Có cách lưu bằng chứng gốc và phân biệt unavailable với deleted.

### No-Go khi

- Cần dùng scraping hoặc tự động đăng nhập để vượt giới hạn.
- Không xác minh được chủ thể/quyền thu thập.
- Dịch vụ bên ngoài không chứng minh được quyền nguồn và quyền sử dụng.
- Facebook là dependency duy nhất khiến nguồn chính thức không còn chạy.

## 10. Tài liệu tham chiếu đã kiểm tra

- [Graph API Overview](https://developers.facebook.com/docs/graph-api/overview/) — 15/12/2026.
- [Page reference v27.0](https://developers.secure.facebook.com/docs/graph-api/reference/page/) — 15/12/2026.
- [Page Feed API](https://developers.facebook.com/docs/graph-api/reference/page/feed/) — 15/12/2026.
- [Page Published Posts](https://developers.facebook.com/docs/graph-api/reference/page/published_posts/) — 15/12/2026.
- [`/user/groups` reference](https://developers.facebook.com/docs/graph-api/reference/user/groups/) — 15/12/2026; tài liệu ghi tính năng đã bị loại sau Graph API v3.2.
- [Page Post](https://developers.facebook.com/docs/graph-api/reference/page-post/) — 15/12/2026.
- [Post reference](https://developers.facebook.com/docs/graph-api/reference/v24.0/post/) — 15/12/2026; version trong URL/tài liệu có thể thay đổi.
- [Graph API rate limiting](https://developers.facebook.com/docs/graph-api/overview/rate-limiting) — 15/12/2026.
- [App Review introduction](https://developers.facebook.com/docs/resp-plat-initiatives/app-review/introduction/) — 15/12/2026.
- [Graph API Explorer](https://developers.facebook.com/docs/graph-api/guides/explorer/) — 15/12/2026.
- [Meta — chống scraping](https://about.fb.com/news/2021/04/how-we-combat-scraping/) — 15/12/2026.
- [Meta Content Library và API](https://developers.facebook.com/documentation/meta-content-library) — 15/12/2026.
- [Meta Content Library FAQ](https://developers.facebook.com/documentation/meta-content-library/support/faqs) — 15/12/2026.
- [Google Search Central — How Search works](https://developers.google.com/search/docs/fundamentals/how-search-works?rd=1) — 15/12/2026.
- [Bing Webmaster API](https://learn.microsoft.com/en-us/bingwebmaster/) — 15/12/2026.
- [Viglacera — tài liệu chính thức dẫn tới Facebook Official](https://viglacera.com.vn/storage/documents/1-faq-quy-che-boc-tham-online.pdf#page=1) — 15/12/2026.
- [Group NOXH/chung cư Hà Nội](https://www.facebook.com/groups/186703868391489) và [Group Pháp Vân–Tứ Hiệp](https://www.facebook.com/groups/616951003253188) — kiểm tra URL 15/12/2026; direct Facebook content/access chưa đạt.
- [Báo Đầu tư — bài dẫn các fanpage](https://amp.baodautu.vn/talkshow-bao-mat-thong-tin-cho-game-ung-dung-blockchain-thach-thuc--giai-phap-hieu-qua-d166117.html) — 15/12/2026; dùng làm bằng chứng URL candidate, không phải Facebook PoC.
- [Bài phát hiện Group CT3 Kim Chung](https://www.thongtinnoxh.com/tin-tuc/ct3-kim-chung-nhieu-nguoi-xon-xao-nghi-lua-dao-sau-khi-coc-tien) — 15/12/2026; không có URL Group trực tiếp được xác minh.

