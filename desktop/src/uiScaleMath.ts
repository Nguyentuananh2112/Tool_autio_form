/**
 * Tính hệ số thu phóng giao diện (ISS-009). Hàm thuần, không phụ thuộc Electron.
 *
 * Giao diện được thiết kế cho khung 1440×800. Laptop 12–16" thường để Windows phóng to 125–150%,
 * nên vùng làm việc chỉ còn ~1280×690 → "Tự động" thu nhỏ để hiển thị như khung thiết kế.
 * Màn lớn không bao giờ bị phóng to thêm (tối đa 100%).
 */
export const DESIGN_WIDTH = 1440;
export const DESIGN_HEIGHT = 800;
export const AUTO_MIN = 0.8; // nhỏ hơn nữa chữ 13px còn ~10px, khó đọc
export const MANUAL_MIN = 0.7;
export const MANUAL_MAX = 1.5;
export const STEP = 0.05;

/** 'auto' = theo màn hình; số = người dùng tự chọn. */
export type UiScalePreference = 'auto' | number;

export interface UiScaleState {
  preference: UiScalePreference;
  /** Hệ số đang áp dụng. */
  factor: number;
  /** Hệ số "Tự động" của màn hình hiện tại (để giao diện ghi chú). */
  autoFactor: number;
}

const round2 = (value: number) => Math.round(value * 100) / 100;
const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value));

export function autoFactor(workArea: { width: number; height: number }): number {
  const fit = Math.min(workArea.width / DESIGN_WIDTH, workArea.height / DESIGN_HEIGHT);
  return round2(clamp(fit, AUTO_MIN, 1));
}

export function normalizePreference(value: unknown): UiScalePreference {
  if (typeof value === 'number' && Number.isFinite(value)) return round2(clamp(value, MANUAL_MIN, MANUAL_MAX));
  return 'auto';
}

export function resolveFactor(preference: UiScalePreference, auto: number): number {
  return preference === 'auto' ? auto : preference;
}

/** Ctrl + / Ctrl − : bước 5% tính từ hệ số đang hiển thị. */
export function stepPreference(current: number, direction: 1 | -1): number {
  return round2(clamp(current + direction * STEP, MANUAL_MIN, MANUAL_MAX));
}
