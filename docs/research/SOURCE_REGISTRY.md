# SOURCE REGISTRY — Danh mục nguồn dữ liệu thực tế

- Sản phẩm: NOXH Intelligence
- Phạm vi khảo sát: ưu tiên Hà Nội, có khả năng mở rộng toàn quốc
- Ngày kiểm tra: 15/12/2026
- Trạng thái tài liệu: Research Draft, chờ review bổ sung trước Research Baseline
- Phạm vi: khảo sát nguồn và quyền truy cập; chưa triển khai crawler production, chưa chốt công nghệ

## 1. Cách đọc, độ tin cậy và mức độ xác minh

Mỗi kết luận phải được đọc theo các trục độc lập sau. Một trục đạt không có nghĩa các trục còn lại đạt:

- **DOC-CHECKED**: tài liệu/chính sách/API reference đã được kiểm tra tại URL tham chiếu.
- **URL-CHECKED**: URL cụ thể đã xuất hiện trong kết quả tìm kiếm, tài liệu chính thức hoặc liên kết từ nguồn đã kiểm chứng.
- **CONTENT-DIRECT**: nội dung tại URL đã được mở/đọc trực tiếp trong lần khảo sát này.
- **ACCESS-CHECKED**: đã kiểm tra được phương thức và phạm vi quyền truy cập; không đồng nghĩa có quyền production.
- **POC-PASS**: một PoC có kiểm soát đã chạy thành công với nguồn, token/quyền và phạm vi dữ liệu cụ thể. Hiện chưa có nguồn Facebook nào mang trạng thái này.
- **INFERRED**: suy luận kỹ thuật từ định dạng/tài liệu; cần PoC hoặc kiểm tra thủ công trước khi kích hoạt.
- **CANDIDATE**: ứng viên chưa đủ bằng chứng; không được đưa vào lịch thu thập tự động.

Trong bảng, trạng thái “Đã kiểm chứng thực tế” của phiên bản trước được tách lại theo các trục trên. Direct fetch bị công cụ/robots chặn không được ghi là nguồn không tồn tại.

Mã ưu tiên:

- **P0**: nguồn lõi cần thử trong vertical slice đầu tiên.
- **P1**: nguồn quan trọng, đưa vào sau khi P0 ổn định hoặc khi có quyền truy cập.
- **P2**: nguồn bổ trợ, discovery hoặc dùng để đối chiếu.

Mã độ tin cậy ban đầu của **một claim/content cụ thể**:

- **R1**: chủ thể có thẩm quyền phù hợp với claim, nội dung chính thức và có bằng chứng trực tiếp tương ứng; thường là văn bản/công bố của cơ quan có thẩm quyền.
- **R2**: chủ thể phát hành chính thức nhưng thẩm quyền hoặc phạm vi claim giới hạn, ví dụ thông báo của chủ đầu tư về dự án do mình vận hành. Facebook chính thức của chủ đầu tư chỉ đạt R2 khi danh tính/chủ thể và nội dung được xác minh; không mặc định R1.
- **R3**: báo chí chính thống, nguồn chuyên ngành hoặc nguồn thứ cấp có thể dùng để discovery/đối chiếu nhưng không tự thay thế bằng chứng sơ cấp.
- **R4**: cộng đồng, cá nhân, bài chưa đối chiếu hoặc nguồn candidate. Có giá trị phát hiện nhưng không tự dùng để xác nhận chính thức.

Độ tin cậy được đánh giá theo chủ thể phát hành, thẩm quyền, tính chính thức, phạm vi claim, bằng chứng, tính nhất quán và đối chiếu. Nền tảng chỉ là kênh phân phối, không phải căn cứ duy nhất. Vì vậy Facebook chính thức của cơ quan nhà nước/chủ đầu tư có thể là R1/R2 tùy claim, còn Facebook cộng đồng thường là R4. Độ tin cậy nội dung và mức ưu tiên thu thập là hai thuộc tính độc lập. Một nguồn R4 vẫn có thể là P0 cho mục tiêu phát hiện.

## 2. Bảng đăng ký nguồn

