import path from 'node:path';

import { BrowserWindow, screen, shell } from 'electron';

import { APP_ORIGIN } from './backend';
import { setupUiScale } from './uiScale';

const isExternal = (url: string) => /^https?:\/\//i.test(url);

const PREFERRED = { width: 1440, height: 900 };
const MINIMUM = { width: 960, height: 600 };

/**
 * Cửa sổ vừa vùng làm việc thật của màn hình (ISS-009): laptop 12–16" để Windows phóng to 125–150%
 * chỉ còn ~1280×690 — cửa sổ cố định 1440×900 sẽ tràn khỏi màn hình. Màn nhỏ hơn cỡ mong muốn → mở toàn màn hình.
 */
function initialBounds() {
  const area = screen.getPrimaryDisplay().workAreaSize;
  const fits = area.width >= PREFERRED.width && area.height >= PREFERRED.height;
  return {
    width: Math.min(PREFERRED.width, area.width),
    height: Math.min(PREFERRED.height, area.height),
    minWidth: Math.min(MINIMUM.width, area.width),
    minHeight: Math.min(MINIMUM.height, area.height),
    maximize: !fits,
  };
}

export function createMainWindow(): BrowserWindow {
  const { maximize, ...bounds } = initialBounds();
  const window = new BrowserWindow({
    ...bounds,
    center: true,
    show: false,
    title: 'Auto-Form',
    autoHideMenuBar: true,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });

  // Link ra ngoài (VD Google AI Studio) mở bằng trình duyệt; không cho trang tự điều hướng đi nơi khác
  window.webContents.setWindowOpenHandler(({ url }) => {
    if (isExternal(url)) void shell.openExternal(url);
    return { action: 'deny' };
  });
  window.webContents.on('will-navigate', (event, url) => {
    if (!url.startsWith(APP_ORIGIN)) {
      event.preventDefault();
      if (isExternal(url)) void shell.openExternal(url);
    }
  });

  window.once('ready-to-show', () => {
    if (maximize) window.maximize();
    window.show();
  });
  setupUiScale(window);
  void window.loadURL(`${APP_ORIGIN}/index.html`);
  return window;
}
