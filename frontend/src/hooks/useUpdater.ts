import { useCallback, useEffect, useState } from 'react';

import type { UpdateInfo } from '@/types/settings';

/** Luồng cập nhật (artboard 5). Chỉ hoạt động trong app desktop — vỏ desktop cung cấp `window.autoformDesktop.updater`. */
export type UpdatePhase = 'idle' | 'checking' | 'available' | 'downloading' | 'ready' | 'error';

const SNOOZE_KEY = 'autoform.update-snoozed';

export interface Updater {
  supported: boolean;
  phase: UpdatePhase;
  /** Người dùng đã bấm "Để sau" cho phiên bản này (chỉ ẩn banner nhắc, không ẩn trong Cài đặt — BUG-024). */
  snoozed: boolean;
  info: UpdateInfo | null;
  progress: number;
  error: string | null;
  dialogOpen: boolean;
  check: (options?: { manual?: boolean }) => Promise<void>;
  openDialog: () => void;
  closeDialog: () => void;
  snooze: () => void;
  download: () => Promise<void>;
  installNow: () => Promise<void>;
  installOnQuit: () => Promise<void>;
}

export function useUpdater(autoCheck = true): Updater {
  const bridge = window.autoformDesktop?.updater;
  const [phase, setPhase] = useState<UpdatePhase>('idle');
  const [info, setInfo] = useState<UpdateInfo | null>(null);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [snoozedVersion, setSnoozedVersion] = useState<string | null>(() => localStorage.getItem(SNOOZE_KEY));

  const check = useCallback(async (options?: { manual?: boolean }) => {
    if (!bridge) return;
    const manual = Boolean(options?.manual);
    if (manual) {
      localStorage.removeItem(SNOOZE_KEY);
      setSnoozedVersion(null);
    }
    setError(null);
    setPhase('checking');
    try {
      const found = await bridge.check();
      setInfo(found);
      setPhase(found ? 'available' : 'idle');
      if (manual && found) setDialogOpen(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không kiểm tra được bản cập nhật.');
      setPhase('error');
    }
  }, [bridge]);

  useEffect(() => {
    if (autoCheck) void check();
  }, [autoCheck, check]);

  const download = useCallback(async () => {
    if (!bridge) return;
    setError(null);
    setPhase('downloading');
    setProgress(0);
    try {
      await bridge.download(setProgress);
      setPhase('ready');
      setDialogOpen(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Tải bản cập nhật thất bại.');
      setPhase('error');
    }
  }, [bridge]);

  const snoozed = info !== null && snoozedVersion === info.version;

  return {
    supported: Boolean(bridge),
    phase,
    snoozed,
    info,
    progress,
    error,
    dialogOpen,
    check,
    openDialog: () => setDialogOpen(true),
    closeDialog: () => setDialogOpen(false),
    snooze: () => {
      if (info) {
        localStorage.setItem(SNOOZE_KEY, info.version);
        setSnoozedVersion(info.version);
      }
      setDialogOpen(false);
    },
    download,
    installNow: async () => {
      await bridge?.installAndRestart();
    },
    installOnQuit: async () => {
      await bridge?.installOnQuit();
      setDialogOpen(false);
    },
  };
}
