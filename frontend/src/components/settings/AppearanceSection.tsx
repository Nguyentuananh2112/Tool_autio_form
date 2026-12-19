import { Card } from '@/components/ui/Card';
import { SegmentedControl, type SegmentOption } from '@/components/ui/SegmentedControl';
import { type ThemePreference, useThemeStore } from '@/store/themeStore';

import { UiScalePicker } from './UiScalePicker';

const THEME_OPTIONS: SegmentOption<ThemePreference>[] = [
  { value: 'light', label: 'Sáng' },
  { value: 'dark', label: 'Tối' },
  { value: 'system', label: 'Theo Windows' },
];

export function AppearanceSection() {
  const { preference, setPreference } = useThemeStore();
  return (
    <Card aria-labelledby="s-look" className="flex flex-col gap-4 p-5">
      <h2 id="s-look" className="m-0 text-[17px] font-semibold">Giao diện</h2>
      <div className="flex flex-col gap-2">
        <span className="text-sm font-medium">Chế độ màu</span>
        <SegmentedControl label="Chế độ màu" options={THEME_OPTIONS} value={preference} onChange={setPreference} />
      </div>
      <div className="flex flex-col gap-2">
        <span className="text-sm font-medium">Cỡ giao diện</span>
        <UiScalePicker />
      </div>
    </Card>
  );
}
