import { act, fireEvent, render, screen } from '@testing-library/react';
import { afterEach } from 'vitest';

import type { UiScaleState } from '@/types/settings';

import { UiScalePicker } from './UiScalePicker';

function mockBridge(initial: UiScaleState) {
  let notify: (state: UiScaleState) => void = () => {};
  const set = vi.fn(async (preference: UiScaleState['preference']) => ({ ...initial, preference, factor: preference === 'auto' ? initial.autoFactor : preference }));
  window.autoformDesktop = {
    version: '0.1.3',
    uiScale: { get: async () => initial, set, onChange: (cb) => ((notify = cb), () => {}) },
  };
  return { set, push: (state: UiScaleState) => act(() => notify(state)) };
}

describe('Cỡ giao diện (ISS-009)', () => {
  afterEach(() => {
    delete window.autoformDesktop;
  });

  it('trình duyệt thường: chỉ hướng dẫn dùng Ctrl +/− của trình duyệt', () => {
    render(<UiScalePicker />);
    expect(screen.getByText(/chỉnh được trong app desktop/)).toBeInTheDocument();
    expect(screen.queryByRole('radiogroup')).not.toBeInTheDocument();
  });

  it('app desktop: hiện mức Tự động của màn hình, chọn Nhỏ thì gửi 85%', async () => {
    const bridge = mockBridge({ preference: 'auto', factor: 0.8, autoFactor: 0.8 });
    render(<UiScalePicker />);
    expect(await screen.findByText('Đang hiển thị 80% — tự chọn theo màn hình này.')).toBeInTheDocument();
    expect(screen.getByRole('radio', { name: 'Tự động' })).toHaveAttribute('aria-checked', 'true');
    fireEvent.click(screen.getByRole('radio', { name: 'Nhỏ' }));
    expect(bridge.set).toHaveBeenCalledWith(0.85);
    expect(await screen.findByText(/Đang hiển thị 85%\. Chế độ Tự động trên màn hình này là 80%/)).toBeInTheDocument();
  });

  it('đổi bằng Ctrl +/− ra mức lẻ: Cài đặt cập nhật theo, không nút nào sáng', async () => {
    const bridge = mockBridge({ preference: 'auto', factor: 0.8, autoFactor: 0.8 });
    render(<UiScalePicker />);
    await screen.findByText(/Đang hiển thị 80%/);
    bridge.push({ preference: 0.95, factor: 0.95, autoFactor: 0.8 });
    expect(screen.getByText(/Đang hiển thị 95%/)).toBeInTheDocument();
    for (const radio of screen.getAllByRole('radio')) expect(radio).toHaveAttribute('aria-checked', 'false');
  });
});
