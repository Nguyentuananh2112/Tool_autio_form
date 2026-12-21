/** Nội dung trang Hướng dẫn (artboard 10). Sửa chữ ở đây, không cần đụng component. */

export interface FeatureHelp {
  title: string;
  when: string;
  how: string;
  to: string;
  cta: string;
  keywords: string;
}

export const FEATURES: FeatureHelp[] = [
  { title: 'Phân tích form', when: 'mọi lần bắt đầu với một Google Form mới.', how: 'dán link chia sẻ (nút Gửi → biểu tượng liên kết). Không dùng link /edit.', to: '/forms', cta: 'Phân tích form', keywords: 'link url edit dán' },
  { title: 'Tự cấu hình nhanh từ Google Sheet / Excel / AI', when: 'form dài hàng chục câu và bạn không muốn kéo tỷ lệ thủ công từng câu.', how: 'bấm “Tự cấu hình nhanh” ngay đầu trang Cấu hình → dán link Google Sheet câu trả lời (công khai) hoặc tải Excel/CSV, hoặc để AI gợi ý. Bảng đủ dữ liệu (≥50 dòng) chạy trong vài giây không tốn lượt AI; bảng ít dữ liệu tự làm mượt tỷ lệ; tự gợi ý nhóm SPSS và khóa câu nhạy cảm để bạn tự chọn.', to: '/forms', cta: 'Mở cấu hình', keywords: 'cấu hình nhanh sheet google sheet excel csv ai tự động gợi ý bayesian nhạy cảm hoàn tác' },
  { title: 'Chế độ tập dùng', when: 'bạn mới dùng app và muốn thử mà không gửi gì ra ngoài.', how: 'bấm “Thử với form mẫu” ở Tổng quan. Mọi lần gửi trên form mẫu chỉ là mô phỏng.', to: '/', cta: 'Mở Tổng quan', keywords: 'thử demo mẫu tập' },
  { title: 'Tỷ lệ đáp án & lọc nhanh', when: 'muốn kiểm soát bao nhiêu % chọn mỗi đáp án hoặc rà nhanh form dài.', how: 'kéo thanh trượt, hoặc dùng nút gợi ý thông minh theo từng loại câu hỏi (câu thang đo có Hình chuông / Nghiêng về cao; câu phân loại có gợi ý thực tế hơn). Với form dài, dùng dải lọc “Cần xử lý / Tự luận / Rẽ nhánh” và gom gọn lưới SPSS.', to: '/forms', cta: 'Mở cấu hình', keywords: 'phần trăm % thanh trượt lọc nhanh cần xử lý gom gọn lưới' },
  { title: 'Rẽ nhánh', when: 'form chuyển trang khác nhau theo câu trả lời.', how: 'app tự nhận. Tỷ lệ ở câu rẽ nhánh quyết định bao nhiêu phản hồi đi vào mỗi nhánh — xem ô “Đường đi dự kiến”.', to: '/forms', cta: 'Xem đường đi', keywords: 'nhánh trang section' },
  { title: 'Nhóm tương quan SPSS', when: 'nhiều câu thang đo cùng đo một yếu tố (VD: các hàng của một câu lưới).', how: 'tab Nhóm tương quan SPSS → Tạo nhóm (hoặc dùng gợi ý sẵn từ Cấu hình nhanh), đặt điểm trung bình và mức tương quan, bấm Kiểm tra thử Alpha.', to: '/forms', cta: 'Tạo nhóm', keywords: 'alpha cronbach likert spss tương quan' },
  { title: 'Câu tự luận & Gemini', when: 'form có câu hỏi viết tự do bắt buộc.', how: 'bấm “Sinh X câu tự luận bằng Gemini” ngay trên cảnh báo thiếu để sinh một lượt cho tất cả câu trống (có nút Dừng an toàn), hoặc chỉnh ngữ cảnh riêng từng câu. Khi đã dùng Google Sheet ở Cấu hình nhanh, Gemini tự tham khảo văn phong thật (đã lọc PII) để viết câu mới không trùng. Mỗi người điền có kiểu gõ riêng (viết tắt, không dấu, không chấm câu…).', to: '/settings', cta: 'Nhập Gemini key', keywords: 'ai gemini tự luận key hàng loạt dừng bối cảnh sheet' },
  { title: 'Nhập từ Excel / CSV', when: 'bạn đã có bảng dữ liệu, mỗi dòng là một người trả lời.', how: 'tab Nhập từ Excel / CSV → kéo thả file, kiểm tra cột được ghép với câu nào, sửa chỗ màu cam, rồi bấm Dùng các dòng này.', to: '/forms', cta: 'Nhập file', keywords: 'excel csv file bảng' },
  { title: 'Soát logic', when: 'trước MỌI lần chạy dữ liệu tự sinh — app bắt buộc bước này để câu trả lời của một người khớp nhau.', how: 'bấm “Tiếp: Soát logic”. AI đọc toàn bộ câu hỏi; xem nhóm câu cùng thái độ, ràng buộc NẾU…THÌ, ô “Không có…”; sửa nếu cần, chỉnh độ đồng đều, rồi bấm Xác nhận & chạy. Hết lượt AI thì dán API key riêng.', to: '/forms', cta: 'Mở cấu hình', keywords: 'logic mâu thuẫn khớp nhất quán soát ai thái độ ràng buộc' },
  { title: 'Cách gửi', when: 'trước khi chạy (bước Cấu hình).', how: '“Rải đều tự nhiên” giãn cách trong số phút bạn chọn; “Tốc độ tối đa” gửi nhanh nhất. Luôn gửi thử 1 phản hồi trước.', to: '/forms', cta: 'Thiết lập chạy', keywords: 'tốc độ rải đều lịch' },
  { title: 'Thông báo kết thúc & Gửi lại phản hồi lỗi', when: 'chiến dịch chạy xong, gửi không thành công, hoặc app tự tạm dừng.', how: 'ở bất kỳ màn hình nào app cũng hiện hộp thoại (và thông báo Windows nếu bạn đang làm việc khác): số thành công / lỗi, lý do lỗi và cách xử lý. Bấm “Gửi lại X phản hồi lỗi” để gửi lại đúng các phản hồi đó, nội dung giữ nguyên.', to: '/campaigns', cta: 'Mở chiến dịch', keywords: 'thông báo hoàn tất lỗi gửi lại thất bại lý do' },
  { title: 'Theo dõi, tạm dừng, xuất dữ liệu', when: 'chiến dịch đang chạy hoặc đã xong.', how: 'mở Chiến dịch để xem tiến độ trực tiếp, bấm Tạm dừng / Tiếp tục, và Xuất dữ liệu ra Excel cho SPSS.', to: '/campaigns', cta: 'Mở chiến dịch', keywords: 'tạm dừng xuất export spss tiến độ' },
  { title: 'Cỡ giao diện & Chế độ tối (Laptop)', when: 'bạn dùng laptop 12–16 inch thấy giao diện hơi to hoặc muốn đổi giao diện sáng/tối.', how: 'vào Cài đặt → Giao diện để chọn Cỡ giao diện (Tự động / Nhỏ / Vừa / Lớn) và Chế độ sáng/tối, hoặc bấm nhanh Ctrl + / Ctrl − / Ctrl 0.', to: '/settings', cta: 'Chỉnh giao diện', keywords: 'cỡ giao diện zoom thu phóng laptop tối sáng dark mode ctrl' },
];

