import { RotateCcw, Sparkles } from 'lucide-react';

import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { useFormConfig, useFormConfigStore } from '@/store/formConfigStore';
import type { FormDetail } from '@/types/form';

/** Dải điều khiển Tự cấu hình nhanh ngay đầu tab Tỷ lệ & tự luận (kèm nút Hoàn tác sau khi áp). */
export function AutoConfigBanner({ form, onOpen }: { form: FormDetail; onOpen: () => void }) {
  const config = useFormConfig(form.id);
  const undoAdvisorConfig = useFormConfigStore((s) => s.undoAdvisorConfig);
  const meta = config.advisorMeta;

  if (form.is_demo) return null;

  if (meta) {
    const label =
      meta.tier === 'SUFFICIENT'
        ? `Đã áp dụng gợi ý từ bảng dữ liệu (${meta.validRows} phản hồi)`
        : meta.tier === 'SMALL'
          ? `Đã áp dụng gợi ý kết hợp bảng (${meta.validRows} phản hồi) + AI`
          : 'Đã áp dụng gợi ý tự động từ AI';

    return (
      <div className="flex flex-wrap items-center justify-between gap-2.5 rounded-xl border border-line bg-surface px-4 py-3">
        <div className="flex min-w-0 flex-wrap items-center gap-2">
          <strong className="text-sm">{label}</strong>
          <Badge tone={meta.tier === 'SUFFICIENT' ? 'ok' : meta.tier === 'SMALL' ? 'warn' : 'accent'}>
            {meta.appliedCount} câu{meta.spssCount > 0 ? ` · ${meta.spssCount} nhóm SPSS` : ''}
          </Badge>
          {meta.pendingManualCount > 0 && (
            <Badge tone="warn">{meta.pendingManualCount} câu cần tự chọn</Badge>
          )}
        </div>
        <div className="flex flex-wrap gap-2">
          {config.advisorUndo && (
            <Button size="sm" variant="secondary" onClick={() => undoAdvisorConfig(form.id)}>
              <RotateCcw aria-hidden className="size-3.5" />
              Hoàn tác
            </Button>
          )}
          <Button size="sm" variant="secondary" onClick={onOpen}>
            <Sparkles aria-hidden className="size-3.5" />
            Tự cấu hình lại…
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-accent-line bg-accent-soft px-4 py-3.5">
      <div className="flex min-w-0 flex-col gap-0.5">
        <strong className="text-sm">Form có {form.question_count} câu — muốn tự điền tỷ lệ nhanh thay vì kéo từng câu?</strong>
        <span className="text-xs text-muted">
          Dán link Google Sheet câu trả lời (hoặc chọn file Excel/CSV), hoặc để AI gợi ý sẵn tỷ lệ thực tế cho toàn bộ form.
        </span>
      </div>
      <Button size="sm" variant="primary" onClick={onOpen}>
        <Sparkles aria-hidden className="size-4" />
        Tự cấu hình nhanh
      </Button>
    </div>
  );
}
