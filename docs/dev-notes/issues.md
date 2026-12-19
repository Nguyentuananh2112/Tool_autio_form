# Issues (môi trường / công cụ / vận hành)

### [ISS-001] winget lỗi mã 5, không có thông báo — 2026-11-02 — WORKAROUND
- **Hiện tượng:** `winget search/install` thoát với exit code 5, không in lỗi.
- **Cách xử lý:** Tải bộ cài chính thức từ python.org (kiểm tra chữ ký Authenticode của Python Software Foundation) và cài `/quiet InstallAllUsers=0 PrependPath=1`.
- **Bài học:** Trên máy này không dựa vào winget; cài phần mềm bằng installer chính thức + xác minh chữ ký.

### [ISS-002] Môi trường Python của dự án — 2026-11-02 — INFO
- Python 3.12.10 tại `%LOCALAPPDATA%\Programs\Python\Python312`.
- Terminal/VS Code đã mở trước khi cài chưa nhận PATH mới → phải mở lại.
- Môi trường ảo dự án: `backend/.venv`. Luôn gọi `backend\.venv\Scripts\python.exe`.
- In tiếng Việt từ Python trong Git Bash cần `PYTHONIOENCODING=utf-8`. Lưu ý: cờ `python -I` (isolated) **bỏ qua** biến môi trường này → dùng `-X utf8` thay thế khi cần `-I`.

### [ISS-003] Link `/edit` của Google Form trả về 401 — 2026-11-02 — OPEN
- **Hiện tượng:** Người dùng gửi link `docs.google.com/forms/d/<id>/edit`. Thử đổi sang `/d/<id>/viewform` → HTTP 401 (cần đăng nhập).
- **Nguyên nhân:** Link edit dùng ID nội bộ của chủ form, khác ID công khai `/d/e/<public_id>/viewform`; hoặc form chưa nhận phản hồi công khai.
- **Cách xử lý:** Parser từ chối link `/edit`. UI (Phase 4) phải hướng dẫn rõ: nút "Gửi" → biểu tượng liên kết → sao chép link.

### [ISS-005] Node.js 25 che mất `localStorage` của jsdom trong test — 2026-11-02 — WORKAROUND
- **Hiện tượng:** Vitest báo `localStorage.setItem is not a function`.
- **Nguyên nhân:** Node ≥ 25 có `localStorage` toàn cục (thiếu phương thức khi không bật `--localstorage-file`), đè lên bản của jsdom.
- **Cách xử lý:** `src/test/setup.ts` thay bằng `MemoryStorage` khi thiếu `setItem`. Không ảnh hưởng app thật (trình duyệt/webview có localStorage chuẩn).

### [ISS-006] Vite dev chỉ nghe `localhost` (IPv6) — 2026-11-02 — INFO
- `curl http://127.0.0.1:5173` thất bại; dùng `http://localhost:5173`. Proxy `/api`, `/ws` → `127.0.0.1:8765`.
- Kiểm tra giao diện thật: chạy backend (`DATA_DIR` tạm) + `npx vite`, rồi dùng Playwright (Chromium đã cài trong `backend/.venv`) để chụp màn hình.

### [ISS-007] Electron chạy như Node khi mở từ VS Code — 2026-11-03 — WORKAROUND
- **Hiện tượng:** `npx electron .` báo `Cannot read properties of undefined (reading 'registerSchemesAsPrivileged')`.
- **Nguyên nhân:** terminal của VS Code đặt `ELECTRON_RUN_AS_NODE=1` cho tiến trình con.
- **Cách xử lý:** `env -u ELECTRON_RUN_AS_NODE npx electron .` (hoặc đặt biến rỗng). Người dùng mở app bình thường không bị.

### [ISS-004] Heredoc dài chứa ký tự đặc biệt làm Bash tool lỗi parse — 2026-11-02 — WORKAROUND
- **Hiện tượng:** Một lệnh Bash tạo nhiều file bằng heredoc báo `unexpected EOF while looking for matching '`, không file nào được tạo.
- **Bài học:** Tạo/ghi file nội dung dài bằng công cụ Write, không dồn nhiều heredoc vào một lệnh shell.

