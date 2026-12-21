# Risks

### [RISK-001] Cấu trúc `FB_PUBLIC_LOAD_DATA_` không có tài liệu chính thức — MONITORING
- Google có thể đổi chỉ số mảng bất kỳ lúc nào → parser hỏng đồng loạt cho 40–50 user.
- **Giảm thiểu:** truy cập an toàn `_safe_get`, log cảnh báo khi bỏ qua phần tử; test với HTML form thật đã lưu (fixtures); CI chạy test parser; phát hành bản sửa nhanh qua cơ chế cập nhật.

### [RISK-002] Chỉ số `item[5]` (điều hướng section) và `row[11]` (checkbox grid) — RESOLVED 2026-12-21
- `item[5]` của Page Break = điều hướng của trang trước nó: **đã xác nhận** trên form thật (CONF-001).
- `row[11]`: grid trắc nghiệm có `[0]`, **checkbox grid có `[1]`** — **đã xác nhận** trên Form Test QA Suite v0.2 (gửi thật thành công 10/10 HTTPX + 2/2 Playwright cho cả Checkbox Grid, Dropdown rẽ nhánh, Date, Time).

### [RISK-003] Form yêu cầu thu thập email (`emailAddress`) — FIXED 2026-12-21
- Đã xác nhận trên form thật: `raw_data[1][10][6]` = `1` (không thu thập), `2` (đã xác minh — yêu cầu đăng nhập → báo `FormRequiresLoginError` kèm hướng dẫn đổi cài đặt), `3` (người trả lời nhập → `EmailCollectionMode.RESPONDER_INPUT`).
- Đã bổ sung `services/spss/email_gen.py` (tự sinh email tiếng Việt không trùng hoặc dán danh sách riêng), thẻ `EmailConfigCard.tsx`, gửi `emailAddress` ở cả HTTPX lẫn Playwright prefill URL, và cột `Email` khi xuất Excel/CSV. Đã chạy thật 12/12 thành công trên Form Test bật thu thập email.

### [RISK-004] Chưa chốt mô hình triển khai cho 40–50 user — RESOLVED 2026-11-02 (Electron: SPEC-019)
- Người dùng chọn **ứng dụng desktop**. Xem SPEC-008.

### [RISK-005] Windows SmartScreen chặn file .exe chưa ký số — OPEN
- Bộ cài không có chứng chỉ code-signing sẽ hiện cảnh báo "Windows protected your PC" cho cả 40–50 user, và có thể bị antivirus nghi ngờ (đặc biệt app tự tải bản cập nhật).
- **Giảm thiểu:** hướng dẫn "More info → Run anyway" trong tài liệu; cân nhắc mua chứng chỉ code-signing hoặc dùng Azure Trusted Signing.

### [RISK-012] Bản cài chưa có nút tải Chromium cho trình duyệt dự phòng — FIXED 2026-11-03
- `services/browser_installer.py` chạy driver Node đi kèm Playwright: `install --only-shell chromium` (Chrome Headless Shell ~118 MB, đủ vì app luôn chạy ẩn), đọc tiến độ từ dòng xuất, kiểm tra cài xong bằng file `INSTALLATION_COMPLETE` ở các "Install location" của `--dry-run`.
- API `GET /system/browser`, `POST /system/browser/install`; mục **Trình duyệt dự phòng** trong Cài đặt có nút tải + thanh tiến độ.
- Đã kiểm thật: tải bằng Python (29 giây) và bằng **bản .exe đóng gói** vào thư mục trống (~17 giây) → `installed: true`.
- Subprocess chạy trong luồng riêng (`asyncio.to_thread` + `Popen`) vì vòng lặp của uvicorn trên Windows có thể không hỗ trợ subprocess async; `CREATE_NO_WINDOW` để không bật cửa sổ đen.

### [RISK-006] Dung lượng bộ cài khi kèm Python + Playwright Chromium — OPEN
- PyInstaller backend (~80–150MB) + Chromium (~150MB+) làm bộ cài và mỗi lần cập nhật rất nặng.
- **Giảm thiểu:** không đóng gói Chromium vào bộ cài; tải Chromium lần đầu khi user bật Playwright Fallback; cập nhật khác biệt (differential) nếu framework hỗ trợ.

### [RISK-007] Models đang dùng kiểu riêng của PostgreSQL (`JSONB`, `UUID`) — FIXED 2026-11-02
- Đã đổi sang `JSON`, `Uuid` của SQLAlchemy 2.0; `server_default` dùng `'[]'` và `true()`; bỏ bảng `users` (SPEC-011). Test `tests/test_database.py` kiểm tra giá trị mặc định, JSON và xóa dây chuyền.
- **Bẫy SQLite cần nhớ:**
  - Khóa ngoại mặc định TẮT → phải `PRAGMA foreign_keys=ON` ở mỗi kết nối (`_apply_sqlite_pragmas` trong `core/database.py`), nếu không `ON DELETE CASCADE` âm thầm không chạy.
  - Chỉ cột `INTEGER PRIMARY KEY` mới tự tăng → `BigInteger().with_variant(Integer, "sqlite")` cho `submission_logs.id`.
  - DB `:memory:` cần `StaticPool`, nếu không mỗi kết nối là một DB rỗng riêng.
  - Biến môi trường `DATA_DIR=` rỗng bị Pydantic hiểu thành thư mục hiện tại → không để rỗng trong `.env`.