| ID | Nhóm và nguồn | URL thực tế | Dữ liệu/định dạng | Tần suất quan sát được | Ưu tiên / tin cậy | Phương thức truy cập và quyền sử dụng | Backfill / incremental | Rủi ro và trạng thái |
|---|---|---|---|---|---|---|---|---|
| GOV-HN-01 | Cổng thông tin điện tử Hà Nội | [hanoi.gov.vn](https://hanoi.gov.vn/) | Tin, chỉ đạo, thông báo; HTML và tệp đính kèm, thường là PDF | Theo sự kiện; không thấy cam kết cadence cố định | P0 / R1 | Trang công khai. Chỉ thu thập trong phạm vi nội dung công khai, điều khoản và quy định áp dụng; không mặc định có API/RSS | Có thể backfill theo chuyên mục và thời gian; incremental theo bài mới/URL, cần kiểm tra sitemap/RSS từng thời điểm | Cấu trúc URL thay đổi; có thể có file thay thế; cadence chưa được công bố. **Đã kiểm chứng thực tế** qua các bài công bố dự án trên cổng Hà Nội |
| GOV-HN-02 | Bài công bố dự án NOXH đợt 1 | [Công bố thông tin dự án](https://hanoi.gov.vn/chi-dao-cua-ubnd-thanh-pho-ha-noi/cong-bo-thong-tin-du-an-duoc-xac-dinh-dau-tu-xay-dung-nha-o-xa-hoi-dot-1-4260106090701766.htm) | Danh sách dự án, vị trí, tiến độ/thông tin quyết định; HTML và liên kết văn bản | Theo đợt công bố | P0 / R1 | HTML công khai; có thể lưu URL, snapshot và bằng chứng ban đầu | Backfill được bài đã công bố; incremental theo bài/đợt công bố mới | Không suy ra rằng một bài là trạng thái hiện tại của toàn bộ dự án. **Đã kiểm chứng thực tế** |
| GOV-HN-03 | Văn bản và dữ liệu tệp của Hà Nội | [Kế hoạch 60/KH-UBND — PDF](https://datafiles.hanoi.gov.vn/gov-hni/6249/VanBan/2026/2/12/KH-60-2026.pdf#page=1), [Phụ lục 1](https://datafiles.hanoi.gov.vn/gov-hni/6249/VanBan/2026/2/12/KH-60-2026-PL1.pdf#page=1), [Phụ lục 2](https://datafiles.hanoi.gov.vn/gov-hni/6249/VanBan/2026/2/12/KH-60-2026-PL2.pdf#page=1) | Văn bản hành chính, danh mục, phụ lục bảng; PDF văn bản số hoặc scan tùy tài liệu | Theo thời điểm ban hành/cập nhật văn bản | P0 / R1 | Tải trực tiếp URL công khai; quyền sử dụng phụ thuộc quy định về dữ liệu công và bản quyền; không biến PDF thành sự thật đã chuẩn hóa nếu chưa lưu bằng chứng | Backfill theo số/kỳ văn bản; incremental theo chuyên mục hoặc liên kết từ cổng Hà Nội; hash tệp để nhận diện bản thay thế | PDF có thể là scan, thiếu text layer, file bị đổi URL; cần OCR có kiểm soát. **Đã kiểm chứng thực tế** |
| GOV-HN-04 | Sở Xây dựng Hà Nội | [soxaydung.hanoi.gov.vn](https://soxaydung.hanoi.gov.vn/) | Thông báo, hướng dẫn, danh sách, hỏi đáp; HTML/PDF | Theo sự kiện; chưa xác định cadence cố định | P0 / R1 | Website công khai. Cổng hỏi đáp của Hà Nội chỉ dẫn người dân theo dõi chuyên mục “Nhà ở xã hội” của Sở; chưa xác minh API/RSS công khai | Backfill theo chuyên mục/thời gian; incremental theo URL mới và tệp đính kèm | Tên miền/cấu trúc cơ quan có thể thay đổi; một số trang có thể tải động. URL cổng được đối chiếu qua hướng dẫn chính thức; fetch trực tiếp tự động chưa kiểm chứng trong môi trường khảo sát |
| GOV-HN-05 | Cổng thông tin đầu tư Hà Nội | [dautuhanoi.hanoi.gov.vn](https://www.dautuhanoi.hanoi.gov.vn/), [Green Innovation City](https://www.dautuhanoi.hanoi.gov.vn/vn/project-detail/green-innovation-city-new-urban-area-social-housing), [Tây Tựu](https://dautuhanoi.hanoi.gov.vn/vn/project-detail/khu-chuc-nang-do-thi-tay-tuu) | Hồ sơ dự án, vị trí, quy mô, chủ thể; HTML, bản đồ/ảnh nếu có | Theo cập nhật hồ sơ dự án; chưa công bố cadence | P1 / R1 | Trang công khai của cơ quan đầu tư; thu thập trang dự án và metadata, không suy luận hồ sơ pháp lý đầy đủ từ trang giới thiệu | Backfill danh mục dự án; incremental theo `last updated` nếu có hoặc hash snapshot | Dữ liệu giới thiệu có thể chậm hơn hồ sơ chuyên ngành; cần liên kết về văn bản gốc. **Đã kiểm chứng thực tế** |
| GOV-HN-06 | Cơ quan chuyên môn Hà Nội — tài liệu gửi chủ đầu tư | [PDF thông tin NOXH](https://sonnmt.hanoi.gov.vn/images/1%20TTCNTTCS/14-11-BG%20t%20DA%20Nh%20%20XH.pdf#page=1) | PDF công văn/tài liệu hướng dẫn | Theo đợt văn bản | P1 / R1 | URL công khai trên tên miền cơ quan; cần kiểm tra lại cơ quan quản lý và trạng thái tên miền trước khi kích hoạt dài hạn | Backfill được theo URL và ngày; incremental qua chuyên mục/tên miền nếu còn duy trì | Có thể là tên miền/chuyên mục cũ sau thay đổi tổ chức. **Đã kiểm chứng URL và tệp; chủ thể vận hành hiện tại cần xác nhận lại** |
| MOC-01 | Bộ Xây dựng | [moc.gov.vn](https://moc.gov.vn/) | Tin, hỏi đáp, thủ tục, văn bản; HTML/PDF | Theo sự kiện; không thấy cadence cố định | P0 / R1 | Trang công khai; dùng làm nguồn quy định/hướng dẫn cấp trung ương. Không giả định có API | Backfill theo chuyên mục và thời gian; incremental theo bài/tệp mới | Trang có thể thay đổi phân mục; cần giữ snapshot và liên kết văn bản. **Đã kiểm chứng thực tế** qua các trang hỏi đáp và tin liên quan NOXH |
| MOC-02 | Hỏi đáp Bộ Xây dựng | [Hỏi đáp](https://moc.gov.vn/vn/pages/ChiTietHoiDap.aspx?chID=9470), [hướng dẫn nguồn thông tin](https://moc.gov.vn/pl/pages/ChiTietHoiDap.aspx?chID=229) | Câu hỏi/trả lời, hướng dẫn quy trình; HTML | Theo lượt hỏi đáp | P0 / R1 | HTML công khai; nội dung hỏi đáp là căn cứ tham khảo, không tự động thay thế văn bản pháp luật | Backfill được theo trang hỏi đáp; incremental theo trang/chuyên mục | Có thể không phản ánh tình huống cụ thể của từng dự án. **Đã kiểm chứng thực tế** |
| LEGAL-01 | Cổng thông tin điện tử Chính phủ — văn bản | [vanban.chinhphu.vn](https://vanban.chinhphu.vn/) | Văn bản pháp luật, metadata, PDF/HTML | Theo ngày ban hành và công bố | P0 / R1 | Nguồn công khai chính thức; lưu văn bản gốc, metadata và phiên bản quan sát được | Backfill theo cơ quan, loại, ngày và số hiệu; incremental theo văn bản mới | Văn bản thay thế/sửa đổi cần lập quan hệ phiên bản, không ghi đè bản cũ. **Đã kiểm chứng thực tế** với nhiều nghị định và văn bản hợp nhất |
| LEGAL-02 | Cơ sở dữ liệu quốc gia về pháp luật | [vbpl.moj.gov.vn](https://vbpl.moj.gov.vn/huongdan/csdlvbpltrunguong.htm) | Metadata và toàn văn văn bản; HTML/PDF | Theo cập nhật cơ sở dữ liệu | P0 / R1 | Cổng hướng dẫn CSDL chính thức; URL `vbpl.vn` được tham chiếu trong tài liệu chính thức nhưng khả năng truy cập tự động cần PoC | Backfill theo bộ lọc văn bản; incremental theo ngày/số hiệu nếu giao diện cho phép | Có thể có nhiều bản/nguồn cùng văn bản; cần canonical ID. Cổng hướng dẫn đã kiểm chứng; fetch toàn bộ API chưa kiểm chứng |
| LEGAL-03 | CSDL văn bản pháp luật | [vbpl.vn](https://vbpl.vn/) | Văn bản theo cơ quan/địa phương; HTML/PDF | Không xác định từ khảo sát | P1 / R1 | Chỉ sử dụng khi xác minh lại quyền thu thập, điều khoản và khả năng truy cập; không coi URL gốc là API | Có thể backfill theo bộ lọc nếu giao diện hỗ trợ; incremental chưa xác định | Direct fetch không được kiểm chứng bằng công cụ khảo sát; cần kiểm tra thủ công trước khi kích hoạt. **Chưa kiểm chứng đầy đủ** |
| NHCSXH-01 | Ngân hàng Chính sách xã hội | [vbsp.org.vn](https://vbsp.org.vn/) | Tin, lãi suất, hướng dẫn nghiệp vụ/chính sách; HTML/PDF | Theo quyết định, chính sách và thông báo | P0 / R1 | Website chính thức; chỉ thu thập thông tin công khai. Không giả định API | Backfill theo chuyên mục lãi suất/văn bản; incremental theo bài mới | Nội dung tín dụng cần đối chiếu ngày hiệu lực; không dùng thay tư vấn cá nhân. **Đã kiểm chứng thực tế** qua trang lãi suất và hướng dẫn |
| NHCSXH-02 | Trang lãi suất NHCSXH | [Lãi suất cho vay](https://vbsp.org.vn/gioi-thieu/lai-suat-cho-vay.html) | Bảng lãi suất, ngày áp dụng; HTML | Khi có điều chỉnh chính sách | P0 / R1 | HTML công khai; lưu ngày quan sát và bằng chứng | Backfill các phiên bản nếu còn liên kết; incremental theo thay đổi nội dung | Có thể sửa trực tiếp trang; cần snapshot/hash và lịch sử thay đổi. **Đã kiểm chứng thực tế** |
| INV-HUD-01 | Tổng công ty HUD | [hud.com.vn](https://hud.com.vn/) | Tin, thông báo mở bán/bốc thăm/tiếp nhận hồ sơ; HTML/PDF/ảnh | Theo từng đợt dự án | P0 / R2 | Trang chủ đầu tư công khai; ưu tiên dùng thông báo gốc thay vì bài sao chép | Backfill theo chuyên mục dự án; incremental theo bài mới, hash nội dung | Thông tin đủ điều kiện/hồ sơ có thời hạn; thay đổi hoặc gỡ bài cần lưu provenance. **Đã kiểm chứng thực tế** |
| INV-HUD-02 | Cổng NOXH HUD | [noxh.hud.com.vn](https://noxh.hud.com.vn/) | Dự án, trạng thái, hướng dẫn đăng ký; HTML và biểu mẫu | Theo đợt tiếp nhận | P0 / R2 | Website chuyên biệt của chủ đầu tư; quyền sử dụng nội dung cần tuân thủ điều khoản | Backfill danh mục và thông báo còn truy cập; incremental theo dự án/đợt | Có thể là web động; cần kiểm tra tải trang, biểu mẫu và thay đổi trạng thái. **Đã kiểm chứng thực tế** |
| INV-VIG-01 | Tổng công ty Viglacera | [viglacera.com.vn](https://viglacera.com.vn/), [chuyên mục hoạt động](https://viglacera.com.vn/category/linh-vuc-hoat-dong?page=2) | Tin doanh nghiệp, dự án, thông báo; HTML/PDF | Theo sự kiện | P0 / R2 | Trang chủ đầu tư công khai; thu thập bài và liên kết tệp, không giả định quyền sao chép toàn văn không giới hạn | Backfill theo chuyên mục/thời gian; incremental theo URL và hash | Nội dung marketing có thể thiếu hồ sơ pháp lý; cần đối chiếu với cơ quan nhà nước. **Đã kiểm chứng thực tế** |
| INV-VIG-02 | Cổng NOXH Viglacera | [nhaoxahoiviglacera.vn](https://nhaoxahoiviglacera.vn/), [liên hệ](https://nhaoxahoiviglacera.vn/lien-he/) | Danh sách dự án, địa bàn, biểu mẫu, thông báo; HTML/PDF | Theo đợt dự án | P0 / R2 | Website chuyên biệt; phù hợp làm nguồn trực tiếp cho thông tin đăng ký và thông báo | Backfill danh mục dự án; incremental theo trang thông báo/biểu mẫu | Cần xác minh quan hệ vận hành và quyền sử dụng từng nội dung. **Đã kiểm chứng thực tế** |
| INV-HANDICO-01 | Tổng công ty HANDICO | [handico.com.vn](https://handico.com.vn/), [tin về CT3 Kim Chung](https://handico.com.vn/vi/tin-handico/handico-chu-dong-nguon-luc-day-nhanh-tien-do-cac-du-an-do-thi-va-nha-o-xa-hoi-tai-khu-vuc-phia-bac-thu-do-ns1953.html?AspxAutoDetectCookieSupport=1) | Tin dự án, tiến độ, thông báo; HTML/PDF/ảnh | Theo sự kiện | P1 / R2 | Website chủ đầu tư công khai; liên kết cùng nguồn khác để nhận diện sự kiện | Backfill theo tin dự án; incremental theo bài mới | Trang có tham số cookie/đường dẫn dài; cần canonical URL. **Đã kiểm chứng thực tế** |
| INV-PROJ-01 | Website dự án/nhà đầu tư được dẫn trong nguồn thứ cấp | [tiendatbuilding.com.vn](https://tiendatbuilding.com.vn/) | Có thể gồm thông tin dự án và liên hệ; HTML | Chưa xác định | P1 / R2 tạm thời | URL được nguồn thứ cấp dẫn; chưa kích hoạt cho thu thập tự động trước khi xác minh trực tiếp chủ thể, quyền thu thập và nội dung | Backfill/incremental: chưa xác định | Không dùng làm nguồn sự thật cho đến khi xác minh. **Chưa kiểm chứng trực tiếp** |
| INV-PROJ-02 | Website dự án CT3 Kim Chung | [ct3kimchung.com](https://ct3kimchung.com/) | Trang giới thiệu dự án; HTML | Chưa xác định; kết quả tìm kiếm ghi “đang trong quá trình cập nhật” | P1 discovery / R2 tạm thời | URL được bài chính thức của Viglacera dẫn như địa chỉ truy cập dự án; cần xác minh chủ thể vận hành, điều khoản và linkback trước khi kích hoạt | Backfill/incremental chưa xác định; `CANDIDATE` | `URL-CHECKED` qua kết quả chỉ mục; `CONTENT-DIRECT`/`ACCESS-CHECKED`/`POC-PASS` chưa đạt |
| FB-01 | Fanpage chính thức của chủ đầu tư — Viglacera Official | [Viglacera Official](https://www.facebook.com/viglacera.official) | Bài đăng, ảnh, video, metadata, bình luận tùy quyền | Theo bài đăng; cadence không đảm bảo | P0 phát hiện / R2 tạm thời | URL được tài liệu/website chính thức của Viglacera dẫn tới; thu thập chỉ qua Graph API/chấp thuận hoặc nhập liệu được ủy quyền. Không scraping vượt quyền | Backfill chỉ khi API/quyền hoặc chủ trang cung cấp; incremental theo post ID/được cấp quyền | `URL-CHECKED` qua nguồn chính thức; `CONTENT-DIRECT` chưa đạt; `ACCESS-CHECKED` và `POC-PASS` chưa đạt; không mặc định R1 chỉ vì là Facebook chính thức |
| FB-02 | Group NOXH/chung cư Hà Nội | [Facebook Group](https://www.facebook.com/groups/186703868391489) | Bài cộng đồng, ảnh, video, bình luận, liên kết | Theo thành viên; không xác định | P0 phát hiện / R4 | URL được một bài viết bên thứ ba dẫn; chỉ tiếp cận nếu Meta và quản trị viên cho phép; không tự động giả định quyền đọc | Backfill/incremental chưa xác định; chỉ thử sau khi có quyền hoặc phương án nhập liệu thủ công | `URL-CHECKED` qua nguồn thứ cấp; `CONTENT-DIRECT`/`ACCESS-CHECKED`/`POC-PASS` chưa đạt; nội dung không chính thức, dễ trùng/sai |
| FB-03 | Group theo dự án/khu vực — Pháp Vân–Tứ Hiệp | [Facebook Group](https://www.facebook.com/groups/616951003253188) | Bài nhóm liên quan khu nhà ở sinh viên/NOXH, ảnh, liên kết | Theo thành viên; không xác định | P0 phát hiện / R4 | URL xuất hiện trong một tài liệu được lập chỉ mục có nội dung hướng dẫn sinh viên/HUST về khu Pháp Vân–Tứ Hiệp; đây không phải xác nhận của Meta hoặc quản trị viên Group | Backfill/incremental: `CANDIDATE`; chỉ nhập thủ công hoặc kích hoạt sau khi có quyền hợp lệ | `URL-CHECKED` qua nguồn chỉ mục; `CONTENT-DIRECT` chưa đạt; `ACCESS-CHECKED`/`POC-PASS` chưa đạt; có thể không phải Group chuyên NOXH |
| FB-04 | Group theo dự án — Hội mua NOXH CT3 Kim Chung–Đông Anh | Chưa có URL Facebook trực tiếp; [bằng chứng phát hiện từ bài báo](https://www.thongtinnoxh.com/tin-tuc/ct3-kim-chung-nhieu-nguoi-xon-xao-nghi-lua-dao-sau-khi-coc-tien) | Bài cộng đồng và phản ánh của người quan tâm dự án CT3 Kim Chung | Không xác định | P0 discovery / R4 | Tên Group được bài báo bên thứ ba nhắc tới nhưng không cung cấp URL Facebook trực tiếp trong kết quả kiểm tra; không tạo URL suy đoán | Backfill/incremental: `CANDIDATE`; chỉ bổ sung URL do người dùng/nguồn được ủy quyền cung cấp | `DOC-CHECKED` bằng bài báo; URL Facebook và nội dung Group `UNVERIFIED`; không kích hoạt thu thập |
| FB-05 | Fanpage truyền thông chuyên ngành — Báo Đầu tư | [Báo Đầu tư trên Facebook](https://www.facebook.com/baodautu.vn), [Báo Đầu tư — website](https://baodautu.vn/) | Bài báo, ảnh, video, link dự án/đầu tư | Theo lịch tòa soạn | P1 discovery/đối chiếu / R3 tạm thời | URL Facebook được tài liệu bên ngoài và bài của Báo Đầu tư tham chiếu; cần xác minh trực tiếp page identity và quyền API trước khi dùng | Website có thể backfill/incremental theo bài; Facebook `CANDIDATE` cho đến khi direct identity/access check | URL được chỉ mục dẫn tới nhưng `CONTENT-DIRECT` chưa đạt; không coi bài Facebook là nguồn pháp lý |
| FB-06 | Fanpage truyền thông — VTV24 | [VTV24 trên Facebook](https://www.facebook.com/tintucvtv24), [VTV24 — YouTube](https://www.youtube.com/@vtv24) | Tin video, link, bài thời sự; metadata/media tùy kênh | Theo lịch tòa soạn | P1 discovery/đối chiếu / R3 tạm thời | URL Facebook được kênh nội dung liên kết/được chỉ mục dẫn; chưa kiểm chứng trực tiếp trong môi trường khảo sát | Backfill/incremental Facebook chưa xác định; dùng website/video công khai làm fallback | `CANDIDATE`; identity, access và quyền tái sử dụng Facebook chưa được kiểm chứng |
| PRESS-01 | Báo Điện tử Chính phủ | [baochinhphu.vn](https://baochinhphu.vn/), [cảnh báo lừa đảo NOXH](https://thanglong.baochinhphu.vn/canh-bao-lua-dao-mua-nha-o-xa-hoi-duoi-danh-nghia-suat-noi-bo-suat-ngoai-giao-103250626114856713.htm) | Bài báo HTML, ảnh, đôi khi PDF | Theo lịch tòa soạn/sự kiện | P1 / R3 | Trang báo công khai; dùng để phát hiện/đối chiếu, không thay văn bản gốc | Backfill theo từ khóa/chuyên mục; incremental theo bài mới nếu cơ chế truy cập cho phép | Nội dung thứ cấp, có thể diễn giải; cần liên kết về cơ quan/văn bản gốc. **Đã kiểm chứng thực tế** |
| PRESS-02 | Báo Xây dựng | [batdongsan.baoxaydung.vn](https://batdongsan.baoxaydung.vn/) | Bài báo chuyên ngành; HTML/ảnh | Theo lịch tòa soạn | P1 / R3 | Trang công khai; kiểm tra điều khoản trước khi lưu nội dung dài | Backfill theo chuyên mục/từ khóa; incremental theo bài mới | Có thể đổi URL, paywall hoặc giới hạn tự động. **Đã kiểm chứng thực tế** qua bài về NOXH Hà Nội |
| PRESS-03 | VnExpress | [vnexpress.net](https://vnexpress.net/), [bài về Viglacera](https://vnexpress.net/viglacera-dat-muc-tieu-dau-tu-10-000-can-nha-o-xa-hoi-5047158.html) | Bài báo HTML, ảnh, video/nhúng | Theo lịch tòa soạn | P2 / R3 | Nguồn đối chiếu và discovery; lưu metadata, URL và đoạn bằng chứng trong phạm vi quyền sử dụng | Backfill theo từ khóa; incremental theo RSS/sitemap nếu được phép và xác minh | Không phải nguồn chính thức của dự án; nội dung có thể rút gọn/sửa. **Đã kiểm chứng thực tế** |
| PRESS-04 | Dân trí | [dantri.com.vn](https://dantri.com.vn/) | Bài báo HTML/ảnh | Theo lịch tòa soạn | P2 / R3 | Nguồn báo chí bổ trợ, tuân thủ điều khoản | Backfill/incremental theo chuyên mục/từ khóa nếu có cơ chế hợp lệ | Có thể trùng tin với báo khác; cần dedup cấp sự kiện. **Đã kiểm chứng thực tế** qua bài được khảo sát |
| PRESS-05 | Báo Đầu tư | [baodautu.vn](https://baodautu.vn/) | Tin doanh nghiệp, đầu tư, dự án; HTML/ảnh | Theo lịch tòa soạn | P2 / R3 | Nguồn đối chiếu; không coi bài báo là bằng chứng pháp lý cuối cùng | Backfill/incremental theo chuyên mục/từ khóa | Có thể ưu tiên góc nhìn doanh nghiệp. **Đã kiểm chứng thực tế** qua bài được khảo sát |
| PRESS-06 | An ninh Thủ đô | [anninhthudo.vn](https://anninhthudo.vn/) | Tin địa bàn, cảnh báo, bài HTML/PDF/ảnh | Theo lịch tòa soạn | P2 / R3 | Nguồn cảnh báo/phát hiện, kiểm chứng chéo với nguồn chính thức | Backfill/incremental theo từ khóa/chuyên mục | Nội dung báo chí vẫn là nguồn thứ cấp; URL/PDF có thể thay đổi. **Đã kiểm chứng thực tế** qua nội dung cảnh báo liên quan tài khoản Facebook NOXH |

**Quy tắc đọc trạng thái trong bảng:** cụm “Đã kiểm chứng thực tế” ở các nguồn cũ chỉ mô tả rằng URL/nội dung mẫu đã được quan sát qua một kênh kiểm tra; không đại diện cho `ACCESS-CHECKED` hoặc `POC-PASS`. Với nguồn Sở Xây dựng và Facebook, trạng thái direct fetch/quyền/PoC được ghi riêng ở các bảng entry point và Facebook feasibility. Trước khi kích hoạt, source record bắt buộc phải có đủ năm trường `DOC-CHECKED`, `URL-CHECKED`, `CONTENT-DIRECT`, `ACCESS-CHECKED`, `POC-PASS` với giá trị đạt/chưa đạt/không áp dụng và bằng chứng tương ứng.

## 3. Entry point đã xác minh hoặc được ghi nhận

Entry point được phân loại để không nhầm trang chủ với nơi chứa dữ liệu cần thu thập:

- **Homepage**: trang chủ của tên miền; dùng để xác minh chủ thể và tìm navigation.
- **Seed URL**: URL ban đầu để bắt đầu discovery/monitoring.
- **Listing URL**: chuyên mục, danh sách dự án, danh sách thông báo hoặc trang phân trang.
- **Detail URL**: trang một dự án, một thông báo hoặc một bài.
- **Attachment URL**: PDF/ảnh/tệp được liên kết từ detail; phải lưu URL thực tế sau khi quan sát, không tự đoán mẫu URL.

| Source ID | Loại entry point | URL | Mục đích | Trạng thái |
|---|---|---|---|---|
| GOV-HN-04 | Homepage | [Sở Xây dựng Hà Nội](https://soxaydung.hanoi.gov.vn/) | Xác minh tên miền và điều hướng | `URL-CHECKED`; direct fetch bằng công cụ khảo sát chưa đạt |
| GOV-HN-04 | Seed/listing | [Phát triển nhà ở](https://soxaydung.hanoi.gov.vn/phat-trien-nha-o) | Chuyên mục được nguồn tổng hợp dẫn để lấy thông báo NOXH | `URL-CHECKED` qua nguồn thứ cấp; `CONTENT-DIRECT` chưa đạt |
| GOV-HN-04 | Listing/category | [Nhà ở xã hội](https://soxaydung.hanoi.gov.vn/vi-vn/trang/nha-o-xa-hoi/536304) | Trang chuyên mục theo hướng dẫn chính thức của Hà Nội | `URL-CHECKED` qua hướng dẫn/cổng liên quan; direct fetch chưa đạt |
| GOV-HN-04 | Listing/detail | [Danh mục đề xuất dự án NOXH](https://soxaydung.hanoi.gov.vn/vi-vn/tin/cong-khai-thong-tin-de-xuat-du-an-dau-tu-xay-dung-nha-o-xa-hoi-tren-dia-ban-thanh-pho-ha-noi/785153-657895-400529) | Danh sách/đợt công bố dự án tiềm năng | `URL-CHECKED` qua kết quả chỉ mục; direct fetch chưa đạt |
| GOV-HN-04 | Detail | [Kế hoạch tiếp nhận hồ sơ HH-02A](https://soxaydung.hanoi.gov.vn/phat-trien-nha-o/cong-bo-cong-khai-ke-hoach-tiep-nhan-ho-so-dang-ky-mua-noxhcan-ho-cho-thue-chuyen-ban-thuoc-du-an-khu-noxh-tai-o-dat-hh-02a-thuoc-nhom-nha-o-dong-nam-duong-to-huu-phuong-dai-mo-dot-1-2661261109102629878.htm) | Mẫu URL bài chi tiết của Sở | `URL-CHECKED` qua kết quả chỉ mục; direct fetch chưa đạt |
| GOV-HN-04 | Sitemap/RSS | Chưa xác định URL công khai | Không tự giả định có feed; cần kiểm tra thủ công/PoC trước khi dùng | `UNVERIFIED` |
| GOV-HN-01 | Detail | [Công bố dự án NOXH đợt 1](https://hanoi.gov.vn/chi-dao-cua-ubnd-thanh-pho-ha-noi/cong-bo-thong-tin-du-an-duoc-xac-dinh-dau-tu-xay-dung-nha-o-xa-hoi-dot-1-4260106090701766.htm) | Bằng chứng công bố cấp thành phố | `CONTENT-DIRECT` đã đạt qua trang/metadata khảo sát |
| INV-HUD-01 | Listing | [HUD — thông tin](https://hud.com.vn/thong-tin.html) | Danh sách thông báo chủ đầu tư | `CONTENT-DIRECT` đã đạt qua chỉ mục/trang |
| INV-HUD-01 | Detail | [HUD — thông báo CT-05/CT-06](https://www.hud.com.vn/thong-tin/thong-bao-to-chuc-boc-tham-can-ho-chung-cu-nha-o-xa-hoi-tai-du-an-nha-o-xa-hoi-ct-05-ct-06-thuoc-khu-do-thi-moi-thanh-lam---dai-thinh-2-xa-quang-minh-ha-noi-dot-1-996.html) | Mẫu thông báo dự án/đợt | `URL-CHECKED`; nội dung đã được chỉ mục; PoC thu thập chưa chạy |
| INV-VIG-02 | Homepage/listing | [Cổng NOXH Viglacera](https://nhaoxahoiviglacera.vn/), [tin tức](https://nhaoxahoiviglacera.vn/tin-tuc-moi/), [hồ sơ](https://nhaoxahoiviglacera.vn/ho-so/) | Danh mục dự án, thông báo, hồ sơ | `CONTENT-DIRECT` đã đạt; trang có navigation thực tế |
| INV-VIG-02 | Detail | [Thông báo CT3 Kim Chung](https://nhaoxahoiviglacera.vn/cong-bo-cong-khai-ke-hoach-tiep-nhan-ho-so-dang-ky-mua-thue-thue-mua-nha-o-xa-hoi-tai-toa-nha-ct3-thuoc-du-an-dau-tu-xay-dung-khu-nha-o-xa-hoi-tai-o-dat-ct3-ct4-thuoc-kdtm-kim-chung-xa-kim-chung/) | Mẫu thông báo có thông tin dự án/đợt | `CONTENT-DIRECT` đã đạt |
| INV-VIG-02 | Attachment | Không cố định; liên kết tải được trong detail nếu có | Lưu URL tệp thực tế, hash và trang | `UNVERIFIED` cho RSS/sitemap; không bịa URL attachment |
| INV-HANDICO-01 | Homepage/listing | [HANDICO](https://handico.com.vn/) | Danh mục dự án và tin | `CONTENT-DIRECT` đã đạt qua trang điều hướng |
| INV-HANDICO-01 | Detail | [Dự án CT3 Kim Chung/Thăng Long Green City](https://handico.com.vn/vi/du-an-dau-tu/du-an-nha-o-xa-hoi-ct3-kim-chung-dong-anh-ha-noi-thang-long-green-city-diem-nhan-vuot-troi-trong-phan-khuc-nha-o-xa-hoi-ns1840.html) | Trang dự án của chủ đầu tư | `CONTENT-DIRECT` đã đạt |

Không có RSS/sitemap nào trong bảng được coi là đã xác minh nếu chưa có URL thực tế và kiểm tra trực tiếp. Phân trang của listing phải được ghi như một URL/parameter quan sát được trong từng lần chạy; không tự đoán số trang.

## 4. Source Discovery ngoài Facebook

Các công cụ tìm kiếm bên ngoài chỉ là kênh phát hiện URL/tiêu đề/snippet được lập chỉ mục, không phải nguồn bằng chứng thay thế. Chỉ mục không đầy đủ, có thể trễ, có thể hiển thị bản xem trước khác nội dung hiện tại và không chứng minh quyền đọc Facebook.

| Kênh | URL/tài liệu | Có thể dùng | Không được suy ra |
|---|---|---|---|
| Google Search | [How Google Search works](https://developers.google.com/search/docs/fundamentals/how-search-works?rd=1) | Tìm URL Fanpage/Group/bài đã được lập chỉ mục, tên dự án, liên kết từ website | Không có danh mục toàn bộ web; kết quả/snippet không phải bản ghi nội dung hiện tại |
| Bing Search/Webmaster | [Bing Webmaster API](https://learn.microsoft.com/en-us/bingwebmaster/) và [Webmaster Guidelines](https://www.bing.com/webmasters/help/webmaster-guidelines-30fba23a?trk=public_post_comment-text) | Discovery các URL web; API Webmaster chủ yếu cho website đã đăng ký/quản lý | Không dùng Webmaster API để đọc nội dung Facebook tùy ý; không coi URL được index là quyền thu thập |
| Liên kết từ website đã xác minh | Ví dụ [Viglacera Official Facebook](https://viglacera.com.vn/storage/documents/1-faq-quy-che-boc-tham-online.pdf#page=1) | Kiểm chứng quan hệ giữa chủ thể và URL social | Không chứng minh permission Graph API hoặc quyền lưu media/bài viết |
| Nhập liệu thủ công | URL, screenshot, PDF hoặc link do người dùng/chủ nguồn cung cấp | Tạo Source Item có provenance và đưa vào review | Không được coi là bằng chứng chính thức nếu chưa đối chiếu; không nhận mật khẩu/token cá nhân |

Với kết quả tìm kiếm trỏ đến Facebook nhưng direct content bị chặn, lưu kết quả ở tầng discovery gồm query, URL, title/snippet, thời điểm kiểm tra và trạng thái `INDEXED_ONLY`; không trích xuất/hiển thị snippet như nội dung đã xác minh.

## 5. Đánh giá theo nhóm định dạng

| Nhóm | Ví dụ nguồn | Đặc điểm thu thập | Phù hợp backfill | Phù hợp incremental | Mức phức tạp ban đầu |
|---|---|---|---|---|---|
| API có tài liệu | Meta Graph API khi có quyền; các API khác chưa xác minh | Có cursor/ID nếu quyền và endpoint hỗ trợ; phụ thuộc token, review và rate limit | Có điều kiện | Có điều kiện, cần lưu cursor và trạng thái token | Cao |
| HTML tĩnh | Cổng Hà Nội, MOC, NHCSXH, báo chí | Có thể lưu URL, HTML snapshot, tiêu đề, ngày, liên kết | Tốt theo chuyên mục/thời gian | Tốt nếu có sitemap/RSS hoặc lịch polling hợp lý | Thấp–trung bình |
| HTML động | Một số cổng dự án/chủ đầu tư | Cần kiểm tra DOM, request và quyền truy cập; không tự động giả định cần browser automation | Có thể, sau PoC | Có thể, cần phát hiện thay đổi | Trung bình–cao |
| PDF có text layer | Văn bản, phụ lục, biểu mẫu | Tải tệp, hash, trích xuất text theo trang; giữ tệp gốc | Tốt | Tốt khi phát hiện URL/hash mới | Trung bình |
| PDF scan/ảnh scan | Văn bản cũ, biểu mẫu scan | Cần OCR; phải đánh dấu độ tin cậy vùng trích xuất và lưu trang ảnh | Có thể, chi phí cao hơn | Chỉ khi có tệp mới/thay thế | Cao |
| Facebook permission-bound | Fanpage/Group | Không được coi là HTML công khai để scraping; quyền, token, App Review và chính sách là điều kiện | Chưa cam kết | Chưa cam kết | Cao/không chắc chắn |
| Nhập liệu thủ công có provenance | Link, PDF, ảnh chụp do người dùng cung cấp | Dùng làm fallback; ghi người cung cấp, thời điểm, bằng chứng | Có | Có | Thấp về kỹ thuật, cao về kiểm soát |

## 6. Kết luận đăng ký nguồn

1. P0 ban đầu nên là cổng Hà Nội, tệp dữ liệu Hà Nội, Sở Xây dựng, Bộ Xây dựng, Cổng văn bản Chính phủ, NHCSXH và một đến hai cổng chủ đầu tư có thông tin NOXH rõ ràng.
2. Facebook vẫn là P0 cho **phát hiện** và theo dõi tín hiệu, nhưng chỉ kích hoạt tự động sau khi kiểm tra quyền truy cập cụ thể. Không coi việc URL công khai tồn tại là quyền thu thập.
3. Báo chí là P1/P2 cho discovery và đối chiếu, không thay thế nguồn pháp lý hoặc thông báo chính thức.
4. Nguồn chưa xác minh trực tiếp phải có trạng thái `candidate` và không được đưa vào lịch thu thập production.
5. Với mọi nguồn, hệ thống cần giữ URL, thời điểm thu thập, bản gốc/tệp gốc nếu được phép, hash, kết quả trích xuất và trạng thái truy cập. Không ghi đè bản cũ khi trang hoặc tệp thay đổi.

## 7. Danh sách kiểm tra trước khi kích hoạt nguồn

- Xác nhận tên miền/chủ thể vận hành và URL canonical.
- Đọc điều khoản sử dụng, robots/chính sách công khai và yêu cầu quyền truy cập phù hợp.
- Xác định được phương thức dừng nguồn, giới hạn tốc độ và cách xử lý lỗi.
- Kiểm tra backfill nhỏ, incremental nhỏ và hành vi khi nội dung bị sửa/xóa.
- Xác nhận nội dung có thể lưu/hiển thị ở mức nào; tách metadata, trích xuất và văn bản gốc.
- Gán owner vận hành, lịch giám sát và chi phí dự kiến.

## 8. Tài liệu tham chiếu chính đã kiểm tra

- [Cổng Hà Nội — công bố danh mục dự án NOXH](https://hanoi.gov.vn/chi-dao-cua-ubnd-thanh-pho-ha-noi/cong-bo-thong-tin-du-an-duoc-xac-dinh-dau-tu-xay-dung-nha-o-xa-hoi-dot-1-4260106090701766.htm) — kiểm tra 15/12/2026.
- [Hỏi đáp Hà Nội về NOXH](https://hanoi.gov.vn/hoi-dap-truc-tuyen/nha-o-xa-hoi-6034) — kiểm tra 15/12/2026.
- [Bộ Xây dựng — hỏi đáp](https://moc.gov.vn/vn/pages/ChiTietHoiDap.aspx?chID=9470) — kiểm tra 15/12/2026.
- [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/) — kiểm tra 15/12/2026.
- [Hướng dẫn CSDL văn bản pháp luật Trung ương](https://vbpl.moj.gov.vn/huongdan/csdlvbpltrunguong.htm) — kiểm tra 15/12/2026.
- [NHCSXH — lãi suất cho vay](https://vbsp.org.vn/gioi-thieu/lai-suat-cho-vay.html) — kiểm tra 15/12/2026.
- [HUD](https://hud.com.vn/) và [Cổng NOXH HUD](https://noxh.hud.com.vn/) — kiểm tra 15/12/2026.
- [Viglacera](https://viglacera.com.vn/) và [Cổng NOXH Viglacera](https://nhaoxahoiviglacera.vn/) — kiểm tra 15/12/2026.
- [Thông báo chính thức của Viglacera dẫn tới Facebook Official](https://viglacera.com.vn/storage/documents/1-faq-quy-che-boc-tham-online.pdf#page=1) — kiểm tra 15/12/2026.
- [Tài liệu có liên kết Group Pháp Vân–Tứ Hiệp](https://huggingface.co/datasets/CDS-AI/HUST_CHATBOT/blame/refs%2Fpr%2F5/CTSV_SoTaySV.md) — kiểm tra 15/12/2026; chỉ là bằng chứng URL được dẫn, không phải xác nhận quyền Group.
- [Bài phát hiện Group theo dự án CT3 Kim Chung](https://www.thongtinnoxh.com/tin-tuc/ct3-kim-chung-nhieu-nguoi-xon-xao-nghi-lua-dao-sau-khi-coc-tien) — kiểm tra 15/12/2026; không có URL Facebook trực tiếp trong kết quả khảo sát.
- [Meta Page reference v27.0](https://developers.secure.facebook.com/docs/graph-api/reference/page/) và [Page Feed v27.0](https://developers.secure.facebook.com/docs/graph-api/reference/page/feed/) — kiểm tra 15/12/2026.
- [Meta `/user/groups` — tính năng bị loại sau Graph API v3.2](https://developers.facebook.com/docs/graph-api/reference/user/groups/) — kiểm tra 15/12/2026.
- [Meta Content Library/API](https://developers.facebook.com/documentation/meta-content-library) — kiểm tra 15/12/2026; môi trường truy cập có kiểm soát cho nhà nghiên cứu đủ điều kiện.
- [Google Search Central — How Search works](https://developers.google.com/search/docs/fundamentals/how-search-works?rd=1) và [Bing Webmaster API](https://learn.microsoft.com/en-us/bingwebmaster/) — kiểm tra 15/12/2026.
- [Group NOXH/chung cư Hà Nội — URL candidate](https://www.facebook.com/groups/186703868391489) — kiểm tra URL 15/12/2026; direct content/access chưa đạt.
- [Group Pháp Vân–Tứ Hiệp — URL candidate](https://www.facebook.com/groups/616951003253188) — kiểm tra URL 15/12/2026; link được tham chiếu trong tài liệu chỉ mục, không phải quyền Group.
- [Báo Đầu tư — bài tham chiếu fanpage](https://amp.baodautu.vn/talkshow-bao-mat-thong-tin-cho-game-ung-dung-blockchain-thach-thuc--giai-phap-hieu-qua-d166117.html) — kiểm tra 15/12/2026; URL Facebook được bài báo dẫn nhưng identity/access hiện tại chưa đạt.
- [HANDICO/Viglacera — website dự án CT3 Kim Chung](https://viglacera.com.vn/en/blog/trung-tam-an-ninh-mang-quoc-gia-giam-sat-boc-tham-truc-tuyen-nha-o-xa-hoi-ct3-kim-chung) và [ct3kimchung.com](https://ct3kimchung.com/) — kiểm tra 15/12/2026; URL website candidate, không suy ra Fanpage.
