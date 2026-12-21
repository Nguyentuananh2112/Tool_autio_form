# Nhật ký thay đổi

Mỗi bản phát hành cần một mục `## [X.Y.Z]` ở đây — nội dung mục này hiện trong hộp thoại "Có phiên bản mới" của app.
Viết bằng lời thường cho người dùng, mỗi dòng một thay đổi.

## [0.2.0] - 2026-12-21

- Hỗ trợ Form bật "Thu thập email (Người trả lời nhập)": tự sinh email tiếng Việt tự nhiên không trùng nhau (tùy chỉnh đuôi @gmail.com / đuôi trường) hoặc dán danh sách email riêng; tự phát hiện và hướng dẫn rõ nếu form đang yêu cầu đăng nhập Google.
- Tự đọc và tuân thủ quy tắc kiểm tra dữ liệu của Google Form (Checkbox chọn ít nhất/tối đa/đúng N mục, câu nhập Số trong khoảng, độ dài tối thiểu/tối đa ký tự, Email/URL), giảm mạnh lỗi từ chối lúc gửi.
- Xuất dữ liệu SPSS chuyên sâu: file Excel thêm Sheet 3 "Codebook & Thống kê" (quy ước mã số, trung bình, độ lệch chuẩn, Cronbach's Alpha thực tế) và thêm nút "Xuất SPSS (.sav)" giữ nguyên nhãn tiếng Việt UTF-8 mở thẳng bằng IBM SPSS.
- Chia sẻ cấu hình trong nhóm: thêm nút "Xuất cấu hình" và "Nhập cấu hình" (.json), tự so khớp thông minh kể cả khi nạp từ bản sao form sang form gốc khác entry_id (không bao giờ xuất proxy hay API key).
- Thêm tùy chọn "Tránh gửi giờ khuya (00:00 – 06:00)" trong chế độ Rải đều tự nhiên; nâng cấp nút sinh hàng loạt câu tự luận bằng Gemini có nút Dừng an toàn.
- Cập nhật Tour hướng dẫn & Trang Hướng dẫn khớp đầy đủ tính năng mới, kiểm chứng thực tế Checkbox Grid / Dropdown rẽ nhánh / Date / Time, và tự động sao lưu cơ sở dữ liệu trước khi nâng cấp phiên bản.

## [0.1.4] - 2026-12-19

- Sửa lỗi tự cập nhật: sau khi bấm "Để sau" hoặc đóng hộp thoại có bản mới, mục Cài đặt vẫn luôn hiển thị bản cập nhật và nút "Kiểm tra cập nhật ngay" mở lại ngay hộp thoại thay vì báo nhầm "đang dùng phiên bản mới nhất".
- Bao gồm toàn bộ nâng cấp mới nhất từ bản 0.1.3: Cấu hình nhanh từ Google Sheet / Excel / CSV hoặc AI (3 mức dữ liệu, gợi ý nhóm SPSS, khóa câu nhạy cảm, ví dụ câu tự luận bám bối cảnh thật), tối ưu toàn diện cho laptop 12–16 inch kèm chế độ tối mới, bổ sung 2 key Gemini chính tự hồi phục, và sửa lỗi trình duyệt dự phòng trên form nhiều trang.

## [0.1.3] - 2026-12-19

- **Cấu hình nhanh từ Google Sheet / Excel / CSV hoặc AI:** tự động đọc dữ liệu khảo sát có sẵn (cả 3 trường hợp: bảng trống chưa có người điền, ít người điền cần làm mượt tỷ lệ, hoặc đã đủ dữ liệu để phân tích trực tiếp trong vài giây không tốn lượt AI), tự gợi ý nhóm SPSS và khóa các câu hỏi định danh nhạy cảm để bạn tự chọn an toàn.
- **Sinh câu tự luận bám sát bối cảnh thật:** khi bạn dùng Google Sheet/Excel để cấu hình nhanh, AI sẽ tham khảo văn phong và bối cảnh thực tế từ các phản hồi cũ (đã lọc thông tin cá nhân) để viết bộ câu mới tự nhiên, không chép trùng nguyên văn.
- **Nút đặt tỷ lệ thông minh:** câu hỏi phân loại (giới tính, độ tuổi, nghề nghiệp…) không còn gợi ý "Hình chuông / Nghiêng về cao" vô nghĩa mà thay bằng các mức gợi ý hợp ngữ cảnh hơn; có nút Hoàn tác ngay nếu muốn quay lại.
- **Tối ưu toàn diện cho laptop 12–16 inch và chế độ tối mới:** sửa lỗi thanh kéo tỷ lệ bị co mất trên màn nhỏ, tự co giãn cỡ giao diện (hỗ trợ `Ctrl +/−/0`), gom gọn thẻ lưới SPSS, bổ sung thanh lọc nhanh câu cần xử lý, cố định thanh hành động dưới cùng ở hộp thoại và trang Soát logic, kèm chế độ tối "than + cam đào" dễ nhìn hơn.
- **Nâng cấp ổn định AI & độ tin cậy gửi form:** bổ sung 2 key Gemini chính có tự động chuyển dự phòng khi hết lượt và tự quay về dùng khi hồi hạn mức; ưu tiên model phản hồi nhanh; sửa lỗi trình duyệt dự phòng trên form nhiều trang có thể báo nhầm thành công khi Google phản hồi chậm.

## [0.1.2] - 2026-11-25

- Sửa lỗi bước Soát logic và tạo câu tự luận hay báo "Gemini đang quá tải": app chuyển sang dùng các model Gemini mới hơn (3.5), ổn định hơn, nên AI đọc câu hỏi thành công cả khi các model cũ đang quá tải. Nếu tất cả đều bận, app vẫn tự thử model khác trước khi báo lỗi.

## [0.1.1] - 2026-11-09

- Mở app lần đầu: app tự kiểm tra và tự tải trình duyệt dự phòng (một lần, chạy nền, có thanh tiến độ); bạn không cần vào Cài đặt. Lần mở sau dùng ngay. Mất mạng lúc tải thì có nút Thử lại và lần mở sau app tự thử lại.

## [0.1.0] - 2026-11-03

- Bản đầu tiên: phân tích Google Form công khai (nhiều trang, rẽ nhánh, câu lưới, Mục khác).
- Đặt tỷ lệ đáp án, nhóm tương quan SPSS có kiểm tra thử Cronbach's Alpha, sinh câu tự luận bằng Gemini, nhập dữ liệu từ Excel/CSV.
- Gửi theo lịch "Rải đều tự nhiên" hoặc "Tốc độ tối đa", tạm dừng / tiếp tục, tự giãn nhịp khi Google giới hạn.
- Theo dõi chiến dịch trực tiếp và xuất dữ liệu ra Excel cho SPSS.
- Chế độ tập dùng với form mẫu và tour hướng dẫn cho người mới.
- Bước Soát logic bắt buộc trước khi chạy: AI đọc toàn bộ câu hỏi để câu trả lời của mỗi người khớp nhau (các câu đánh giá "sàn sàn" nhau, tuổi – nghề nghiệp hợp lý, ô "Không có…" không chọn kèm ô khác…), soát thử 200 phản hồi trong máy trước khi gửi.
- App có sẵn key Gemini chung; hết lượt thì app hỏi bạn dán API key riêng rồi chạy tiếp.
- Thông báo khi chiến dịch kết thúc (trong app và thông báo Windows): gửi thành công bao nhiêu, lỗi bao nhiêu, lý do và cách xử lý; nút "Gửi lại phản hồi lỗi" gửi lại đúng các phản hồi đó.
- Câu trả lời tự luận do AI tạo giờ giống người thật gõ: ngắn dài khác nhau, có người viết tắt, gõ không dấu, không viết hoa, không chấm câu, thỉnh thoảng gõ sai — mỗi người một kiểu.
- Nút "Tạo thêm phản hồi" ở trang chiến dịch và thông báo hoàn tất: quay về Cấu hình của form đó (giữ nguyên cài đặt) để chạy thêm đợt mới.
- Hỗ trợ câu hỏi "Đánh giá" (sao); form có câu app chưa điền được thì báo ngay thay vì gửi rồi lỗi.