export const TERMS: { term: string; text: string }[] = [
  { term: 'Cronbach’s Alpha (α)', text: 'Độ nhất quán của một nhóm câu thang đo, từ 0 đến 1. Từ 0,7 trở lên thường được coi là đạt; trên 0,9 là rất cao.' },
  { term: 'Thang đo Likert', text: 'Câu chọn mức độ, VD 1 = Rất không đồng ý … 5 = Rất đồng ý.' },
  { term: 'Tương quan (r)', text: 'Mức các câu trong nhóm “đi cùng nhau”: người chọn cao ở câu này cũng có xu hướng chọn cao ở câu kia.' },
  { term: 'Làm mượt tỷ lệ (Bayesian)', text: 'Khi Google Sheet mới có ít phản hồi (< 50 dòng), app trộn nhẹ tỷ lệ thật với gợi ý hợp lý để tránh việc một đáp án chưa ai chọn bị gán cứng 0%.' },
  { term: 'Câu cần tự chọn (nhạy cảm)', text: 'Câu định danh/theo dõi (VD: “Bạn nhận khảo sát từ ai?”, mã sinh viên…) được Cấu hình nhanh giữ lại để bạn tự đặt tỷ lệ, tránh chọn nhầm.' },
  { term: 'Mục khác', text: 'Ô “Khác” cho người trả lời tự gõ; cần có danh sách câu trả lời mẫu nếu đặt tỷ lệ lớn hơn 0%.' },
  { term: 'Trình duyệt dự phòng', text: 'Khi form từ chối dữ liệu gửi trực tiếp, app mở một trình duyệt ẩn để điền và bấm Gửi giống người dùng. App tự tải một lần khi mở lần đầu.' },
];

export const FAQS: { q: string; a: string }[] = [
  { q: 'Vì sao link của tôi bị báo “link chỉnh sửa”?', a: 'Link có /edit chỉ dành cho người tạo form. Hãy mở form, bấm Gửi → biểu tượng liên kết → Sao chép, rồi dán link đó.' },
  { q: 'Google Sheet báo “đang ở chế độ riêng tư” khi Cấu hình nhanh?', a: 'Mở file Google Sheet → bấm Chia sẻ (Share) → đổi quyền truy cập chung sang “Bất kỳ ai có đường liên kết — Người xem”, hoặc tải file Excel (.xlsx/.csv) về máy rồi chọn mục Tải file.' },
  { q: 'Vì sao chiến dịch tự tạm dừng?', a: 'Google đang giới hạn số lần gửi hoặc từ chối liên tiếp do cấu hình form thay đổi. Xem lý do trong Nhật ký gửi, chờ một lúc rồi bấm Tiếp tục.' },
  { q: 'Nút Bắt đầu chạy bị mờ?', a: 'Còn câu chưa cấu hình xong (thường là câu tự luận bắt buộc chưa có câu trả lời mẫu hoặc câu nhạy cảm cần bạn xác nhận). Bấm lọc “Cần xử lý” hoặc xem ô “Kiểm tra trước khi chạy” bên phải.' },
  { q: 'Tắt app giữa chừng có mất dữ liệu không?', a: 'Không. Các phản hồi đã gửi được lưu lại; mở app và bấm Tiếp tục, app sẽ gửi tiếp phần còn lại.' },
  { q: 'File Excel đã chọn biến mất sau khi mở lại app?', a: 'Đúng vậy: file lớn không được lưu vào bản nháp. Hãy chọn lại file ở tab Nhập từ Excel / CSV.' },
];
