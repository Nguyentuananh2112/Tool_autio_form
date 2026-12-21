import type { FormConfig } from '@/store/formConfigStore';
import type { EmailConfig, QuestionRuleConfig, ScheduleConfig, SpssGroupConfig } from '@/types/campaign';
import type { ParsedFormStructure, ParsedQuestion } from '@/types/form';

export const CONFIG_SCHEMA_VERSION = 1;

interface ExportedRuleEntry {
  title: string;
  type_id: number;
  rule: QuestionRuleConfig;
}

interface ExportedGroupEntry {
  group: SpssGroupConfig;
  entry_titles: string[];
  reversed_titles: string[];
}

export interface ExportedFormConfig {
  schema_version: number;
  exported_at: string;
  form_title: string;
  form_url: string;
  target: number;
  schedule: ScheduleConfig;
  emailConfig?: EmailConfig;
  rules: ExportedRuleEntry[];
  groups: ExportedGroupEntry[];
}

export interface ImportConfigResult {
  rules: QuestionRuleConfig[];
  groups: SpssGroupConfig[];
  target?: number;
  schedule?: ScheduleConfig;
  emailConfig?: EmailConfig;
  matchedCount: number;
  totalExported: number;
  matchedGroups: number;
  unmatchedTitles: string[];
}

const normalizeTitle = (text: string) =>
  text.normalize('NFC').toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim();

/** Đóng gói cấu hình form thành JSON sạch để chia sẻ nhóm (KHÔNG xuất proxy, API key, file Excel). */
export function serializeFormConfig(structure: ParsedFormStructure, config: FormConfig): ExportedFormConfig {
  const byId = new Map(structure.questions.map((q) => [q.entry_id, q]));
  const rules: ExportedRuleEntry[] = [];
  for (const rule of Object.values(config.rules)) {
    const q = byId.get(rule.entry_id);
    if (!q) continue;
    rules.push({ title: q.title, type_id: q.type_id, rule });
  }
  const groups: ExportedGroupEntry[] = config.groups.map((group) => ({
    group,
    entry_titles: group.entries.map((id) => byId.get(id)?.title ?? ''),
    reversed_titles: group.reversed_entries.map((id) => byId.get(id)?.title ?? ''),
  }));
  return {
    schema_version: CONFIG_SCHEMA_VERSION,
    exported_at: new Date().toISOString(),
    form_title: structure.title,
    form_url: structure.view_url,
    target: config.target,
    schedule: config.schedule,
    ...(config.emailConfig ? { emailConfig: config.emailConfig } : {}),
    rules,
    groups,
  };
}

/** So khớp 3 tầng khi nhập JSON: (1) entry_id → (2) tiêu đề chuẩn hóa + type_id → (3) báo câu không khớp. */
export function importFormConfig(rawJson: string, structure: ParsedFormStructure): ImportConfigResult {
  let parsed: Partial<ExportedFormConfig>;
  try {
    parsed = JSON.parse(rawJson) as Partial<ExportedFormConfig>;
  } catch {
    throw new Error('File cấu hình không phải JSON hợp lệ.');
  }
  if (!parsed || !Array.isArray(parsed.rules)) {
    throw new Error('File không đúng định dạng cấu hình Auto-Form.');
  }

  const byId = new Map(structure.questions.map((q) => [q.entry_id, q]));
  const byTitleType = new Map<string, ParsedQuestion>();
  const byTitleOnly = new Map<string, ParsedQuestion>();
  for (const q of structure.questions) {
    const norm = normalizeTitle(q.title);
    byTitleType.set(`${q.type_id}::${norm}`, q);
    if (!byTitleOnly.has(norm)) byTitleOnly.set(norm, q);
  }

  const findTarget = (entryId: string, title: string, typeId?: number): ParsedQuestion | undefined => {
    const direct = byId.get(entryId);
    if (direct && (typeId === undefined || direct.type_id === typeId)) return direct;
    const norm = normalizeTitle(title);
    if (typeId !== undefined) {
      const exact = byTitleType.get(`${typeId}::${norm}`);
      if (exact) return exact;
    }
    return byTitleOnly.get(norm);
  };

  const remappedRules: QuestionRuleConfig[] = [];
  const unmatchedTitles: string[] = [];
  const idMap = new Map<string, string>();

  for (const item of parsed.rules) {
    if (!item?.rule?.entry_id) continue;
    const targetQ = findTarget(item.rule.entry_id, item.title ?? '', item.type_id);
    if (!targetQ) {
      unmatchedTitles.push(item.title || item.rule.entry_id);
      continue;
    }
    idMap.set(item.rule.entry_id, targetQ.entry_id);
    const validOptions = new Set(targetQ.options.map((o) => o.value));
    const filteredWeights = item.rule.weights && targetQ.options.length > 0
      ? Object.fromEntries(Object.entries(item.rule.weights).filter(([k]) => validOptions.has(k)))
      : item.rule.weights;
    remappedRules.push({
      ...item.rule,
      entry_id: targetQ.entry_id,
      question_type: targetQ.type_id,
      weights: filteredWeights,
    });
  }

  const remappedGroups: SpssGroupConfig[] = [];
  for (const item of parsed.groups ?? []) {
    if (!item?.group) continue;
    const entries: string[] = [];
    item.group.entries.forEach((oldId, idx) => {
      const mapped = idMap.get(oldId) ?? findTarget(oldId, item.entry_titles?.[idx] ?? '')?.entry_id;
      if (mapped && !entries.includes(mapped)) entries.push(mapped);
    });
    if (entries.length < 2) continue;
    const reversed: string[] = [];
    item.group.reversed_entries.forEach((oldId, idx) => {
      const mapped = idMap.get(oldId) ?? findTarget(oldId, item.reversed_titles?.[idx] ?? '')?.entry_id;
      if (mapped && entries.includes(mapped) && !reversed.includes(mapped)) reversed.push(mapped);
    });
    remappedGroups.push({ ...item.group, entries, reversed_entries: reversed });
  }

  return {
    rules: remappedRules,
    groups: remappedGroups,
    target: typeof parsed.target === 'number' && parsed.target > 0 ? parsed.target : undefined,
    schedule: parsed.schedule,
    emailConfig: parsed.emailConfig,
    matchedCount: remappedRules.length,
    totalExported: parsed.rules.length,
    matchedGroups: remappedGroups.length,
    unmatchedTitles,
  };
}
