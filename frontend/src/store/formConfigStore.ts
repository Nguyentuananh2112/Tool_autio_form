import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import type { AdvisorAppliedMeta } from '@/types/advisor';
import type { DataSource, EmailConfig, QuestionRuleConfig, ScheduleConfig, SpssGroupConfig } from '@/types/campaign';

export interface AdvisorUndoSnapshot {
  rules: Record<string, QuestionRuleConfig>;
  groups: SpssGroupConfig[];
  advisorMeta: AdvisorAppliedMeta | null;
}

/** Bản nháp cấu hình của MỘT form (lưu trên máy để mở lại không mất). */
export interface FormConfig {
  name: string;
  rules: Record<string, QuestionRuleConfig>;
  groups: SpssGroupConfig[];
  dataSource: DataSource;
  excel: { fileName: string; records: Record<string, unknown>[]; validRows: number } | null;
  target: number;
  schedule: ScheduleConfig;
  proxy: string;
  useFallback: boolean;
  emailConfig?: EmailConfig;
  advisorMeta?: AdvisorAppliedMeta | null;
  advisorUndo?: AdvisorUndoSnapshot | null;
}

export const defaultFormConfig = (): FormConfig => ({
  name: '',
  rules: {},
  groups: [],
  dataSource: 'PROBABILITY',
  excel: null,
  target: 100,
  schedule: { mode: 'SCHEDULED', duration_minutes: 60, concurrency: 5 },
  proxy: '',
  useFallback: true,
  advisorMeta: null,
  advisorUndo: null,
});

interface FormConfigState {
  configs: Record<string, FormConfig>;
  updateRule: (formId: string, rule: QuestionRuleConfig) => void;
  patchRules: (formId: string, rules: QuestionRuleConfig[]) => void;
  upsertGroup: (formId: string, group: SpssGroupConfig) => void;
  removeGroup: (formId: string, groupId: string) => void;
  patchConfig: (formId: string, patch: Partial<FormConfig>) => void;
  applyAdvisorConfig: (
    formId: string,
    rules: QuestionRuleConfig[],
    groups: SpssGroupConfig[],
    meta: AdvisorAppliedMeta,
  ) => void;
  undoAdvisorConfig: (formId: string) => void;
  resetConfig: (formId: string) => void;
}

const withConfig = (state: FormConfigState, formId: string, change: (c: FormConfig) => FormConfig) => ({
  configs: { ...state.configs, [formId]: change(state.configs[formId] ?? defaultFormConfig()) },
});

export const useFormConfigStore = create<FormConfigState>()(
  persist(
    (set) => ({
      configs: {},
      updateRule: (formId, rule) =>
        set((s) =>
          withConfig(s, formId, (c) => {
            let advisorMeta = c.advisorMeta;
            const prevMeta = advisorMeta?.perQuestion[rule.entry_id];
            // Người dùng vừa tự kéo/chỉnh câu bị gắn cờ "Cần bạn tự chọn" → tự tắt cảnh báo ngay
            if (advisorMeta && prevMeta?.requiresManual) {
              advisorMeta = {
                ...advisorMeta,
                pendingManualCount: Math.max(0, advisorMeta.pendingManualCount - 1),
                perQuestion: {
                  ...advisorMeta.perQuestion,
                  [rule.entry_id]: { ...prevMeta, requiresManual: false },
                },
              };
            }
            return { ...c, advisorMeta, rules: { ...c.rules, [rule.entry_id]: rule } };
          }),
        ),
      patchRules: (formId, rules) =>
        set((s) =>
          withConfig(s, formId, (c) => ({
            ...c,
            rules: { ...c.rules, ...Object.fromEntries(rules.map((r) => [r.entry_id, { ...c.rules[r.entry_id], ...r }])) },
          })),
        ),
      upsertGroup: (formId, group) =>
        set((s) =>
          withConfig(s, formId, (c) => ({
            ...c,
            groups: [...c.groups.filter((g) => g.group_id !== group.group_id), group],
          })),
        ),
      removeGroup: (formId, groupId) =>
        set((s) => withConfig(s, formId, (c) => ({ ...c, groups: c.groups.filter((g) => g.group_id !== groupId) }))),
      patchConfig: (formId, patch) => set((s) => withConfig(s, formId, (c) => ({ ...c, ...patch }))),
      applyAdvisorConfig: (formId, rules, groups, meta) =>
        set((s) =>
          withConfig(s, formId, (c) => {
            const snapshot: AdvisorUndoSnapshot = {
              rules: { ...c.rules },
              groups: [...c.groups],
              advisorMeta: c.advisorMeta ?? null,
            };
            const nextRules = { ...c.rules };
            for (const rule of rules) {
              const existing = nextRules[rule.entry_id];
              // Giữ nguyên text_pool người dùng đã sinh/nhập sẵn nếu rule mới chỉ cập nhật answer_rate
              nextRules[rule.entry_id] = {
                ...existing,
                ...rule,
                text_pool: rule.text_pool?.length ? rule.text_pool : existing?.text_pool,
              };
            }
            const autoIds = new Set(groups.map((g) => g.group_id));
            const manualGroups = c.groups.filter((g) => !g.group_id.startsWith('spss_auto_') && !autoIds.has(g.group_id));
            return {
              ...c,
              rules: nextRules,
              groups: [...manualGroups, ...groups],
              advisorMeta: meta,
              advisorUndo: snapshot,
            };
          }),
        ),
      undoAdvisorConfig: (formId) =>
        set((s) =>
          withConfig(s, formId, (c) => {
            if (!c.advisorUndo) return c;
            return {
              ...c,
              rules: c.advisorUndo.rules,
              groups: c.advisorUndo.groups,
              advisorMeta: c.advisorUndo.advisorMeta,
              advisorUndo: null,
            };
          }),
        ),
      resetConfig: (formId) => set((s) => withConfig(s, formId, () => defaultFormConfig())),
    }),
    {
      name: 'autoform.form-configs',
      storage: createJSONStorage(() => localStorage),
      version: 1,
      // Dữ liệu Excel (tới 20.000 dòng) có thể vượt giới hạn ~5 MB của localStorage → không lưu nháp;
      // mở lại app thì quay về tỷ lệ %, người dùng chọn lại file nếu cần.
      partialize: (state) => ({
        configs: Object.fromEntries(
          Object.entries(state.configs).map(([id, c]) => [
            id,
            { ...c, excel: null, dataSource: 'PROBABILITY' as const, advisorUndo: null },
          ]),
        ),
      }),
    },
  ),
);

const EMPTY = defaultFormConfig();

export function useFormConfig(formId: string): FormConfig {
  return useFormConfigStore((s) => s.configs[formId] ?? EMPTY);
}
