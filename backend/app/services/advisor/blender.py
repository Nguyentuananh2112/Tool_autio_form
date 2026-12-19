"""Ghép thống kê Sheet + AI Prior thành ConfigSuggestionResponse hoàn chỉnh (thuần CPU, deterministic)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from app.schemas.advisor_schema import (
    BlendStrength,
    BranchShare,
    BranchSummary,
    ConfigSuggestionResponse,
    DataTier,
    QuestionSourceBadge,
    QuestionSuggestion,
    SheetQualityReport,
    SpssGroupSuggestion,
)
from app.schemas.campaign_schema import QuestionRuleConfig
from app.schemas.form_schema import ParsedFormStructure
from app.services.advisor.ai_advisor import AiPriorMap
from app.services.advisor.sheet_profiler import (
    GridGroupStats,
    QuestionStats,
    SheetProfile,
    detect_question_kind,
    detect_sensitive,
)
from app.services.advisor.weight_math import (
    MIN_ENOUGH_PER_QUESTION,
    blend_checkbox,
    blend_single_choice,
    classify_overall_tier,
    classify_question_tier,
)

DEFAULT_SPSS_STD = 0.8
DEFAULT_SPSS_ALPHA = 0.82
LOW_ALPHA_THRESHOLD = 0.75


def _build_spss_groups(
    grids: Sequence[GridGroupStats], ai_prior: AiPriorMap | None
) -> list[SpssGroupSuggestion]:
    suggestions: list[SpssGroupSuggestion] = []
    for idx, g in enumerate(grids, start=1):
        span = g.scale_hi - g.scale_lo
        default_mean = round(g.scale_lo + span * 0.72, 2)
        ai_mean = ai_prior.grid_means.get(g.grid_item_id) if ai_prior else None
        prior_mean = (
            max(float(g.scale_lo), min(float(g.scale_hi), ai_mean)) if ai_mean is not None else default_mean
        )

        warning: str | None = None
        if g.n_effective >= MIN_ENOUGH_PER_QUESTION and g.mean is not None and g.std is not None:
            mean = g.mean
            std = round(max(0.3, min(2.5, g.std)), 2)
            if g.alpha is not None and g.alpha < LOW_ALPHA_THRESHOLD:
                alpha_target = 0.80
                warning = (
                    f"Độ tin cậy Alpha trong Sheet đang thấp ({g.alpha:.2f} < 0.75). "
                    "Đề xuất đặt mục tiêu 0.80 cho đợt chạy mới để cải thiện độ tin cậy tổng thể."
                )
            else:
                alpha_target = round(max(0.55, min(0.95, g.alpha if g.alpha is not None else DEFAULT_SPSS_ALPHA)), 2)
            r_val = (
                round(max(0.1, min(0.9, g.r_bar)), 3)
                if g.r_bar is not None and (g.alpha is None or g.alpha >= LOW_ALPHA_THRESHOLD)
                else None
            )
        elif g.n_effective > 0 and g.mean is not None:
            w = g.n_effective / (g.n_effective + 15.0)
            mean = round(w * g.mean + (1.0 - w) * prior_mean, 2)
            std = DEFAULT_SPSS_STD
            alpha_target = DEFAULT_SPSS_ALPHA
            r_val = None
            warning = (
                f"Mới có {g.n_effective} phản hồi cho khối này — đã giữ độ lệch chuẩn ({std}) "
                f"và Alpha ({alpha_target}) ở mức ổn định."
            )
        else:
            mean = round(prior_mean, 2)
            std = DEFAULT_SPSS_STD
            alpha_target = DEFAULT_SPSS_ALPHA
            r_val = None

        suggestions.append(
            SpssGroupSuggestion(
                group_id=f"spss_auto_{idx}",
                name=g.name,
                entries=list(g.entries),
                n_effective=g.n_effective,
                mean=mean,
                std=std,
                r=r_val,
                alpha_target=alpha_target,
                observed_mean=g.mean,
                observed_std=g.std,
                observed_alpha=g.alpha,
                warning=warning,
                recommended_checked=True,
            )
        )
    return suggestions


def _section_title(structure: ParsedFormStructure, section_id: int | None) -> str | None:
    if section_id is None or section_id == -2:
        return None
    if section_id == -3:
        return "Gửi biểu mẫu"
    found = next((s.title for s in structure.sections if s.section_item_id == section_id), None)
    return found or "Trang tiếp theo"


def build_suggestion(
    structure: ParsedFormStructure,
    profile: SheetProfile,
    *,
    source_kind: Literal["SHEET_URL", "FILE", "AI_ONLY"],
    ai_prior: AiPriorMap | None = None,
    blend_strength: BlendStrength = BlendStrength.SMOOTH,
    keep_min_one_percent: bool = False,
    elapsed_ms: int = 0,
) -> ConfigSuggestionResponse:
    overall_tier = classify_overall_tier(profile.valid_rows)
    questions: list[QuestionSuggestion] = []
    sensitive_entries: list[str] = []
    branches: list[BranchSummary] = []
    text_with_examples = 0

    for question in structure.questions:
        stats = profile.question_stats.get(question.entry_id) or QuestionStats(entry_id=question.entry_id)
        q_prior = ai_prior.questions.get(question.entry_id) if ai_prior else None

        kind = q_prior.kind if q_prior else detect_question_kind(question)
        q_tier = classify_question_tier(stats.n_effective, len(question.choice_options))

        keyword_reason = detect_sensitive(question)
        ai_sensitive_reason = q_prior.sensitive_reason if (q_prior and q_prior.is_sensitive) else None
        manual_reason = keyword_reason or ai_sensitive_reason
        requires_manual = bool(manual_reason)
        if requires_manual:
            sensitive_entries.append(question.entry_id)

        answer_rate = 100.0
        if not question.is_required and stats.n_reached >= 10:
            answer_rate = round(max(5.0, min(100.0, (stats.n_effective / stats.n_reached) * 100.0)))

        raw_weights: dict[str, float] = {}
        weights_by_blend: dict[str, dict[str, float]] = {}
        weights_with_floor: dict[str, float] = {}

        if question.is_text:
            rule = QuestionRuleConfig(
                entry_id=question.entry_id,
                question_type=question.type_id,
                answer_rate=answer_rate,
                ai_context=structure.title,
            )
            if stats.reference_examples:
                text_with_examples += 1
        elif question.is_multi_select:
            chosen, raw_weights, weights_by_blend, min_c, max_c = blend_checkbox(
                question, stats, q_tier, q_prior, blend_strength
            )
            rule = QuestionRuleConfig(
                entry_id=question.entry_id,
                question_type=question.type_id,
                weights=chosen,
                min_checked=min_c,
                max_checked=max_c,
                other_text_pool=list(stats.other_samples),
                answer_rate=answer_rate,
            )
        elif question.options:
            chosen, raw_weights, weights_by_blend, weights_with_floor = blend_single_choice(
                question, stats, q_tier, kind, q_prior, blend_strength, keep_min_one_percent
            )
            rule = QuestionRuleConfig(
                entry_id=question.entry_id,
                question_type=question.type_id,
                weights=chosen,
                other_text_pool=list(stats.other_samples),
                answer_rate=answer_rate,
            )
            if any(o.jump_to_section_id not in (None, -2) for o in question.options):
                branches.append(
                    BranchSummary(
                        entry_id=question.entry_id,
                        title=question.title,
                        shares=[
                            BranchShare(
                                label=o.label,
                                percent=float(chosen.get(o.value, 0.0)),
                                target_title=_section_title(structure, o.jump_to_section_id),
                            )
                            for o in question.choice_options
                        ],
                    )
                )
        else:
            rule = QuestionRuleConfig(
                entry_id=question.entry_id,
                question_type=question.type_id,
                answer_rate=answer_rate,
            )

        if requires_manual:
            source = QuestionSourceBadge.MANUAL
        elif q_tier == DataTier.SUFFICIENT:
            source = QuestionSourceBadge.SHEET
        elif q_tier == DataTier.SMALL:
            source = QuestionSourceBadge.BLENDED
        else:
            source = QuestionSourceBadge.AI if ai_prior is not None else QuestionSourceBadge.MANUAL

        questions.append(
            QuestionSuggestion(
                entry_id=question.entry_id,
                title=question.row_label or question.title,
                page_index=question.page_index,
                question_type=question.type_id,
                tier=q_tier,
                source=source,
                kind=kind,
                n_effective=stats.n_effective,
                matched_column=stats.matched_column,
                rule=rule,
                raw_weights=raw_weights,
                weights_by_blend=weights_by_blend,
                weights_with_floor=weights_with_floor,
                requires_manual_choice=requires_manual,
                manual_reason=manual_reason,
                reference_examples=list(stats.reference_examples),
                other_samples=list(stats.other_samples),
            )
        )

    spss_groups = _build_spss_groups(profile.grid_groups, ai_prior)
    quality = SheetQualityReport(
        source_kind=source_kind,
        total_rows=profile.total_rows,
        valid_rows=profile.valid_rows,
        invalid_rows=profile.invalid_rows,
        straight_liner_rows=profile.straight_liner_rows,
        matched_questions=profile.matched_questions,
        total_questions=len(structure.questions),
        zero_option_count=profile.zero_option_count,
        warnings=list(profile.warnings),
    )

    return ConfigSuggestionResponse(
        tier=overall_tier,
        used_ai=ai_prior is not None,
        model=ai_prior.model if ai_prior else None,
        elapsed_ms=elapsed_ms,
        quality=quality,
        questions=questions,
        spss_groups=spss_groups,
        branches=branches,
        sensitive_entries=sensitive_entries,
        text_with_examples=text_with_examples,
    )
