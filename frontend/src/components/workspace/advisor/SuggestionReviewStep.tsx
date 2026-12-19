import { Alert } from '@/components/ui/Alert';
import { Badge } from '@/components/ui/Badge';
import { InfoHint } from '@/components/ui/InfoHint';
import type { BlendStrength, ConfigSuggestionResponse, SensitiveChoice } from '@/types/advisor';
import type { ParsedFormStructure } from '@/types/form';

import { BlendPreviewCard } from './BlendPreviewCard';

function tierHeader(result: ConfigSuggestionResponse): { tone: 'accent' | 'warn' | 'ok'; badge: string; title: string } {
  const { valid_rows: valid, total_rows: total } = result.quality;
  if (result.tier === 'SUFFICIENT') {
    return {
      tone: 'ok',
      badge: `Trường hợp 3 · Đủ dữ liệu (${valid}/${total} dòng hợp lệ)`,
      title: `Đã phân tích xong ${result.quality.matched_questions}/${result.quality.total_questions} câu từ bảng dữ liệu`,
    };
  }
  if (result.tier === 'SMALL') {
    return {
      tone: 'warn',
      badge: `Trường hợp 2 · Dữ liệu còn ít (${valid} phản hồi hợp lệ)`,
      title: `Đã học xu hướng từ ${valid} phản hồi & kết hợp AI làm mượt`,
    };
  }
  return {
    tone: 'accent',
    badge: 'Trường hợp 1 · Chưa có dữ liệu trả lời (0 dòng)',
    title: `AI đã gợi ý sẵn tỷ lệ thực tế cho ${result.quality.total_questions} câu hỏi`,
  };
}

