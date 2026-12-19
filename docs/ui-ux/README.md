# Thiết kế UI/UX — Auto-Form (desktop)

**Trạng thái:** ĐÃ DUYỆT (2026-11-02). Frontend (Phase 4) phải bám sát bản này; thay đổi giao diện đáng kể cần thiết kế lại và xin duyệt trước khi code.

**Bản thiết kế (canvas):** https://claude.ai/artifact/HBfvuS7c5uqH4ChJzsnKjm — riêng tư, chỉ chủ sở hữu mở được cho tới khi chia sẻ.

## Các màn hình
| # | Artboard | Màn hình | File React dự kiến |
|---|---|---|---|
| 1 | `Main.dc.html` | Tổng quan: KPI, chiến dịch gần đây, phân tích nhanh, banner cập nhật | `pages/DashboardPage.tsx` |
| 2 | `Workspace.dc.html` | Cấu hình khảo sát: danh sách trang, thẻ câu hỏi theo loại, thiết lập chạy | `pages/FormWorkspacePage.tsx` |
| 3 | `SpssGroup.dc.html` | Hộp thoại nhóm SPSS: chọn biến, mean/SD/r, preview Cronbach's Alpha | `components/spss/SpssGroupDialog.tsx` |
| 4 | `Campaign.dc.html` | Giám sát chiến dịch: KPI, tiến độ, phân phối, nhịp gửi, nhật ký trực tiếp | `pages/CampaignDetailPage.tsx` |
| 5 | `Update.dc.html` | Luồng cập nhật: có bản mới → tải → sẵn sàng → khởi động lại (bấm thử được) | `components/update/*` |
| 6 | `Settings.dc.html` | Cài đặt: Gemini key, cập nhật & kênh, giao diện, mặc định, dữ liệu | `pages/SettingsPage.tsx` |
| 7 | `DesignSystem.dc.html` | Token màu sáng/tối, chữ, nút, badge, ô nhập | `styles/tokens.css`, `components/ui/*` |
| 8 | `ExcelImport.dc.html` | Nhập Excel/CSV: file, ghép cột ↔ câu hỏi, xem trước 5 dòng, kiểm tra lỗi | `components/workspace/excel/*` |
| 9 | `Onboarding.dc.html` | Tour lần đầu ngay trên giao diện: 14 bước, mỗi bước làm sáng một tính năng + bong bóng giải thích cạnh nó, tự chuyển màn hình (bấm thử được) | `components/tour/*` |
| 10 | `Help.dc.html` | Hướng dẫn: tìm kiếm, 8 thẻ tính năng (Dùng khi / Cách làm), thuật ngữ, câu hỏi thường gặp | `pages/HelpPage.tsx`, `components/help/*` |
| 11 | `LogicReview.dc.html` | Soát logic (bước 3 mới, trước Chạy): 3 lượt soát, nhóm thái độ + chiều tốt/xấu, ràng buộc NẾU–THÌ, ô loại trừ, tự luận theo thái độ, độ đồng đều, kết quả soát 200 mẫu thử, xem thử một người — **đã duyệt 2026-11-03** | `pages/LogicReviewPage.tsx`, `components/logic/*` |
| 12 | `AiQuota.dc.html` | Hộp thoại "Hết lượt AI": chuỗi key đã thử, ô dán key riêng, 3 bước tạo key — **đã duyệt 2026-11-03** | `components/logic/AiQuotaDialog.tsx` |
| 13 | `Completion.dc.html` | Thông báo kết thúc chiến dịch: thành công / một phần / không gửi được (lý do + cách xử lý), thông báo Windows, nút Gửi lại phản hồi lỗi — **đã duyệt 2026-11-09** | `components/campaign/Completion*.tsx`, `CampaignResultPanel.tsx`, `hooks/useCampaignWatcher.ts` |
| 14 | `AutoConfig` (tương tác) | Tự cấu hình nhanh (từ Google Sheet / Excel / AI): hỏi sau bước ① Phân tích Form + banner đầu bước ② Cấu hình; xử lý đủ 3 trường hợp (rỗng / ít dòng làm mượt Bayesian 3 mức / đủ dữ liệu 0 lượt AI), bảo vệ câu theo dõi nguồn, đề xuất nhóm SPSS từ khối lưới, lưu câu mẫu làm bối cảnh Gemini, Hoàn tác 1 bước & preset thông minh theo ngữ nghĩa — **đã duyệt 2026-12-19** | `components/workspace/advisor/*`, `hooks/useConfigAdvisor.ts`, `lib/presets.ts` |
| — | `Sidebar.dc.html` | Thanh điều hướng dùng chung | `components/layout/Sidebar.tsx` |
| — | `TourPopover.dc.html` | Bong bóng tour (tiêu đề, giải thích, tiến độ, Quay lại / Tiếp / Bỏ qua; 4 hướng đặt) | `components/tour/TourPopover.tsx` |

