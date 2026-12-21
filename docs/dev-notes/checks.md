# Checklists

## Trước mỗi commit
- [ ] `pytest -q` pass (trong `backend/`, dùng `.venv\Scripts\python.exe -m pytest -q`)
- [ ] `python -m ruff check app tests` sạch (cấu hình trong `backend/pyproject.toml`)
- [ ] `wc -l app/*/*.py app/*/*/*.py`: không file nào > 400 dòng (SPEC-014)
- [ ] Frontend (`frontend/`): `npx tsc --noEmit -p .`, `npx vitest run`, `npx vite build` đều sạch; không component nào > ~200 dòng
- [ ] Đổi giao diện → chạy app thật và chụp màn hình (ISS-006), xem cả chế độ sáng và tối
- [ ] Đổi bố cục → đo ở 1280×650 (laptop 14" Windows 150%) và 960×600 (cửa sổ nhỏ nhất): không thanh kéo/ô nhập nào bị co về 0, không cuộn ngang (BUG-022, ISS-009)
- [ ] Không có file > ~400 dòng (Python) / > ~200 dòng (React component) mà không có lý do
- [ ] Không commit `.env`, `.venv`, `node_modules`, dữ liệu thật của user
- [ ] Đã ghi vấn đề mới vào `docs/dev-notes/`
- [ ] Sau mỗi lần test: đã ghi rõ những gì vừa test vào `docs/dev-notes/checks.md` và **đã xóa toàn bộ file tạm / DB test / ảnh chụp thử** trên ổ đĩa người dùng

## Trước khi bắt đầu Phase mới
- [ ] Đọc `CLAUDE.md`, `docs/SPECIFICATION.md` (phần liên quan), toàn bộ `docs/dev-notes/`
- [ ] Các mục OPEN liên quan đến Phase đã được xử lý hoặc có kế hoạch

## Trước khi release (GitHub)
- [ ] CI (GitHub Actions) xanh
- [ ] Tăng version + changelog
- [ ] Thử luồng "có bản cập nhật → bấm Cập nhật" trên máy sạch

## Kiểm tra parser với form thật
- [x] Rẽ nhánh: sang phần X / tiếp tục / nộp (CONF-001) — xác nhận 2026-11-02
- [x] Grid trắc nghiệm — [x] checkbox grid (`row[11] == [1]`) — xác nhận 2026-12-21
- [x] Mục khác (Other), Linear scale 1–5 và 1–10 — [x] Dropdown rẽ nhánh, Date, Time — xác nhận 2026-12-21 (10/10 HTTPX + 2/2 Playwright)
- [x] Form thu thập email (`RISK-003`, `raw[1][10][6] == 3`) — xác nhận 2026-12-21 (10/10 HTTPX + 2/2 Playwright)

## 2026-11-03 — Chạy thật 100 phản hồi (bản sao form Tiki, chỉ để thử)
- 100/100 gửi thành công, 0 lỗi, ~15,6 phút (lịch 15 phút, 1 luồng); log backend sạch.
- Rẽ nhánh: 3 đường đi 68 / 21 / 11; câu bắt buộc thiếu = 0; không có đáp án thừa ở trang không đi qua.
- SPSS: thang C10 α = 0,858, TB 3,88 (mục tiêu 0,85 / 3,8); C15 α = 0,79 với n = 68 (dao động mẫu).
- "Mục khác" ~5%. Phát hiện BUG-014 (hộp kiểm luôn đủ N ô) → đã sửa.
- Test: backend 724 passed (ruff sạch), frontend 19 passed (tsc sạch).

## 2026-11-03 — Soát logic: đo trên form Tiki (cấu hình lần chạy 100 phản hồi, 400 mẫu, mức Vừa phải)
- Bản đồ do Gemini đọc thật (rơi về flash-lite vì flash quá tải 503): 22 câu một nhóm "Đánh giá thương hiệu Tiki", chiều tích cực đúng cả 22; ràng buộc tuổi→nghề; 2 ô loại trừ; 2 câu tự luận theo thái độ.
- Trước → sau: lệch ≥3 điểm trong C10 16 → 0; C10↔C15 −0,05 → 0,52; C12↔C13 −0,04 → 0,70; "Dưới 18 mà đi làm" 78 → 0; "không nhận diện Tiki nhưng luôn thấy quảng cáo" 35 → 0; ô loại trừ kèm ô khác 136 → 0.
- Giữ tỷ lệ: C10 TB 3,80 → 3,78; C12 TB 5,81 → 5,88; tỷ lệ B1 giữ nguyên. Alpha C10 0,859 → 0,888 (do kéo câu lệch vào gần).
- Bài học thiết kế: loại cả phản hồi rồi sinh lại làm lệch tỷ lệ (bớt người "Dưới 18", bớt người đi nhánh nhiều câu) → SỬA TẠI CHỖ câu mâu thuẫn; chỉ so độ lệch theo ngưỡng giữa câu chấm điểm, câu chữ chỉ chặn hai đầu ngược nhau.
- Trước commit có làm việc với key: `grep -rn "<tiền tố key>" .` chỉ được ra `backend/.env`.

## 2026-11-09 — Kiểm tra bản đóng gói có key chung nhúng sẵn
- `write_build_secrets.py` (key lấy từ .env, không in ra) → `build_backend.py` → chạy `autoform-backend.exe` với ENVIRONMENT=production, APP_TOKEN, GEMINI_API_KEY rỗng.
- `GET /settings` trả `gemini_shared_key: true`, không có token → 401. File key trong mã nguồn đã mã hoá (grep key thô = 0).
- Lượt 1 gọi từ exe: Flash quá 45 giây → Lite 503 (Google quá tải lúc đó) → thêm vòng thử lại thứ hai (RISK-013).
- Dọn dẹp: đã xoá `app/core/_build_secrets.py`, `dist/`, `build/` (chứa key) sau khi thử.

## 2026-11-09 — Chạy thật 25 phản hồi theo luồng Soát logic (bản sao form Tiki, người dùng đồng ý)
- Bản đồ do gemini-3.8-flash đọc: 1 nhóm 25 câu, 7 ràng buộc, 2 ô loại trừ. Soát mẫu thử 200: mâu thuẫn 168 → 0 (sửa 207, sinh lại 9), độ khớp nhóm 0,05 → 0,45; Alpha C10 0,838 → 0,878 (mục tiêu 0,85), C15 0,792 → 0,775 (mục tiêu 0,80). Phân loại câu tự luận đủ (0 câu chưa nhãn).
- Gửi: 25/25 thành công, 0 lỗi, HTTPX, ~7 phút (lịch 6 phút, 1 luồng).
- Soát lại đúng payload đã gửi bằng ResponseChecker: 0 phản hồi mâu thuẫn; người tiêu cực (không nhận diện, C10 1–3, giới thiệu 1/10) và tích cực (nhận diện rõ, C10 4–5) đều nhất quán; mọi "Dưới 18" là học sinh – sinh viên.

## 2026-12-21 — Tổng duyệt QA v0.2.0 (Đợt 1 + Đợt 2: #1, #2, #3, #4, #5, #6, #7, #8, #9a)
- **Stage A (Tự động & bảo mật):** Backend `ruff` sạch + **972/972 `pytest` passed**; Frontend `tsc` 0 lỗi + **76/76 `vitest` passed** + `vite build` sạch; Desktop **3/3 passed**; 0 file Python > 380 dòng; quét bảo mật `CLEAN_ZERO_LEAKS`.
- **Stage B (Live E2E API + Google Form QA Suite + Export):**
  - `QA-1 (#9a)`: Nâng cấp DB giả lập `v0.1.4` thiếu `email_config` → tự tạo đúng 1 file `.bak.*` trước `ALTER TABLE`, giữ nguyên 100% dữ liệu cũ.
  - `QA-2 (#1/#2/#8)`: `POST /forms/parse` (1.03s) nhận đúng `email_collection=RESPONDER_INPUT`, `0 unsupported`, 3 validation (`NUMBER 18..60`, `CHECKBOX max 2`, `LENGTH min 5`), 3 hàng `CHECKBOX_GRID`, `DROPDOWN` rẽ nhánh, `DATE`, `TIME`.
  - `QA-3 (#1/#2)`: Live `trial-submit` không cấu hình tay Tuổi & Checkbox → `200 OK`, tự sinh email hợp lệ và tuổi trong `18..60`.
  - `QA-4 (#5/#6)`: Chiến dịch thật 6 phản hồi HTTPX kèm `avoid_night_hours=True` → **6/6 COMPLETED, 0 lỗi**; xuất Excel đủ **3 sheet** (`Dữ liệu`, `SPSS (mã số)`, `Codebook & Thống kê`) với 6 email không trùng; xuất SPSS `.sav` đọc ngược bằng `pyreadstat` đủ 6 dòng, 23 biến ASCII, nhãn tiếng Việt UTF-8 nguyên vẹn.
  - `QA-5 (#1/#2/#8)`: `PlaywrightSubmitter` chạy thật đủ 2 nhánh Dropdown (`[0,1,2]` và `[0,2]`) → **2/2 SUCCESS (200)**.
- **Stage C (UI thật trên Chromium — Laptop 15" `1440×780` & 14" `1280×650`):** Workspace (`EmailConfigCard`, `Xuất/Nhập cấu hình`, `Tránh gửi giờ khuya`), Campaign (`Xuất Excel`, `Xuất SPSS (.sav)`), Help (tìm kiếm tính năng mới) đều hiển thị chuẩn, **0 cuộn ngang, 0 lỗi JS**.
- **Dọn dẹp:** Đã xóa toàn bộ file tạm & DB test trong `scratch/` và `%TEMP%`.
