import { Fragment } from 'react';

import { Button } from '@/components/ui/Button';
import { isBranching, isSingleChoice, isText, questionsByPage } from '@/lib/questions';
import type { Readiness } from '@/lib/readiness';
import { useFormConfig } from '@/store/formConfigStore';
import type { SpssGroupConfig } from '@/types/campaign';
import type { ParsedFormStructure, ParsedQuestion } from '@/types/form';

import { CollapsedSpssGridCard } from './CollapsedSpssGridCard';
import { GridGroupHeader } from './GridGroupHeader';
import { QuestionCard } from './QuestionCard';
import type { QuestionFilter } from './QuestionFilterBar';

type Block = { kind: 'single'; question: ParsedQuestion } | { kind: 'grid'; rows: ParsedQuestion[] };

/** Gom các hàng liên tiếp của cùng một câu lưới thành một khối. */
function toBlocks(questions: ParsedQuestion[]): Block[] {
  const blocks: Block[] = [];
  for (const question of questions) {
    const last = blocks[blocks.length - 1];
    if (question.grid_item_id !== null && last?.kind === 'grid' && last.rows[0]?.grid_item_id === question.grid_item_id) {
      last.rows.push(question);
    } else if (question.grid_item_id !== null) {
      blocks.push({ kind: 'grid', rows: [question] });
    } else {
      blocks.push({ kind: 'single', question });
    }
  }
  return blocks;
}

/** Thẻ đầu tiên của mỗi loại được gắn mốc cho tour hướng dẫn. */
function tourTargets(structure: ParsedFormStructure): Record<string, string> {
  const pick = (test: (q: ParsedQuestion) => boolean) => structure.questions.find(test)?.entry_id;
  const targets: Record<string, string> = {};
  const weights = pick((q) => isSingleChoice(q) && !isBranching(q) && q.grid_item_id === null);
  const branch = pick(isBranching);
  const text = pick(isText);
  if (weights) targets[weights] = 'weights';
  if (branch) targets[branch] = 'branch';
  if (text) targets[text] = 'text';
  return targets;
}

function sharedSpssGroup(rows: ParsedQuestion[], groups: SpssGroupConfig[]): SpssGroupConfig | null {
  if (rows.length < 2) return null;
  const firstGroup = groups.find((g) => g.entries.includes(rows[0]!.entry_id));
  if (!firstGroup) return null;
  return rows.every((r) => firstGroup.entries.includes(r.entry_id)) ? firstGroup : null;
}

export function QuestionList({
  formId,
  structure,
  filter = 'all',
  readiness,
  onOpenSpssTab,
  onResetFilter,
}: {
  formId: string;
  structure: ParsedFormStructure;
  filter?: QuestionFilter;
  readiness?: Readiness;
  onOpenSpssTab?: () => void;
  onResetFilter?: () => void;
}) {
  const config = useFormConfig(formId);
  const pages = questionsByPage(structure);
  const targets = tourTargets(structure);
  const attentionIds = new Set([
    ...(readiness?.issues.map((i) => i.entryId) ?? []),
    ...(readiness?.manualReviews.map((m) => m.entryId) ?? []),
  ]);

  const matches = (q: ParsedQuestion): boolean => {
    if (filter === 'all') return true;
    if (filter === 'attention') return attentionIds.has(q.entry_id);
    if (filter === 'text') return isText(q);
    return isBranching(q);
  };

  let visibleCount = 0;
  const renderedSections = structure.sections.map((section) => {
    const questions = (pages.get(section.page_index) ?? []).filter(matches);
    if (questions.length === 0) return null;
    visibleCount += questions.length;
    return (
      <Fragment key={section.page_index}>
        <h2 id={`page-${section.page_index}`} className="m-0 mt-1 scroll-mt-6 text-[15px] font-semibold text-muted">
          Trang {section.page_index + 1} · {section.title}
        </h2>
        {toBlocks(questions).map((block) => {
          if (block.kind === 'single') {
            return (
              <QuestionCard
                key={block.question.entry_id}
                formId={formId}
                structure={structure}
                question={block.question}
                tourId={targets[block.question.entry_id]}
              />
            );
          }
          const group = filter === 'all' ? sharedSpssGroup(block.rows, config.groups) : null;
          if (group) {
            return (
              <CollapsedSpssGridCard
                key={block.rows[0]?.entry_id}
                formId={formId}
                structure={structure}
                rows={block.rows}
                group={group}
                onOpenSpssTab={onOpenSpssTab}
              />
            );
          }
          return (
            <div key={block.rows[0]?.entry_id} className="flex flex-col gap-3">
              <GridGroupHeader formId={formId} rows={block.rows} />
              {block.rows.map((row) => <QuestionCard key={row.entry_id} formId={formId} structure={structure} question={row} />)}
            </div>
          );
        })}
      </Fragment>
    );
  });

  if (visibleCount === 0 && filter !== 'all') {
    return (
      <div className="flex flex-col items-center gap-3 rounded-xl border border-line bg-surface px-6 py-10 text-center">
        <strong className="text-sm text-ok">
          {filter === 'attention' ? 'Tất cả câu hỏi đều đã cấu hình xong!' : 'Không có câu hỏi nào khớp bộ lọc này.'}
        </strong>
        {onResetFilter && <Button size="sm" onClick={onResetFilter}>Xem tất cả {structure.questions.length} câu hỏi</Button>}
      </div>
    );
  }

  return <div className="flex min-w-0 flex-col gap-4">{renderedSections}</div>;
}