## Quyết định thiết kế
- **Không có màn hình đăng nhập** (người dùng xác nhận — SPEC-011): app desktop, mỗi máy một người dùng.
- **Nhãn thân thiện thay thuật ngữ kỹ thuật**: "Tốc độ tối đa" (BURST), "Rải đều tự nhiên" (SCHEDULED), "Dùng trình duyệt khi bị chặn" (Playwright fallback), "Gửi trực tiếp" (HTTPX).
- **Chặn chạy khi cấu hình chưa đủ**: nút "Bắt đầu chạy" bị khóa kèm lý do (VD: 7 câu tự luận thiếu mẫu) — tránh lỗi `GeneratorConfigError` lúc chạy.
- **Hiển thị đường đi rẽ nhánh** dự kiến (Workspace) và thực tế (Campaign) — rút ra từ lỗi CONF-001.
- **Cập nhật không làm hỏng chiến dịch đang chạy**: tự tạm dừng an toàn trước khi cài, tự chạy tiếp sau khi mở lại. Người dùng chọn "Để sau" / "Cài khi tắt ứng dụng".
- **Chromium chỉ tải khi bật tính năng trình duyệt dự phòng** (RISK-006).
- Font: Be Vietnam Pro (giao diện), JetBrains Mono (mã, nhật ký). Màu nhấn xanh dương; cảnh báo cam, thành công xanh lá, lỗi đỏ — phân biệt cả bằng độ sáng.

## Hướng dẫn người mới (yêu cầu 2026-11-02, quy tắc 4 trong CLAUDE.md)
- **Lần đầu mở app — tour chỉ dẫn tại chỗ (theo yêu cầu người dùng):** hộp chào mừng → 14 bước đi qua giao diện THẬT. Mỗi bước: tính năng đó được làm sáng (viền xanh), phần còn lại tối đi, bong bóng giải thích đặt ngay cạnh; bấm "Tiếp" chuyển sang tính năng kế tiếp và tự mở màn hình chứa nó (Tổng quan → Cấu hình → Chiến dịch → Hướng dẫn). Có Quay lại, Bỏ qua, thanh tiến độ. Kết thúc → hộp "Xong" + nút dán link form.
  - Thứ tự: Thanh điều hướng → Phân tích nhanh → Thanh 3 bước → Danh sách trang → Tỷ lệ đáp án → Câu rẽ nhánh → Câu tự luận/Gemini → Tab SPSS/Excel → Thiết lập chạy → Gửi thử & Bắt đầu → Theo dõi trực tiếp → Tạm dừng/Xuất → Nhật ký → Mục Hướng dẫn.
  - Code: một `TourProvider` giữ danh sách bước `{route, targetId, placement, title, text}`; mỗi phần tử được giới thiệu gắn `data-tour-id`; `TourSpotlight` đo vị trí phần tử để làm sáng; `TourPopover` dùng chung. Thêm tính năng mới = thêm một bước vào danh sách.
- **Thanh 3 bước** ① Phân tích → ② Cấu hình → ③ Chạy ở đầu màn hình Cấu hình, kèm link "Màn hình này dùng thế nào?".
- **Trang Hướng dẫn** (mục mới trên thanh bên): mỗi tính năng có "Dùng khi" + "Cách làm" + nút mở đúng chỗ; giải thích thuật ngữ; câu hỏi thường gặp.
- **Nguyên tắc chung khi code:** mỗi màn hình MỘT nút chính (màu xanh); tùy chọn nâng cao gấp trong "Nâng cao"; màn hình/ô trống luôn nói việc tiếp theo; lỗi viết bằng lời thường kèm cách sửa; thuật ngữ có nút "?" mở giải thích.
- Trạng thái "đã xem tour" lưu cục bộ trong app (không cần backend).

## Chia nhỏ component (chống God Component)
```text
frontend/src/
├── components/
│   ├── ui/                 # Button, Badge, Card, Input, Switch, Slider, Alert, ProgressBar, Dialog
│   ├── layout/             # AppShell, Sidebar, PageHeader
│   ├── dashboard/          # KpiCard, KpiGrid, CampaignTable, CampaignRow, QuickParseCard, RecentForms
│   ├── workspace/
│   │   ├── FormUrlBar.tsx, SourceTabs.tsx, MissingConfigAlert.tsx, PageRail.tsx
│   │   ├── question-cards/ # QuestionCard (khung chung) + ChoiceCard, BranchingCard, CheckboxCard,
│   │   │                   #   TextPoolCard, GridRowCard, ScaleCard, DateTimeCard
│   │   ├── weights/        # WeightSliderRow, PresetButtons, WeightTotal, BranchPathPreview
│   │   └── run-settings/   # TargetInput, ModePicker, ProxyField, FallbackSwitch, ReadinessChecklist, StartButton
│   ├── spss/               # SpssGroupDialog, ItemPicker, TargetParams, AlphaResult, ItemDistribution
│   ├── campaign/           # CampaignHeader, KpiStrip, LiveProgress, DistributionChart, PaceChart, PathStats, LiveLog
│   ├── update/             # UpdateBanner, UpdateDialog, DownloadProgress, ReadyToInstall, UpdateToast
│   ├── tour/               # TourProvider, tourSteps.ts, TourSpotlight, TourPopover, WelcomeDialog, TourDoneDialog, StepIndicator
│   ├── help/               # HelpSearch, FeatureCard, GlossaryList, FaqItem, InfoHint ("?")
│   └── settings/           # GeminiKeySection, UpdateSection, AppearanceSection, DefaultsSection, DataSection
├── hooks/                  # useCampaignSocket, useUpdater, useFormParse, useSpssPreview
├── store/                  # Zustand: formConfigStore, campaignStore, settingsStore, updateStore
└── pages/                  # Chỉ ghép component, không chứa logic nghiệp vụ
```
Quy tắc: page chỉ ghép component; logic gọi API/WebSocket nằm trong `hooks/`; mỗi loại câu hỏi một card riêng dùng chung khung `QuestionCard`.
