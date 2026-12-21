"""Sinh cả cột N câu trả lời cho một câu hỏi (vector hóa bằng numpy, dev-notes PERF-001)."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date, time, timedelta

import numpy as np

from app.schemas.campaign_schema import QuestionRuleConfig, RuleStrategy
from app.schemas.form_schema import OTHER_OPTION_VALUE, ParsedQuestion, QuestionType, QuestionValidation, ValidationKind
from app.schemas.logic_schema import AttitudeItem, TextSentiment
from app.services.logic.attitude import copula_picks, item_latent, pool_for, sentiment_of
from app.services.logic.ordering import ordered_values
from app.services.spss.answers import ANSWER_KIND_CHOICE, ANSWER_KIND_DATE, ANSWER_KIND_TEXT, ANSWER_KIND_TIME, Answer
from app.services.spss.email_gen import generate_emails
from app.services.spss.group_plan import GroupPlan, sample_group_codes
from app.services.spss.scales import numeric_codes
from app.services.spss.validation import resolve_weights

# (câu được bốc, rng, toàn bộ pool của câu hỏi) -> câu đã biến thể; xem services/text_mutation.py
TextMutator = Callable[[str, np.random.Generator, Sequence[str]], str]
Column = list[Answer | None]

DEFAULT_TIME_START = time(8, 0)
DEFAULT_TIME_END = time(21, 0)


@dataclass(slots=True)
class LogicInput:
    """Phần soát logic áp lên một câu: thái độ chung của nhóm và ô loại trừ."""

    factor: np.ndarray | None = None  # nhân tố thái độ (n,) của nhóm chứa câu này
    loading: float = 0.0
    item: AttitudeItem | None = None  # câu lựa chọn thuộc nhóm thái độ
    text_labels: dict[str, TextSentiment] | None = None  # câu tự luận chọn câu mẫu theo thái độ
    exclusive: frozenset[str] = field(default_factory=frozenset)


class ColumnBuilder:
    def __init__(self, rng: np.random.Generator, text_mutator: TextMutator | None = None) -> None:
        self._rng = rng
        self._text_mutator = text_mutator

    # ---------------------------------------------------------------- entry
    @property
    def rng(self) -> np.random.Generator:
        return self._rng

    def for_group(
        self, plan: GroupPlan, n: int, shared: np.ndarray | None = None, loading: float = 0.0
    ) -> dict[str, Column]:
        codes = sample_group_codes(plan, n, self._rng, shared, loading)
        columns: dict[str, Column] = {}
        for j, question in enumerate(plan.questions):
            column = codes[:, j]
            if question.entry_id in plan.reversed_entries:
                column = plan.lo + plan.hi - column
            options = question.choice_options
            columns[question.entry_id] = [
                Answer(values=[options[int(code) - plan.lo].value], numeric_value=float(code)) for code in column
            ]
        return columns

    def for_question(
        self, question: ParsedQuestion, rule: QuestionRuleConfig | None, n: int, logic: LogicInput | None = None
    ) -> Column:
        strategy = rule.strategy if rule else RuleStrategy.AUTO
        if strategy == RuleStrategy.SKIP:
            return [None] * n
        if strategy == RuleStrategy.FIXED:
            assert rule is not None
            return self._fixed(question, rule, n)

        mask = self._answer_mask(question, rule, n)
        if question.is_text:
            return self._text(question, rule, mask, logic)
        if question.type_id == QuestionType.DATE:
            return self._date(rule, mask)
        if question.type_id == QuestionType.TIME:
            return self._time(rule, mask)
        if question.is_multi_select:
            return self._checkbox(question, rule, mask, logic.exclusive if logic else frozenset())
        return self._single_choice(question, rule, mask, logic)

    # -------------------------------------------------------------- helpers
    def _answer_mask(self, question: ParsedQuestion, rule: QuestionRuleConfig | None, n: int) -> np.ndarray:
        if question.is_required or rule is None or rule.answer_rate >= 100.0:
            return np.ones(n, dtype=bool)
        return self._rng.uniform(0.0, 100.0, size=n) < rule.answer_rate

    def pick_text(self, pool: list[str]) -> str:
        text = pool[int(self._rng.integers(len(pool)))]
        if self._text_mutator is not None:
            text = self._text_mutator(text, self._rng, pool)
        return text

    # ---------------------------------------------------------------- types
    def _single_choice(
        self, question: ParsedQuestion, rule: QuestionRuleConfig | None, mask: np.ndarray, logic: LogicInput | None
    ) -> Column:
        n = mask.size
        options, weights = resolve_weights(question, rule)
        total = weights.sum()
        if total <= 0:
            return [None] * n
        if logic is not None and logic.item is not None and logic.factor is not None:
            index_of = {option.value: i for i, option in enumerate(options)}
            ordered_index = [index_of[value] for value in ordered_values(question, logic.item)]
            latent = item_latent(logic.factor, logic.loading, self._rng)
            picks = copula_picks(options, weights, ordered_index, latent, self._rng)
            if picks is None:
                return [None] * n
        else:
            picks = self._rng.choice(len(options), size=n, p=weights / total)
        codes = numeric_codes(question)
        other_pool = rule.other_text_pool if rule else []

        column: Column = []
        for i in range(n):
            if not mask[i]:
                column.append(None)
                continue
            option = options[int(picks[i])]
            if option.is_other:
                column.append(Answer(
                    values=[OTHER_OPTION_VALUE], other_text=self.pick_text(other_pool),
                    numeric_value=codes[OTHER_OPTION_VALUE],
                ))
            else:
                column.append(Answer(values=[option.value], numeric_value=codes.get(option.value)))
        return column

    def _checkbox(
        self, question: ParsedQuestion, rule: QuestionRuleConfig | None, mask: np.ndarray, exclusive: frozenset[str]
    ) -> Column:
        n = mask.size
        options, probabilities = resolve_weights(question, rule)
        k = len(options)
        other_pool = rule.other_text_pool if rule else []
        fillable = np.array([not (o.is_other and not other_pool) for o in options])

        val = question.validation
        min_checked = rule.min_checked if rule and rule.min_checked > 0 else (val.min_checked or 0 if val else 0)
        if question.is_required:
            min_checked = max(min_checked, 1)
        min_checked = min(min_checked, int(fillable.sum()))
        raw_max = (rule.max_checked if rule and rule.max_checked else None) or (val.max_checked if val else None)
        max_checked = min(raw_max if raw_max else k, k)
        max_checked = max(max_checked, min_checked)

        selected = self._rng.uniform(0.0, 100.0, size=(n, k)) < probabilities  # 0% không bao giờ, 100% luôn chọn

        column: Column = []
        for i in range(n):
            if not mask[i]:
                column.append(None)
                continue
            chosen = [j for j in np.flatnonzero(selected[i]) if fillable[j]]
            if len(chosen) < min_checked:
                # Lấy bù theo trọng số cao nhất (hòa thì ngẫu nhiên)
                remaining = [j for j in range(k) if fillable[j] and j not in chosen]
                tie_breaker = self._rng.random(k)
                remaining.sort(key=lambda j: (-probabilities[j], tie_breaker[j]))
                chosen.extend(remaining[: min_checked - len(chosen)])
            if len(chosen) > max_checked:
                chosen = list(self._rng.choice(chosen, size=max_checked, replace=False))
            chosen = self._resolve_exclusive(options, chosen, exclusive, min_checked)
            if not chosen:
                column.append(None)
                continue
            chosen_sorted = sorted(int(j) for j in chosen)
            other_text = self.pick_text(other_pool) if any(options[j].is_other for j in chosen_sorted) else None
            column.append(Answer(values=[options[j].value for j in chosen_sorted], other_text=other_text))
        return column

    def _resolve_exclusive(self, options, chosen: list, exclusive: frozenset[str], min_checked: int) -> list:
        """Ô loại trừ không đi kèm ô khác: giữ riêng nó (xác suất 1/số ô) hoặc bỏ nó đi."""
        hits = [j for j in chosen if options[j].value in exclusive]
        if not hits or len(chosen) == 1:
            return chosen
        if min_checked <= 1 and self._rng.uniform() < 1.0 / len(chosen):
            return [hits[0]]
        return [j for j in chosen if options[j].value not in exclusive]

    def _text(
        self, question: ParsedQuestion, rule: QuestionRuleConfig | None, mask: np.ndarray, logic: LogicInput | None
    ) -> Column:
        pool = rule.text_pool if rule else []
        val = question.validation
        if not pool:
            if val is not None:
                return self._validated_text(val, mask)
            return [None] * mask.size
        if logic is None or logic.text_labels is None or logic.factor is None:
            return [
                Answer(values=[self._fit_length(self.pick_text(pool), val)], kind=ANSWER_KIND_TEXT) if mask[i] else None
                for i in range(mask.size)
            ]
        labels = logic.text_labels
        pools = {sentiment: pool_for(pool, labels, sentiment) for sentiment in TextSentiment}
        return [
            Answer(values=[self._fit_length(self.pick_text(pools[sentiment_of(float(logic.factor[i]))]), val)], kind=ANSWER_KIND_TEXT)
            if mask[i] else None
            for i in range(mask.size)
        ]

    def _validated_text(self, val: QuestionValidation, mask: np.ndarray) -> Column:
        n = mask.size
        if val.kind == ValidationKind.NUMBER:
            lo = val.min_value if val.min_value is not None else (val.max_value - 20.0 if val.max_value is not None else 1.0)
            hi = val.max_value if val.max_value is not None else (lo + 20.0)
            if hi < lo:
                hi = lo
            if val.integer_only:
                picks = self._rng.integers(int(np.ceil(lo)), max(int(np.ceil(lo)), int(np.floor(hi))) + 1, size=n)
                return [Answer(values=[str(int(picks[i]))], kind=ANSWER_KIND_TEXT) if mask[i] else None for i in range(n)]
            picks = self._rng.uniform(lo, hi, size=n)
            return [Answer(values=[f"{picks[i]:.1f}"], kind=ANSWER_KIND_TEXT) if mask[i] else None for i in range(n)]
        if val.kind == ValidationKind.EMAIL:
            emails = generate_emails(n, self._rng)
            return [Answer(values=[emails[i]], kind=ANSWER_KIND_TEXT) if mask[i] else None for i in range(n)]
        if val.kind == ValidationKind.URL:
            return [Answer(values=[f"https://example.com/item-{i + 1}"], kind=ANSWER_KIND_TEXT) if mask[i] else None for i in range(n)]
        return [None] * n

    @staticmethod
    def _fit_length(text: str, val: QuestionValidation | None) -> str:
        if val is None or val.kind != ValidationKind.LENGTH:
            return text
        if val.max_length and len(text) > val.max_length:
            text = text[: val.max_length].rstrip()
        if val.min_length and len(text) < val.min_length:
            pad = " (đã trả lời)"
            while len(text) < val.min_length:
                text = f"{text}{pad}"
            if val.max_length and len(text) > val.max_length:
                text = text[: val.max_length]
        return text

    def _date(self, rule: QuestionRuleConfig | None, mask: np.ndarray) -> Column:
        end = rule.date_end if rule and rule.date_end else date.today()
        start = rule.date_start if rule and rule.date_start else end - timedelta(days=365)
        offsets = self._rng.integers(0, (end - start).days + 1, size=mask.size)
        return [
            Answer(values=[(start + timedelta(days=int(offsets[i]))).isoformat()], kind=ANSWER_KIND_DATE)
            if mask[i] else None
            for i in range(mask.size)
        ]

    def _time(self, rule: QuestionRuleConfig | None, mask: np.ndarray) -> Column:
        start = rule.time_start if rule and rule.time_start else DEFAULT_TIME_START
        end = rule.time_end if rule and rule.time_end else DEFAULT_TIME_END
        picks = self._rng.integers(start.hour * 60 + start.minute, end.hour * 60 + end.minute + 1, size=mask.size)
        return [
            Answer(values=[f"{int(picks[i]) // 60:02d}:{int(picks[i]) % 60:02d}"], kind=ANSWER_KIND_TIME)
            if mask[i] else None
            for i in range(mask.size)
        ]

    def _fixed(self, question: ParsedQuestion, rule: QuestionRuleConfig, n: int) -> Column:
        fixed = rule.fixed_value if isinstance(rule.fixed_value, list) else [str(rule.fixed_value)]
        if question.is_text:
            kind = ANSWER_KIND_TEXT
        elif question.type_id == QuestionType.DATE:
            kind = ANSWER_KIND_DATE
        elif question.type_id == QuestionType.TIME:
            kind = ANSWER_KIND_TIME
        else:
            kind = ANSWER_KIND_CHOICE
        codes = numeric_codes(question) if question.options else {}
        has_other = OTHER_OPTION_VALUE in fixed
        numeric = codes.get(fixed[0]) if len(fixed) == 1 and not question.is_multi_select else None
        return [
            Answer(
                values=list(fixed), kind=kind, numeric_value=numeric,
                other_text=self.pick_text(rule.other_text_pool) if has_other and rule.other_text_pool else None,
            )
            for _ in range(n)
        ]
