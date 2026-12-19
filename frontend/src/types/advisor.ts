// Khớp với backend/app/schemas/advisor_schema.py (SPEC-025)

import type { QuestionRuleConfig } from './campaign';

export type DataTier = 'EMPTY' | 'SMALL' | 'SUFFICIENT';
export type BlendStrength = 'SMOOTH' | 'BALANCED' | 'STRICT';
export type QuestionKind = 'ORDINAL' | 'CATEGORICAL' | 'MULTI_SELECT' | 'TEXT' | 'DATE_TIME';
export type QuestionSourceBadge = 'SHEET' | 'BLENDED' | 'AI' | 'MANUAL';
export type SourceKind = 'SHEET_URL' | 'FILE' | 'AI_ONLY';

export interface QuestionSuggestion {
  entry_id: string;
  title: string;
  page_index: number;
  question_type: number;
  tier: DataTier;
  source: QuestionSourceBadge;
  kind: QuestionKind;
  n_effective: number;
  matched_column: string | null;
  rule: QuestionRuleConfig;
  raw_weights: Record<string, number>;
  weights_by_blend: Record<string, Record<string, number>>;
  weights_with_floor: Record<string, number>;
  requires_manual_choice: boolean;
  manual_reason: string | null;
  reference_examples: string[];
  other_samples: string[];
}

export interface SpssGroupSuggestion {
  group_id: string;
  name: string;
  entries: string[];
  n_effective: number;
  mean: number;
  std: number;
  r: number | null;
  alpha_target: number;
  observed_mean: number | null;
  observed_std: number | null;
  observed_alpha: number | null;
  warning: string | null;
  recommended_checked: boolean;
}

export interface BranchShare {
  label: string;
  percent: number;
  target_title: string | null;
}

export interface BranchSummary {
  entry_id: string;
  title: string;
  shares: BranchShare[];
}

export interface SheetQualityReport {
  source_kind: SourceKind;
  total_rows: number;
  valid_rows: number;
  invalid_rows: number;
  straight_liner_rows: number;
  matched_questions: number;
  total_questions: number;
  zero_option_count: number;
  warnings: string[];
}

export interface ConfigSuggestionResponse {
  tier: DataTier;
  used_ai: boolean;
  model: string | null;
  elapsed_ms: number;
  quality: SheetQualityReport;
  questions: QuestionSuggestion[];
  spss_groups: SpssGroupSuggestion[];
  branches: BranchSummary[];
  sensitive_entries: string[];
  text_with_examples: number;
}

export interface QuestionAdvisorMeta {
  source: QuestionSourceBadge;
  kind: QuestionKind;
  nEffective: number;
  requiresManual: boolean;
  manualReason?: string | null;
  referenceExamples?: string[];
}

export interface AdvisorAppliedMeta {
  tier: DataTier;
  sourceKind: SourceKind;
  validRows: number;
  appliedCount: number;
  spssCount: number;
  pendingManualCount: number;
  appliedAt: string;
  perQuestion: Record<string, QuestionAdvisorMeta>;
}

export type SensitiveChoice = { mode: 'skip' } | { mode: 'sheet' } | { mode: 'fixed'; value: string };
