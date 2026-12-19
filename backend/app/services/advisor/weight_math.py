"""Toán học làm mượt Bayesian (Dirichlet-Multinomial / Beta-Binomial) và chuẩn hóa % nguyên."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from app.schemas.advisor_schema import BlendStrength, DataTier, QuestionKind
from app.schemas.form_schema import OTHER_OPTION_VALUE, ParsedQuestion
from app.services.advisor.ai_advisor import CleanQuestionPrior
from app.services.advisor.sheet_profiler import QuestionStats, detect_max_checked

MIN_ENOUGH_OVERALL = 50
MIN_ENOUGH_PER_QUESTION = 30
MIN_PER_OPTION = 5
MAX_ENOUGH_CAP = 80


def enough_threshold(option_count: int) -> int:
    return min(MAX_ENOUGH_CAP, max(MIN_ENOUGH_PER_QUESTION, MIN_PER_OPTION * max(2, option_count)))


def classify_overall_tier(valid_rows: int) -> DataTier:
    if valid_rows <= 0:
        return DataTier.EMPTY
    if valid_rows < MIN_ENOUGH_OVERALL:
        return DataTier.SMALL
    return DataTier.SUFFICIENT


def classify_question_tier(n_effective: int, option_count: int) -> DataTier:
    if n_effective <= 0:
        return DataTier.EMPTY
    if n_effective < enough_threshold(option_count):
        return DataTier.SMALL
    return DataTier.SUFFICIENT


def normalize_int_percents(raw: dict[str, float], order: Sequence[str]) -> dict[str, float]:
    """Chuẩn hóa thành số nguyên % có tổng ĐÚNG = 100 (Largest Remainder — khớp frontend presets.ts)."""
    values = [max(0.0, float(raw.get(k, 0.0))) for k in order]
    total = sum(values)
    if not order:
        return {}
    if total <= 0:
        return {k: 0.0 for k in order}
    scaled = [(v * 100.0) / total for v in values]
    floored = [int(v) for v in scaled]
    remainder = 100 - sum(floored)
    ranked = sorted(range(len(order)), key=lambda i: -(scaled[i] - floored[i]))
    for idx in ranked:
        if remainder <= 0:
            break
        floored[idx] += 1
        remainder -= 1
    return {order[i]: float(floored[i]) for i in range(len(order))}


def apply_floor_one_percent(weights: dict[str, float], question: ParsedQuestion) -> dict[str, float]:
    """Giữ tối thiểu 1% cho các đáp án thường chưa có ai chọn (không bật Mục khác nếu chưa có mẫu)."""
    order = [o.value for o in question.options]
    bumped: dict[str, float] = {}
    for opt in question.options:
        val = float(weights.get(opt.value, 0.0))
        bumped[opt.value] = 1.0 if (not opt.is_other and val <= 0) else val
    return normalize_int_percents(bumped, order)


def _fallback_single_prior(question: ParsedQuestion, kind: QuestionKind) -> dict[str, float]:
    """Tiên nghiệm nội bộ khi không gọi AI (VD nhánh ít dòng bên trong Sheet TH 3)."""
    regular = question.choice_options
    k = len(regular)
    if k == 0:
        return {}
    if kind == QuestionKind.ORDINAL and k >= 4:
        center = (k - 1) * 0.65
        spread = max(k / 3.5, 0.8)
        raw = [float(np.exp(-((i - center) ** 2) / (2 * spread**2))) for i in range(k)]
    else:
        raw = [1.0] * k
    total = sum(raw)
    probs = {regular[i].value: raw[i] / total for i in range(k)}
    if question.has_other:
        probs[OTHER_OPTION_VALUE] = 0.0
    return probs


def _pseudo_count(strength: BlendStrength, k: int) -> float:
    if strength == BlendStrength.SMOOTH:
        return float(max(20, 4 * k))
    if strength == BlendStrength.BALANCED:
        return float(max(10, 2 * k))
    return 2.0


def _checkbox_pseudo_count(strength: BlendStrength) -> float:
    if strength == BlendStrength.SMOOTH:
        return 16.0
    if strength == BlendStrength.BALANCED:
        return 8.0
    return 2.0


def blend_single_choice(
    question: ParsedQuestion,
    stats: QuestionStats,
    tier: DataTier,
    kind: QuestionKind,
    ai_prior: CleanQuestionPrior | None,
    requested_blend: BlendStrength,
    keep_min_one_percent: bool,
) -> tuple[dict[str, float], dict[str, float], dict[str, dict[str, float]], dict[str, float]]:
    order = [o.value for o in question.options]
    k = max(2, len(question.choice_options))
    prior = ai_prior.probs if ai_prior and ai_prior.probs else _fallback_single_prior(question, kind)
    allow_other = bool(stats.other_samples)
    if not allow_other and OTHER_OPTION_VALUE in prior:
        prior = {key: (0.0 if key == OTHER_OPTION_VALUE else val) for key, val in prior.items()}
        s_p = sum(prior.values())
        if s_p > 0:
            prior = {key: val / s_p for key, val in prior.items()}

    n = stats.n_effective
    raw_weights = (
        normalize_int_percents({v: float(stats.counts.get(v, 0)) for v in order}, order) if n > 0 else {}
    )
    if not allow_other and OTHER_OPTION_VALUE in raw_weights and raw_weights[OTHER_OPTION_VALUE] > 0:
        raw_weights = normalize_int_percents(
            {v: (0.0 if v == OTHER_OPTION_VALUE else raw_weights[v]) for v in order}, order
        )

    weights_by_blend: dict[str, dict[str, float]] = {}
    if tier == DataTier.EMPTY:
        chosen = normalize_int_percents(prior, order)
        for st in BlendStrength:
            weights_by_blend[st.value] = dict(chosen)
        return chosen, raw_weights, weights_by_blend, apply_floor_one_percent(chosen, question)

    for st in BlendStrength:
        m = _pseudo_count(st, k)
        post = {
            v: (0.0 if (v == OTHER_OPTION_VALUE and not allow_other) else (stats.counts.get(v, 0) + m * prior.get(v, 0.0)) / (n + m))
            for v in order
        }
        weights_by_blend[st.value] = normalize_int_percents(post, order)

    if tier == DataTier.SUFFICIENT:
        floored = apply_floor_one_percent(raw_weights, question)
        chosen = floored if keep_min_one_percent else raw_weights
        return chosen, raw_weights, weights_by_blend, floored

    chosen = weights_by_blend[requested_blend.value]
    return chosen, raw_weights, weights_by_blend, apply_floor_one_percent(chosen, question)


def blend_checkbox(
    question: ParsedQuestion,
    stats: QuestionStats,
    tier: DataTier,
    ai_prior: CleanQuestionPrior | None,
    requested_blend: BlendStrength,
) -> tuple[dict[str, float], dict[str, float], dict[str, dict[str, float]], int, int | None]:
    order = [o.value for o in question.options]
    allow_other = bool(stats.other_samples)
    title_max = detect_max_checked(question)
    n = stats.n_effective

    default_p = 0.35
    prior = {
        o.value: (
            0.0
            if (o.is_other and not allow_other)
            else (ai_prior.probs.get(o.value, default_p) if ai_prior and ai_prior.probs else (0.0 if o.is_other else default_p))
        )
        for o in question.options
    }
    raw_weights = (
        {
            v: (0.0 if (v == OTHER_OPTION_VALUE and not allow_other) else round((stats.counts.get(v, 0) / n) * 100.0))
            for v in order
        }
        if n > 0
        else {}
    )

    weights_by_blend: dict[str, dict[str, float]] = {}
    if tier == DataTier.EMPTY:
        chosen = {v: round(prior[v] * 100.0) for v in order}
        for st in BlendStrength:
            weights_by_blend[st.value] = dict(chosen)
    else:
        for st in BlendStrength:
            m0 = _checkbox_pseudo_count(st)
            weights_by_blend[st.value] = {
                v: (
                    0.0
                    if (v == OTHER_OPTION_VALUE and not allow_other)
                    else round(((stats.counts.get(v, 0) + m0 * prior[v]) / (n + m0)) * 100.0)
                )
                for v in order
            }
        chosen = raw_weights if tier == DataTier.SUFFICIENT else weights_by_blend[requested_blend.value]

    min_checked = 1 if question.is_required else 0
    max_checked = title_max
    if max_checked is None:
        if tier == DataTier.SUFFICIENT and len(stats.checked_lengths) >= 10:
            p05 = int(np.percentile(stats.checked_lengths, 5))
            p95 = int(np.percentile(stats.checked_lengths, 95))
            min_checked = max(min_checked, min(p05, len(question.options)))
            max_checked = max(min_checked, min(p95, len(question.options)))
        elif ai_prior and ai_prior.max_checked is not None:
            max_checked = min(ai_prior.max_checked, len(question.options))
            if ai_prior.min_checked is not None:
                min_checked = max(min_checked, min(ai_prior.min_checked, max_checked))
    elif max_checked < min_checked:
        min_checked = max_checked

    return chosen, raw_weights, weights_by_blend, min_checked, max_checked
