import { SegmentedControl, type SegmentOption } from '@/components/ui/SegmentedControl';
import { useUiScale } from '@/hooks/useUiScale';
import type { UiScalePreference } from '@/types/settings';

type ScaleKey = 'auto' | 'small' | 'medium' | 'large';

const PRESETS: Record<Exclude<ScaleKey, 'auto'>, number> = { small: 0.85, medium: 1, large: 1.15 };

const OPTIONS: SegmentOption<ScaleKey>[] = [
  { value: 'auto', label: 'Tự động' },
  { value: 'small', label: 'Nhỏ' },
  { value: 'medium', label: 'Vừa' },
  { value: 'large', label: 'Lớn' },
];

function keyOf(preference: UiScalePreference): ScaleKey | null {
  if (preference === 'auto') return 'auto';
  const match = (Object.keys(PRESETS) as (keyof typeof PRESETS)[]).find((key) => PRESETS[key] === preference);
  return match ?? null; // chỉnh bằng Ctrl +/− ra mức lẻ → không nút nào sáng
}

const percent = (factor: number) => `${Math.round(factor * 100)}%`;

/** Cỡ chữ & khoảng cách của cả app (ISS-009). "Tự động" thu nhỏ trên laptop, giữ nguyên trên màn lớn. */
export function UiScalePicker() {
  const { supported, state, setPreference } = useUiScale();

  if (!supported) {
    return <p className="m-0 text-[13px] text-muted">Cỡ giao diện chỉnh được trong app desktop. Trên trình duyệt, dùng Ctrl + / Ctrl − của trình duyệt.</p>;
  }

  const onChange = (key: ScaleKey) => void setPreference(key === 'auto' ? 'auto' : PRESETS[key]);
  const note = !state
    ? null
    : state.preference === 'auto'
      ? `Đang hiển thị ${percent(state.factor)} — tự chọn theo màn hình này.`
      : `Đang hiển thị ${percent(state.factor)}. Chế độ Tự động trên màn hình này là ${percent(state.autoFactor)}.`;

  return (
    <div className="flex flex-col gap-2">
      <SegmentedControl label="Cỡ giao diện" options={OPTIONS} value={state ? keyOf(state.preference) : null} onChange={onChange} />
      {note && <span className="tabular text-[13px] text-muted">{note}</span>}
      <span className="text-xs text-muted">Phím tắt: Ctrl + phóng to · Ctrl − thu nhỏ · Ctrl 0 về Tự động.</span>
    </div>
  );
}
