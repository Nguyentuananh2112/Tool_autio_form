import assert from 'node:assert/strict';
import { test } from 'node:test';

import { autoFactor, normalizePreference, resolveFactor, stepPreference } from '../src/uiScaleMath';

test('Tự động: laptop thu nhỏ, màn lớn giữ 100% (ISS-009)', () => {
  assert.equal(autoFactor({ width: 1280, height: 690 }), 0.86); // 14" FHD, Windows 150%
  assert.equal(autoFactor({ width: 1366, height: 728 }), 0.91); // 13" 1366×768
  assert.equal(autoFactor({ width: 1536, height: 824 }), 1); // 15.6" FHD, Windows 125%: đã vừa khung thiết kế
  assert.equal(autoFactor({ width: 2560, height: 1400 }), 1); // 27" — không phóng to thêm
  assert.equal(autoFactor({ width: 800, height: 500 }), 0.8); // không nhỏ hơn mức đọc được
});

test('Lựa chọn lưu trong file: số hợp lệ giữ lại, còn lại về Tự động', () => {
  assert.equal(normalizePreference(0.9), 0.9);
  assert.equal(normalizePreference(5), 1.5);
  assert.equal(normalizePreference(0.1), 0.7);
  assert.equal(normalizePreference('auto'), 'auto');
  assert.equal(normalizePreference('0.9'), 'auto');
  assert.equal(normalizePreference(Number.NaN), 'auto');
  assert.equal(normalizePreference(undefined), 'auto');
});

test('Hệ số áp dụng và bước Ctrl +/−', () => {
  assert.equal(resolveFactor('auto', 0.8), 0.8);
  assert.equal(resolveFactor(1.15, 0.8), 1.15);
  assert.equal(stepPreference(0.8, 1), 0.85);
  assert.equal(stepPreference(0.8, -1), 0.75); // tự chỉnh tay được nhỏ hơn mức Tự động
  assert.equal(stepPreference(1.5, 1), 1.5);
  assert.equal(stepPreference(0.7, -1), 0.7);
});
