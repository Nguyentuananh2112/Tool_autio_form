import type {
  AdvisorAppliedMeta,
  BlendStrength,
  ConfigSuggestionResponse,
  QuestionAdvisorMeta,
  QuestionSuggestion,
  SensitiveChoice,
} from '@/types/advisor';
import type { QuestionRuleConfig, SpssGroupConfig } from '@/types/campaign';

export interface ApplyAdvisorOptions {
  blend: BlendStrength;
  keepMinOne: boolean;
  selectedGroupIds: Set<string>;
  sensitiveDecisions: Record<string, SensitiveChoice>;
  useTextReferences: boolean;
}

/** Lấy trọng số đúng theo mức làm mượt (TH 2) hoặc sàn 1% (TH 3) mà không cần gọi lại API. */
export function resolveWeights(
  q: QuestionSuggestion,
  blend: BlendStrength,
  keepMinOne: boolean,
): Record<string, number> {
  if (q.tier === 'SMALL' && q.weights_by_blend[blend]) {
    return q.weights_by_blend[blend] ?? q.rule.weights ?? {};
  }
  if (q.tier === 'SUFFICIENT' && keepMinOne && Object.keys(q.weights_with_floor).length > 0) {
    return q.weights_with_floor;
  }
  return q.rule.weights ?? {};
}

export function buildAppliedConfig(
  suggestion: ConfigSuggestionResponse,
  options: ApplyAdvisorOptions,
): { rules: QuestionRuleConfig[]; groups: SpssGroupConfig[]; meta: AdvisorAppliedMeta } {
  const rules: QuestionRuleConfig[] = [];
  const perQuestion: Record<string, QuestionAdvisorMeta> = {};
  let appliedCount = 0;
  let pendingManualCount = 0;

  for (const q of suggestion.questions) {
    const decision = options.sensitiveDecisions[q.entry_id];
    const refExamples = options.useTextReferences && q.reference_examples.length > 0 ? q.reference_examples : undefined;

    if (q.requires_manual_choice) {
      if (!decision || decision.mode === 'skip') {
        pendingManualCount += 1;
        perQuestion[q.entry_id] = {
          source: 'MANUAL',
          kind: q.kind,
          nEffective: q.n_effective,
          requiresManual: true,
          manualReason: q.manual_reason,
          referenceExamples: refExamples,
        };
        continue;
      }
      if (decision.mode === 'fixed') {
        appliedCount += 1;
        const allKeys = Object.keys(q.rule.weights ?? {});
        const fixedWeights = Object.fromEntries(allKeys.map((k) => [k, k === decision.value ? 100 : 0]));
        fixedWeights[decision.value] = 100;
        rules.push({
          ...q.rule,
          strategy: 'AUTO',
          fixed_value: null,
          weights: fixedWeights,
        });
        perQuestion[q.entry_id] = {
          source: 'MANUAL',
          kind: q.kind,
          nEffective: q.n_effective,
          requiresManual: false,
          referenceExamples: refExamples,
        };
        continue;
      }
    }

    appliedCount += 1;
    const weights = resolveWeights(q, options.blend, options.keepMinOne);
    rules.push({
      ...q.rule,
      strategy: 'AUTO',
      weights: Object.keys(weights).length > 0 ? weights : q.rule.weights,
    });
    perQuestion[q.entry_id] = {
      source: q.requires_manual_choice ? 'SHEET' : q.source,
      kind: q.kind,
      nEffective: q.n_effective,
      requiresManual: false,
      referenceExamples: refExamples,
    };
  }

  const groups: SpssGroupConfig[] = suggestion.spss_groups
    .filter((g) => options.selectedGroupIds.has(g.group_id))
    .map((g) => ({
      group_id: g.group_id,
      name: g.name,
      mean: g.mean,
      std: g.std,
      r: g.r,
      alpha_target: g.alpha_target,
      entries: g.entries,
      reversed_entries: [],
      calibrate: true,
    }));

  const meta: AdvisorAppliedMeta = {
    tier: suggestion.tier,
    sourceKind: suggestion.quality.source_kind,
    validRows: suggestion.quality.valid_rows,
    appliedCount,
    spssCount: groups.length,
    pendingManualCount,
    appliedAt: new Date().toISOString(),
    perQuestion,
  };

  return { rules, groups, meta };
}