### [ISS-008] Câu trả lời giữa các câu không logic với nhau (mọi form) — 2026-11-03 — FIXED (SPEC-020)
- **Phát hiện bởi:** người dùng + đo trên 100 phản hồi thật (bản sao form Tiki).
- **Nguyên nhân gốc:** bộ sinh tạo TỪNG CỘT độc lập; chỉ các câu trong cùng nhóm SPSS mới liên hệ nhau, giữa các nhóm và với câu lẻ là ngẫu nhiên hoàn toàn.
- **Số đo (n = 68 người đi nhánh C):**
  - Trong nhóm C10: 11/100 người vừa có ô ≥ 4 vừa có ô ≤ 2; tương quan giữa các ô chỉ ~0,4.
  - Giữa các nhóm/câu: C10 ↔ C15 r = −0,23; C10 ↔ C12 (giới thiệu) r = −0,10; C12 ↔ C13 (tin tưởng) r = −0,25, 26/68 người lệch ≥ 5 điểm trên thang 10. Thực tế phải dương rõ (~0,5–0,7).
  - Nhân khẩu học: 16/24 người "Dưới 18" lại là "Nhân viên văn phòng"/"Làm tự do".
  - Câu lựa chọn mâu thuẫn: "Hoàn toàn không nhận diện được Tiki" nhưng "thấy quảng cáo thường xuyên và dễ nhớ" (5) / "Luôn nhận ra quảng cáo" (2).
  - Ô loại trừ: C8 "Không có đặc điểm nổi bật nào" chọn kèm ô khác 36/36 lần; E8 "Không có liên tưởng cụ thể" 8/8.
  - Thương hiệu: sàn nghĩ đến đầu tiên (B4) trùng sàn chọn duy nhất (B5) chỉ 7/68; "Hiếm khi mua Tiki" nhưng chọn Tiki là sàn duy nhất (3).
  - Câu tự luận chọn ngẫu nhiên, không theo thái độ (VD "Đáng tin cậy, chuyên nghiệp" với điểm C10 TB 2,8).
- **Đã xử lý:** bước Soát logic (màn 11–12, SPEC-020): AI đọc câu hỏi → sinh theo thái độ chung (Gaussian copula giữ tỷ lệ) → sửa tại chỗ câu mâu thuẫn → bắt buộc xác nhận trước khi chạy. Số đo sau sửa: xem checks.md 2026-11-03.

### [ISS-009] Giao diện quá to trên laptop 12–16" so với màn 27" — 2026-12-19 — FIXED (chờ người dùng thử bản dev)
- **Phát hiện bởi:** người dùng.
- **Nguyên nhân gốc:**
  1. Windows mặc định phóng to 125–150% trên laptop (14" FHD = 150%) và Electron làm theo → cửa sổ chỉ còn ~1280×650 điểm ảnh CSS, trong khi màn 27" 100% có ~2560×1350. Cùng một chữ 15px chiếm tỷ lệ màn hình gấp ~2 lần.
  2. Giao diện thiết kế cho khung 1440×900 với cỡ chữ/khoảng cách cố định bằng px (113 chỗ `text-[..px]`, thanh bên 248px, đệm `lg:px-10`, 2 cột phụ 230px + 320px) → không co lại khi màn nhỏ.
  3. `desktop/src/window.ts` mở cửa sổ cố định 1440×900, lớn hơn vùng làm việc của laptop 1280×~690 → mép dưới/phải cửa sổ có thể tràn khỏi màn hình.
- **Cách xử lý (người dùng duyệt cả 5 phần A–E, 2026-12-19):**
  - Zoom "Tự động" ở vỏ desktop (`desktop/src/uiScale.ts`, công thức thuần `uiScaleMath.ts` + test `node --test`): `clamp(min(rộng/1440, cao/800), 0.8, 1)` theo vùng làm việc của màn hình đang chứa cửa sổ; tính lại khi kéo sang màn khác / đổi độ phân giải. Laptop 14" 150% → 0,86; 13" 1366 → 0,91; 15" 125% và màn lớn → 1 (không phóng to thêm).
  - Cài đặt → Giao diện → **Cỡ giao diện**: Tự động · Nhỏ 85% · Vừa 100% · Lớn 115%; Ctrl + / Ctrl − (bước 5%, 70–150%), Ctrl 0 về Tự động, Ctrl + lăn chuột. Lưu ở `<userData>/ui-scale.json` (vỏ desktop chặn phím zoom mặc định của Chromium để lựa chọn được lưu & đồng bộ với Cài đặt).
  - Cửa sổ mở theo vùng làm việc thật (`window.ts`); màn nhỏ hơn 1440×900 → mở toàn màn hình; cỡ tối thiểu 960×600.
  - Bố cục: thanh bên 224px, 768–1100px chỉ icon (72px, có tooltip); tab Tỷ lệ < 1440px: danh sách trang thành dải ngang phía trên, "Thiết lập chạy" 280px (≥ 1440px: 3 cột 220/1fr/300).
- **Bẫy đã gặp:** breakpoint tuỳ ý bằng px (`min-[1440px]:`) bị Tailwind 4 xếp SAI thứ tự so với `md`/`lg` (rem) → class lớn bị class nhỏ đè. Đã khai báo `--breakpoint-navfull: 68.75rem` và `--breakpoint-wide: 90rem` trong `@theme` và dùng `navfull:` / `wide:`.
- **Bài học:** Luôn khai báo breakpoint mới bằng rem trong `@theme`, không dùng `min-[..px]`. Mọi thay đổi bố cục phải đo ở 1280×650 (laptop 14" 150%) và 960×600 (cửa sổ nhỏ nhất).
