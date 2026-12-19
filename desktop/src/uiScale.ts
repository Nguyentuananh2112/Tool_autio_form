import { readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';

import { app, type BrowserWindow, ipcMain, screen } from 'electron';
import log from 'electron-log/main';

import {
  autoFactor,
  normalizePreference,
  resolveFactor,
  stepPreference,
  type UiScalePreference,
  type UiScaleState,
} from './uiScaleMath';

/**
 * Cỡ giao diện (ISS-009): "Tự động" thu nhỏ theo màn hình laptop, hoặc người dùng tự chọn trong Cài đặt /
 * Ctrl + · Ctrl − · Ctrl 0 · Ctrl + lăn chuột. Lựa chọn lưu ở `<userData>/ui-scale.json`.
 */
const settingsFile = () => path.join(app.getPath('userData'), 'ui-scale.json');

function loadPreference(): UiScalePreference {
  try {
    return normalizePreference(JSON.parse(readFileSync(settingsFile(), 'utf-8')).preference);
  } catch {
    return 'auto'; // chưa có file hoặc file hỏng → mặc định Tự động
  }
}

function savePreference(preference: UiScalePreference): void {
  try {
    writeFileSync(settingsFile(), JSON.stringify({ preference }), 'utf-8');
  } catch (error) {
    log.warn('Không lưu được cỡ giao diện', error);
  }
}

export function setupUiScale(window: BrowserWindow): void {
  let preference = loadPreference();

  const state = (): UiScaleState => {
    const auto = autoFactor(screen.getDisplayMatching(window.getBounds()).workAreaSize);
    return { preference, factor: resolveFactor(preference, auto), autoFactor: auto };
  };

  const apply = () => {
    if (window.isDestroyed()) return;
    const current = state();
    window.webContents.setZoomFactor(current.factor);
    window.webContents.send('ui-scale:changed', current);
  };

  const change = (next: UiScalePreference) => {
    preference = normalizePreference(next);
    savePreference(preference);
    apply();
  };

  ipcMain.handle('ui-scale:get', () => state());
  ipcMain.handle('ui-scale:set', (_event, next: unknown) => {
    change(normalizePreference(next)); // giá trị không phải số → 'auto'
    return state();
  });

  window.webContents.on('did-finish-load', apply);
  window.on('moved', apply); // kéo cửa sổ sang màn hình khác → tính lại "Tự động"
  screen.on('display-metrics-changed', apply);
  window.on('closed', () => screen.removeListener('display-metrics-changed', apply));

  // Phím tắt thay cho phím zoom mặc định của Chromium (để lựa chọn được lưu và đồng bộ với Cài đặt)
  window.webContents.on('before-input-event', (event, input) => {
    if (input.type !== 'keyDown' || !input.control || input.alt) return;
    const current = state().factor;
    if (input.key === '+' || input.key === '=') change(stepPreference(current, 1));
    else if (input.key === '-' || input.key === '_') change(stepPreference(current, -1));
    else if (input.key === '0') change('auto');
    else return;
    event.preventDefault();
  });
  window.webContents.on('zoom-changed', (_event, direction) => {
    change(stepPreference(state().factor, direction === 'in' ? 1 : -1));
  });
}