export function SuggestionReviewStep({
  structure,
  result,
  blend,
  onBlendChange,
  keepMinOne,
  onKeepMinOneChange,
  selectedGroups,
  onToggleGroup,
  sensitiveDecisions,
  onSensitiveChange,
  useTextRefs,
  onUseTextRefsChange,
}: {
  structure: ParsedFormStructure;
  result: ConfigSuggestionResponse;
  blend: BlendStrength;
  onBlendChange: (next: BlendStrength) => void;
  keepMinOne: boolean;
  onKeepMinOneChange: (next: boolean) => void;
  selectedGroups: Set<string>;
  onToggleGroup: (groupId: string) => void;
  sensitiveDecisions: Record<string, SensitiveChoice>;
  onSensitiveChange: (entryId: string, choice: SensitiveChoice) => void;
  useTextRefs: boolean;
  onUseTextRefsChange: (next: boolean) => void;
}) {
  const header = tierHeader(result);
  const sensitiveQuestions = result.questions.filter((q) => q.requires_manual_choice);
  const sampleSmallQuestion = result.questions.find(
    (q) => q.tier === 'SMALL' && Object.keys(q.raw_weights).length >= 2 && Object.values(q.raw_weights).some((v) => v === 0),
  ) ?? result.questions.find((q) => q.tier === 'SMALL' && Object.keys(q.raw_weights).length >= 2);
  const timingLabel = result.used_ai
    ? `Đã dùng 1 lượt AI · ${(result.elapsed_ms / 1000).toFixed(1)}s`
    : `Chạy trên máy · ${(result.elapsed_ms / 1000).toFixed(1)}s · 0 lượt AI`;

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-1.5">
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone={header.tone}>{header.badge}</Badge>
          <Badge>{timingLabel}</Badge>
        </div>
        <h3 className="m-0 text-base font-bold">{header.title}</h3>
      </div>

      {result.quality.warnings.length > 0 && (
        <Alert tone="warn" title="Lưu ý về dữ liệu đầu vào">
          <ul className="m-0 list-disc pl-4">
            {result.quality.warnings.map((w) => <li key={w}>{w}</li>)}
          </ul>
        </Alert>
      )}

      {result.tier === 'SMALL' && (
        <BlendPreviewCard
          blend={blend}
          onBlendChange={onBlendChange}
          sampleQuestion={sampleSmallQuestion}
          validRows={result.quality.valid_rows}
        />
      )}

      {/* 1. Câu nhạy cảm / theo dõi nguồn */}
      {sensitiveQuestions.length > 0 && (
        <section className="flex flex-col gap-2.5 rounded-xl border border-warn/40 bg-warn-soft/50 p-4">
          <strong className="text-xs text-warn">
            Câu theo dõi nguồn / định danh — cần bạn quyết định ({sensitiveQuestions.length} câu)
          </strong>
          {sensitiveQuestions.map((sq) => {
            const parsedQ = structure.questions.find((q) => q.entry_id === sq.entry_id);
            const options = parsedQ?.options.filter((o) => !o.is_other) ?? [];
            const current = sensitiveDecisions[sq.entry_id] ?? { mode: 'skip' };
            const selectVal = current.mode === 'fixed' ? `fixed:${current.value}` : current.mode;
            return (
              <div key={sq.entry_id} className="flex flex-col gap-1.5 rounded-lg border border-line bg-surface p-3 text-xs">
                <div className="font-semibold">“{sq.title}” (Trang {sq.page_index + 1})</div>
                {sq.manual_reason && <span className="text-muted">{sq.manual_reason}</span>}
                {options.length > 0 && (
                  <label className="mt-1 flex flex-wrap items-center gap-2">
                    <span className="font-medium">Xử lý câu này:</span>
                    <select
                      aria-label={`Xử lý câu ${sq.title}`}
                      value={selectVal}
                      onChange={(e) => {
                        const val = e.target.value;
                        if (val === 'skip') onSensitiveChange(sq.entry_id, { mode: 'skip' });
                        else if (val === 'sheet') onSensitiveChange(sq.entry_id, { mode: 'sheet' });
                        else if (val.startsWith('fixed:')) onSensitiveChange(sq.entry_id, { mode: 'fixed', value: val.slice(6) });
                      }}
                      className="max-w-full rounded-lg border border-line bg-bg px-2.5 py-1.5 text-xs"
                    >
                      <option value="skip">Giữ nguyên, để tôi tự chọn sau</option>
                      {options.map((opt) => (
                        <option key={opt.value} value={`fixed:${opt.value}`}>Luôn điền cố định: {opt.label} (100%)</option>
                      ))}
                      {result.tier !== 'EMPTY' && <option value="sheet">Áp dụng tỷ lệ giống bảng dữ liệu</option>}
                    </select>
                  </label>
                )}
              </div>
            );
          })}
        </section>
      )}

      {/* 2. Đề xuất Nhóm SPSS cho khối câu lưới */}
      {result.spss_groups.length > 0 && (
        <section className="flex flex-col gap-2 rounded-xl border border-line bg-sunken p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <strong className="text-xs">Đề xuất tạo {result.spss_groups.length} Nhóm SPSS từ các khối câu lưới</strong>
            <span className="text-xs text-muted">Bỏ tick nếu chỉ muốn chỉnh % từng hàng</span>
          </div>
          {result.spss_groups.map((g) => (
            <label key={g.group_id} className="flex cursor-pointer flex-col gap-1 rounded-lg border border-line bg-surface px-3 py-2 text-xs">
              <div className="flex items-center justify-between gap-3">
                <span className="flex min-w-0 items-center gap-2 font-medium" title={`${g.name} (${g.entries.length} hàng)`}>
                  <input type="checkbox" checked={selectedGroups.has(g.group_id)} onChange={() => onToggleGroup(g.group_id)} className="shrink-0" />
                  <span className="truncate">{g.name}</span>
                  <span className="shrink-0 text-muted">({g.entries.length} hàng)</span>
                </span>
                <span className="shrink-0 tabular text-muted">
                  TB <b>{g.mean}</b> ·{' '}
                  <span className="font-semibold text-ok">
                    Alpha{' '}
                    {g.observed_alpha !== null && Math.abs(g.observed_alpha - g.alpha_target) >= 0.01
                      ? `${g.observed_alpha.toFixed(2)} → ${g.alpha_target.toFixed(2)}`
                      : g.alpha_target.toFixed(2)}
                  </span>
                </span>
              </div>
              {g.warning && <span className="pl-6 text-[11px] text-warn">{g.warning}</span>}
            </label>
          ))}
        </section>
      )}

      {/* 3. Rẽ nhánh & Câu tự luận */}
      {(result.branches.length > 0 || result.text_with_examples > 0) && (
        <div className="grid gap-3 sm:grid-cols-2">
          {result.branches.length > 0 && (
            <div className="flex flex-col gap-1.5 rounded-xl border border-line bg-sunken p-3.5 text-xs">
              <strong>Tỷ lệ rẽ nhánh</strong>
              {result.branches.map((b) => (
                <div key={b.entry_id} className="flex flex-col gap-0.5 text-muted">
                  <span className="font-medium text-ink">{b.title}</span>
                  <span>{b.shares.map((s) => `${s.label}: ${Math.round(s.percent)}%`).join(' · ')}</span>
                </div>
              ))}
            </div>
          )}
          {result.text_with_examples > 0 && (
            <div className="flex flex-col gap-1.5 rounded-xl border border-line bg-sunken p-3.5 text-xs">
              <strong>{result.text_with_examples} câu tự luận có dữ liệu mẫu</strong>
              <label className="flex cursor-pointer items-start gap-2 text-muted">
                <input type="checkbox" checked={useTextRefs} onChange={(e) => onUseTextRefsChange(e.target.checked)} className="mt-0.5" />
                <span>Dùng câu trả lời từ bảng làm ví dụ văn phong &amp; bối cảnh để Gemini sinh câu <b>mới hoàn toàn, không trùng câu cũ</b>.</span>
              </label>
            </div>
          )}
        </div>
      )}

      {result.tier === 'SUFFICIENT' && result.quality.zero_option_count > 0 && (
        <div className="flex items-center gap-1.5 text-xs text-muted">
          <label className="flex cursor-pointer items-center gap-2">
            <input type="checkbox" checked={keepMinOne} onChange={(e) => onKeepMinOneChange(e.target.checked)} />
            <span>Giữ tối thiểu 1% cho {result.quality.zero_option_count} đáp án chưa ai chọn (0%) trong bảng</span>
          </label>
          <InfoHint term="Giữ tối thiểu 1%" align="right">
            Trong bảng dữ liệu có một số lựa chọn hiện chưa ai bấm (0%). Để trống ô này nếu muốn giữ nguyên 0% giống bảng; tick vào nếu muốn đợt chạy mới thỉnh thoảng vẫn có 1–2 người chọn các lựa chọn đó.
          </InfoHint>
        </div>
      )}
    </div>
  );
}