### [RISK-009] Nhận biết gửi thành công — VERIFIED & FIXED 2026-11-03
- Kiểm chứng trên form thật của người dùng (người dùng đồng ý gửi thử; 2 phản hồi ghi rõ "Phản hồi thử nghiệm từ Auto-Form" để xóa):
  - Thành công → **200**, trang xác nhận VẪN có `FB_PUBLIC_LOAD_DATA_` (danh sách câu hỏi rỗng) nhưng KHÔNG có ô ẩn `fbzx`/`pageHistory`.
  - Bị từ chối (gửi thiếu câu bắt buộc — Google không lưu gì) → **400**, trả lại trang form CÓ các ô ẩn đó + "Câu hỏi bắt buộc".
- Cách nhận biết cũ dựa vào câu xác nhận tiếng Việt/Anh → sai nếu chủ form tự đổi câu xác nhận (BUG-007). Nay: 200 và không có ô ẩn của form = thành công.

### [RISK-010] Trình duyệt dự phòng — VERIFIED 2026-11-03
- Đã gửi 1 phản hồi thật qua Playwright trên form 10 trang có rẽ nhánh: link điền sẵn giữ giá trị qua các trang, nút "Tiếp"/"Gửi" tiếng Việt bấm được → SUCCESS.

### [RISK-011] `fbzx` dùng chung cho mọi lần gửi — MONITORING
- Token lấy một lần lúc phân tích form. Nếu Google bắt đầu kiểm tra token theo phiên, mọi lần gửi sẽ lỗi → khi đó tải lại form trước mỗi phản hồi.

### [RISK-008] Thay đổi schema giữa các phiên bản phát hành — MITIGATED 2026-12-21
- `core/database.py` tự động sao lưu nguyên vẹn file SQLite qua `sqlite3.backup()` (an toàn với WAL) thành `auto_form.db.bak.<timestamp>` (giữ tối đa 3 bản gần nhất) **trước khi** chạy `ALTER TABLE ADD COLUMN` (chỉ tạo khi thực sự thiếu cột). Cân nhắc thêm Alembic nếu sau này cần đổi kiểu cột hoặc tách/gộp bảng.

### [RISK-013] Gemini thường xuyên quá tải (503) — 2026-11-09 — MITIGATED
- **Quan sát:** 2026-11-03 và 2026-11-09 đều gặp `gemini-flash-latest` trả 503 sau 10–100 giây, có lúc cả `gemini-flash-lite-latest` cũng 503; vài chục giây sau lại bình thường (Lite trả lời ~4–8 giây).
- **Giảm thiểu:** `services/gemini_call.py` — chờ tối đa 45 giây mỗi model, 503 chuyển ngay model dự phòng (flash-latest → flash-lite-latest → gemini-3.1-flash-lite), mọi model quá tải thì chờ 10 giây đi lại cả chuỗi một lần; phân loại câu tự luận lỗi không chặn soát; màn Soát logic có nút Thử lại.
- **Còn lại:** nếu Google quá tải kéo dài, người dùng phải bấm Thử lại sau ít phút (thông báo đã nói rõ).
- **Tái diễn 2026-11-25 (bản 0.1.1):** từ 21:05 đến 22:13 mọi lần gọi đều thất bại (Soát logic + sinh câu tự luận báo "Gemini đang quá tải"); log `%APPDATA%\Auto-Form\logs\main.log` cho thấy cả 3 model trong chuỗi trả **503 thật**, nhanh (1–4 giây), không phải do quá giờ chờ. Đổi key không giúp (503 là quá tải của model, không phải của key). Gọi thử lúc đó: `gemini-3.5-flash-lite` OK ~1,5 giây, `gemini-3.5-flash` OK nhưng chậm (16–27 giây với câu lệnh nhỏ, **48 giây** khi đọc form 53 câu). Google cũng gợi ý trong lỗi 404 của `gemini-2.5-flash-lite` là nên dùng `gemini-3.5-flash-lite`.
- **Xử lý 2026-11-25 (theo yêu cầu người dùng):** `gemini_call.MODEL_CHAIN` = 3.5-flash-lite (chính, `PRIMARY_MODEL` = `config.GEMINI_MODEL`) → 3.5-flash → flash-latest → flash-lite-latest → 3.1-flash-lite (dự phòng). Model cấu hình khác (VD `.env` cũ còn flash-latest) vẫn được thử trước rồi đi qua đủ chuỗi. `MODEL_TIMEOUTS` cho 3.5-flash chờ 90 giây (giới hạn chung 45 giây sẽ cắt ngang nó); `TOTAL_BUDGET` 150 giây cho mỗi lần `generate_json` để không vượt thời gian giao diện chờ (Soát logic 300 giây, sinh câu tự luận 180 giây). Đo thật sau khi sửa: 3.5-flash-lite 503 → 3.5-flash đọc xong form 53 câu trong 40 giây.
- **Cập nhật 2026-12-19:** Đo thật cho thấy khi `gemini-3.5-flash-lite` chớp 503, `gemini-3.5-flash` và `gemini-flash-latest` treo > 44s ăn cạn budget, trong khi `gemini-flash-lite-latest` (~1,4s) và `gemini-3.1-flash-lite` (~1,1s) rất nhanh. Đổi thứ tự `MODEL_CHAIN` đẩy toàn bộ model Lite nhanh lên trước: `3.5-flash-lite` → `flash-lite-latest` → `3.1-flash-lite` → `3.5-flash` → `flash-latest`.
- **Bài học:** chuỗi model dự phòng phải được rà lại khi Google ra model mới — model cũ bị dồn tải/ngừng dần. Khi chọn model chậm làm dự phòng phải đo thời gian với câu lệnh THẬT (cả form), không chỉ câu lệnh nhỏ.
