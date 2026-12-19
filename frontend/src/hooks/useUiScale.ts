import { useCallback, useEffect, useState } from 'react';

import type { UiScalePreference, UiScaleState } from '@/types/settings';

/** Cỡ giao diện do vỏ desktop quản lý (ISS-009). Trong trình duyệt thường không có → `supported = false`. */
export function useUiScale() {
  const bridge = window.autoformDesktop?.uiScale;
  const [state, setState] = useState<UiScaleState | null>(null);

  useEffect(() => {
    if (!bridge) return;
    let active = true;
    void bridge.get().then((initial) => active && setState(initial));
    const unsubscribe = bridge.onChange(setState); // đổi bằng Ctrl +/− cũng cập nhật Cài đặt
    return () => {
      active = false;
      unsubscribe();
    };
  }, [bridge]);

  const setPreference = useCallback(
    async (preference: UiScalePreference) => {
      if (bridge) setState(await bridge.set(preference));
    },
    [bridge],
  );

  return { supported: Boolean(bridge), state, setPreference };
}
