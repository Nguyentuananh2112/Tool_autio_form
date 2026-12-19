import { ChevronDown, ChevronUp, SlidersHorizontal } from 'lucide-react';
import { useState } from 'react';

import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { formatDecimal } from '@/lib/format';
import type { SpssGroupConfig } from '@/types/campaign';
import type { ParsedFormStructure, ParsedQuestion } from '@/types/form';

import { QuestionCard } from './QuestionCard';

/**
 * Thu gọn một khối câu lưới đã được gộp trọn vào Nhóm SPSS thành 1 thẻ duy nhất thay vì
 * trải dài 4–6 thẻ lặp lại, có nút bung ra xem từng hàng khi cần (SPEC-026).
 */
export function CollapsedSpssGridCard({
  formId,
  structure,
  rows,
  group,
  onOpenSpssTab,
}: {
  formId: string;
  structure: ParsedFormStructure;
  rows: ParsedQuestion[];
  group: SpssGroupConfig;
  onOpenSpssTab?: () => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const title = rows[0]?.grid_title || group.name;

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-col gap-2.5 rounded-xl border border-accent-line/70 bg-surface px-5 py-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="accent">Nhóm SPSS · {rows.length} hàng</Badge>
            <span className="tabular text-xs text-muted">
              TB <b className="text-ink">{formatDecimal(group.mean)}</b> · SD {formatDecimal(group.std)} ·{' '}
              {group.alpha_target !== null
                ? `Alpha mục tiêu ${formatDecimal(group.alpha_target)}`
                : `r = ${formatDecimal(group.r)}`}
            </span>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {onOpenSpssTab && (
              <Button size="sm" variant="secondary" onClick={onOpenSpssTab}>
                <SlidersHorizontal aria-hidden className="size-3.5" />
                Chỉnh trong tab SPSS
              </Button>
            )}
            <Button size="sm" variant="quiet" onClick={() => setExpanded((v) => !v)} aria-expanded={expanded}>
              {expanded ? (
                <>
                  <ChevronUp aria-hidden className="size-4" />Thu gọn
                </>
              ) : (
                <>
                  <ChevronDown aria-hidden className="size-4" />Xem {rows.length} hàng
                </>
              )}
            </Button>
          </div>
        </div>
        <strong className="whitespace-pre-line text-[15px]">{title}</strong>
        <p className="m-0 text-xs text-muted">
          Tỷ lệ cả {rows.length} hàng được Nhóm SPSS tự tính để giữ độ tin cậy thang đo ổn định.
        </p>
      </div>
      {expanded && rows.map((row) => <QuestionCard key={row.entry_id} formId={formId} structure={structure} question={row} />)}
    </div>
  );
}
