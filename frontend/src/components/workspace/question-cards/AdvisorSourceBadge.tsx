import { Badge } from '@/components/ui/Badge';
import type { QuestionAdvisorMeta } from '@/types/advisor';

/** Nhãn nhỏ trên thẻ câu hỏi cho biết tỷ lệ được lấy từ đâu sau khi chạy Tự cấu hình nhanh. */
export function AdvisorSourceBadge({ meta }: { meta: QuestionAdvisorMeta | undefined }) {
  if (!meta) return null;
  if (meta.requiresManual) {
    return <Badge tone="warn">Cần bạn tự chọn</Badge>;
  }
  if (meta.source === 'SHEET') {
    return <Badge tone="ok">Theo bảng · n={meta.nEffective}</Badge>;
  }
  if (meta.source === 'BLENDED') {
    return <Badge tone="warn">Bảng + AI · n={meta.nEffective}</Badge>;
  }
  if (meta.source === 'AI') {
    return <Badge tone="accent">Gợi ý AI</Badge>;
  }
  return null;
}
