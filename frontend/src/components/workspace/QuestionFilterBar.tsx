import { cn } from '@/lib/cn';

export type QuestionFilter = 'all' | 'attention' | 'text' | 'branch';

export interface QuestionFilterCounts {
  all: number;
  attention: number;
  text: number;
  branch: number;
}

/** Dải lọc nhanh đầu danh sách câu hỏi giúp người dùng xử lý ngay đúng các câu cần quan tâm trên form dài. */
export function QuestionFilterBar({
  active,
  counts,
  onChange,
}: {
  active: QuestionFilter;
  counts: QuestionFilterCounts;
  onChange: (next: QuestionFilter) => void;
}) {
  if (counts.all < 10) return null;

  const items: { id: QuestionFilter; label: string; count: number; warn?: boolean }[] = [
    { id: 'all', label: 'Tất cả', count: counts.all },
    { id: 'attention', label: 'Cần xử lý', count: counts.attention, warn: counts.attention > 0 },
    ...(counts.text > 0 ? [{ id: 'text' as const, label: 'Tự luận', count: counts.text }] : []),
    ...(counts.branch > 0 ? [{ id: 'branch' as const, label: 'Rẽ nhánh', count: counts.branch }] : []),
  ];

  return (
    <div className="flex flex-wrap items-center gap-1.5" role="radiogroup" aria-label="Lọc nhanh câu hỏi">
      <span className="mr-1 text-xs font-medium text-muted">Hiển thị:</span>
      {items.map((item) => {
        const selected = active === item.id;
        return (
          <button
            key={item.id}
            type="button"
            role="radio"
            aria-checked={selected}
            onClick={() => onChange(item.id)}
            className={cn(
              'inline-flex min-h-8 cursor-pointer items-center gap-1.5 rounded-full border px-3 text-xs font-semibold transition',
              selected
                ? 'border-accent bg-accent text-accent-ink'
                : item.warn
                  ? 'border-warn/50 bg-warn-soft text-warn hover:border-warn'
                  : 'border-line bg-surface text-muted hover:bg-sunken hover:text-ink',
            )}
          >
            <span>{item.label}</span>
            <span className={cn('tabular rounded-full px-1.5 py-0.5 text-[11px]', selected ? 'bg-black/15' : 'bg-sunken')}>
              {item.count}
            </span>
          </button>
        );
      })}
    </div>
  );
}
