import { cn } from '@/lib/cn';
import { isBranching, questionsByPage } from '@/lib/questions';
import type { Readiness } from '@/lib/readiness';
import type { ParsedFormStructure } from '@/types/form';

function navNote(structure: ParsedFormStructure, pageIndex: number): string | null {
  const section = structure.sections.find((s) => s.page_index === pageIndex);
  if (section?.navigation_action === 'SUBMIT') return 'Sau trang này → Gửi form';
  if (section?.navigation_action === 'GO_TO_PAGE') {
    const target = structure.sections.find((s) => s.section_item_id === section.jump_to_section_id);
    return target ? `Sau trang này → Trang ${target.page_index + 1}` : null;
  }
  return null;
}

/**
 * Danh sách trang của form; bấm để cuộn tới trang đó. Màu cam = còn câu chưa cấu hình.
 * ≥ 1440px: cột dọc dính bên trái. Nhỏ hơn (laptop): dải ngang trên cùng, cuộn ngang nếu nhiều trang (ISS-009).
 */
const NAV_CLASS = cn(
  'flex flex-row items-stretch gap-1 self-start overflow-x-auto rounded-xl border border-line bg-surface p-2 lg:col-span-2',
  'wide:sticky wide:top-5 wide:col-span-1 wide:max-h-[calc(100vh-2.5rem)] wide:flex-col',
  'wide:overflow-x-visible wide:overflow-y-auto wide:overscroll-contain',
);

export function PageRail({
  structure,
  readiness,
  onSelectPage,
}: {
  structure: ParsedFormStructure;
  readiness: Readiness;
  onSelectPage?: () => void;
}) {
  const pages = questionsByPage(structure);
  const missingByPage = new Map<number, number>();
  for (const issue of readiness.issues) missingByPage.set(issue.pageIndex, (missingByPage.get(issue.pageIndex) ?? 0) + 1);
  const manualByPage = new Map<number, number>();
  for (const m of readiness.manualReviews) manualByPage.set(m.pageIndex, (manualByPage.get(m.pageIndex) ?? 0) + 1);

  return (
    <nav aria-label="Các trang của form" data-tour="rail" className={NAV_CLASS}>
      <span className="shrink-0 self-center px-2 py-1 text-xs font-semibold uppercase tracking-wide whitespace-nowrap text-muted wide:self-auto">{structure.total_pages} trang</span>
      {structure.sections.map((section) => {
        const questions = pages.get(section.page_index) ?? [];
        const missing = missingByPage.get(section.page_index) ?? 0;
        const manual = manualByPage.get(section.page_index) ?? 0;
        const statusLabel = missing > 0
          ? `${missing} câu chưa xong`
          : manual > 0
            ? `${manual} câu cần tự chọn`
            : questions.length === 0
              ? 'Không có câu hỏi'
              : 'Đã cấu hình';
        const notes = [
          statusLabel,
          questions.some(isBranching) ? 'rẽ nhánh' : null,
          navNote(structure, section.page_index),
        ].filter(Boolean);
        return (
          <a
            key={section.page_index}
            href={`#page-${section.page_index}`}
            onClick={onSelectPage}
            className="flex w-[168px] shrink-0 flex-col gap-0.5 rounded-lg px-2.5 py-1.5 text-ink no-underline hover:bg-sunken wide:w-auto wide:shrink wide:py-2"
          >
            <span className="flex justify-between gap-2 text-[13px] font-semibold">
              <span className="truncate">{section.title}</span>
              <span className="tabular shrink-0 font-medium text-muted">{questions.length}</span>
            </span>
            <span className={cn('truncate text-xs', missing > 0 || manual > 0 ? 'text-warn' : 'text-muted')}>{notes.join(' · ')}</span>
          </a>
        );
      })}
    </nav>
  );
}
