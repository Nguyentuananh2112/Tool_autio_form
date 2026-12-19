import { cn } from '@/lib/cn';
import type { BlendStrength, QuestionSuggestion } from '@/types/advisor';

const BLEND_OPTIONS: { id: BlendStrength; label: string; hint: string }[] = [
  { id: 'SMOOTH', label: 'Làm mượt mạnh (khuyên dùng)', hint: 'Kết hợp Sheet + gợi ý AI để các đáp án chưa xuất hiện không bị ép về 0%.' },
  { id: 'BALANCED', label: 'Cân bằng', hint: 'Tôn trọng xu hướng Sheet hơn, vẫn giữ tỷ lệ nhỏ cho đáp án hiếm.' },
  { id: 'STRICT', label: 'Bám sát Sheet', hint: 'Bám gần sát dữ liệu hiện có trong Sheet (làm mượt rất nhẹ).' },
];

/** Bảng chuyển 3 mức làm mượt + minh họa trực tiếp trước/sau ở TH 2 (0ms, không gọi lại AI). */
export function BlendPreviewCard({
  blend,
  onBlendChange,
  sampleQuestion,
  validRows,
}: {
  blend: BlendStrength;
  onBlendChange: (next: BlendStrength) => void;
  sampleQuestion: QuestionSuggestion | undefined;
  validRows: number;
}) {
  const activeHint = BLEND_OPTIONS.find((o) => o.id === blend)?.hint ?? '';
  const blended = sampleQuestion?.weights_by_blend[blend] ?? sampleQuestion?.rule.weights ?? {};
  const entries = sampleQuestion ? Object.entries(blended).filter(([k]) => k !== '__other_option__').slice(0, 5) : [];

  return (
    <div className="flex flex-col gap-3 rounded-xl border border-line bg-sunken p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-xs font-bold">Mức độ bám theo {validRows} phản hồi trong Sheet</span>
        <div className="inline-flex flex-wrap gap-1 rounded-xl border border-line bg-surface p-1" role="radiogroup" aria-label="Mức độ bám Sheet">
          {BLEND_OPTIONS.map((opt) => (
            <button
              key={opt.id}
              type="button"
              role="radio"
              aria-checked={blend === opt.id}
              onClick={() => onBlendChange(opt.id)}
              className={cn(
                'cursor-pointer rounded-lg border-0 px-2.5 py-1.5 text-xs font-semibold transition',
                blend === opt.id ? 'bg-accent text-accent-ink' : 'bg-transparent text-muted hover:text-ink',
              )}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>
      <p className="m-0 text-xs text-muted">{activeHint}</p>

      {sampleQuestion && entries.length > 0 && (
        <div className="flex flex-col gap-2 rounded-lg border border-line bg-surface p-3 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-semibold">Minh họa: “{sampleQuestion.title}” (n = {sampleQuestion.n_effective})</span>
            <span className="text-muted">Gốc Sheet → Sau làm mượt</span>
          </div>
          {entries.map(([label, pct]) => {
            const raw = Math.round(sampleQuestion.raw_weights[label] ?? 0);
            const finalPct = Math.round(pct);
            return (
              <div key={label} className="grid grid-cols-[minmax(80px,130px)_minmax(0,1fr)_82px] items-center gap-2.5">
                <span className="truncate" title={label}>{label}</span>
                <div className="h-2 overflow-hidden rounded-full bg-sunken">
                  <div className="h-full bg-accent transition-[width] duration-200" style={{ width: `${Math.min(100, finalPct)}%` }} />
                </div>
                <span className="tabular text-right">
                  <span className="mr-1.5 text-muted line-through">{raw}%</span>
                  <strong className="text-ink">{finalPct}%</strong>
                </span>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
