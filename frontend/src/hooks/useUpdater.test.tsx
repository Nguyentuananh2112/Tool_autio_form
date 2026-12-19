import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, vi } from 'vitest';

import { UpdateSection } from '@/components/settings/UpdateSection';
import { UpdateBanner } from '@/components/update/UpdateBanner';
import { UpdateDialog } from '@/components/update/UpdateDialog';
import { UpdaterProvider } from '@/components/update/UpdaterProvider';
import type { UpdateInfo } from '@/types/settings';

vi.mock('@/api/endpoints', () => ({
  campaignsApi: { list: vi.fn(async () => []) },
}));

const UPDATE_014: UpdateInfo = {
  version: '0.1.4',
  releaseDate: '2026-12-19T16:00:00Z',
  notes: ['Sửa lỗi kiểm tra bản cập nhật sau khi bấm Để sau.'],
  sizeBytes: 190 * 1024 * 1024,
};

function installMockUpdater(found: UpdateInfo | null = UPDATE_014) {
  const check = vi.fn(async () => found);
  window.autoformDesktop = {
    version: '0.1.3',
    updater: {
      check,
      download: vi.fn(async () => {}),
      installAndRestart: vi.fn(async () => {}),
      installOnQuit: vi.fn(async () => {}),
    },
  };
  return { check };
}

function Harness() {
  return (
    <UpdaterProvider>
      <UpdateBanner />
      <UpdateSection version="0.1.3" />
      <UpdateDialog />
    </UpdaterProvider>
  );
}

describe('Luồng cập nhật & cờ Để sau (BUG-024)', () => {
  afterEach(() => {
    delete window.autoformDesktop;
    localStorage.clear();
  });

  it('bấm Để sau chỉ ẩn banner Trang chủ; Cài đặt vẫn báo có bản mới và Kiểm tra ngay mở lại hộp thoại', async () => {
    installMockUpdater(UPDATE_014);
    const { unmount } = render(<Harness />);

    expect(await screen.findByText('Đã có phiên bản 0.1.4')).toBeInTheDocument();
    expect(screen.getByText('Có phiên bản 0.1.4')).toBeInTheDocument();

    // Mở hộp thoại Xem thay đổi rồi bấm "Để sau"
    fireEvent.click(screen.getByRole('button', { name: 'Xem thay đổi' }));
    expect(await screen.findByText('Có phiên bản mới: 0.1.4')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Để sau' }));

    // Banner biến mất, NHƯNG Cài đặt KHÔNG ĐƯỢC báo "đang dùng phiên bản mới nhất"
    await waitFor(() => expect(screen.queryByText('Đã có phiên bản 0.1.4')).not.toBeInTheDocument());
    expect(screen.getByText('Có phiên bản 0.1.4')).toBeInTheDocument();
    expect(screen.queryByText('Bạn đang dùng phiên bản mới nhất.')).not.toBeInTheDocument();

    // Giả lập tắt app mở lại (localStorage vẫn còn autoform.update-snoozed = 0.1.4)
    unmount();
    render(<Harness />);
    expect(await screen.findByText('Có phiên bản 0.1.4')).toBeInTheDocument();
    expect(screen.queryByText('Đã có phiên bản 0.1.4')).not.toBeInTheDocument();
    expect(screen.queryByText('Bạn đang dùng phiên bản mới nhất.')).not.toBeInTheDocument();

    // Bấm "Kiểm tra cập nhật ngay" → xóa snooze, hiện lại banner và mở ngay hộp thoại cập nhật
    fireEvent.click(screen.getByRole('button', { name: 'Kiểm tra cập nhật ngay' }));
    expect(await screen.findByText('Có phiên bản mới: 0.1.4')).toBeInTheDocument();
    expect(screen.getByText('Đã có phiên bản 0.1.4')).toBeInTheDocument();
    expect(localStorage.getItem('autoform.update-snoozed')).toBeNull();
  });

  it('đóng hộp thoại bằng nút X không ghi đè cờ Để sau', async () => {
    installMockUpdater(UPDATE_014);
    render(<Harness />);

    fireEvent.click(await screen.findByRole('button', { name: 'Xem thay đổi' }));
    expect(await screen.findByText('Có phiên bản mới: 0.1.4')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Đóng' }));
    await waitFor(() => expect(screen.queryByText('Có phiên bản mới: 0.1.4')).not.toBeInTheDocument());
    expect(screen.getByText('Đã có phiên bản 0.1.4')).toBeInTheDocument();
    expect(localStorage.getItem('autoform.update-snoozed')).toBeNull();
  });
});
