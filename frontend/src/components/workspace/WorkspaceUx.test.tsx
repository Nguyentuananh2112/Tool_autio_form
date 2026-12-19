import { fireEvent, render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { computeReadiness } from '@/lib/readiness';
import { useFormConfigStore } from '@/store/formConfigStore';
import { sampleStructure } from '@/test/fixtures';
import type { AdvisorAppliedMeta } from '@/types/advisor';
import type { SpssGroupConfig } from '@/types/campaign';
import type { ParsedQuestion } from '@/types/form';

import { CollapsedSpssGridCard } from './CollapsedSpssGridCard';
import { QuestionFilterBar } from './QuestionFilterBar';

function gridRows(): ParsedQuestion[] {
  const base = sampleStructure().questions[0]!;
  return ['Chân thành', 'Gần gũi', 'Sáng tạo'].map((label, i) => ({
    ...base,
    item_id: 200 + i,
    entry_id: String(200 + i),
    title: `Đặc điểm [${label}]`,
    type_id: 7,
    type_name: 'GRID',
    grid_item_id: 900,
    grid_title: 'Đánh giá đặc điểm',
    row_label: label,
  }));
}

describe('tối ưu UX Workspace trên laptop 13–15 inch (SPEC-026)', () => {
  beforeEach(() => {
    useFormConfigStore.getState().resetConfig('f-ux');
  });

  it('khối lưới đã gộp Nhóm SPSS hiển thị 1 thẻ gọn và bung ra từng hàng khi bấm', () => {
    const structure = sampleStructure();
    const rows = gridRows();
    const group: SpssGroupConfig = {
      group_id: 'spss_auto_1',
      name: 'Đánh giá đặc điểm',
      mean: 4.18,
      std: 0.77,
      r: null,
      alpha_target: 0.83,
      entries: rows.map((r) => r.entry_id),
      reversed_entries: [],
      calibrate: true,
    };
    const openTab = vi.fn();
    render(<CollapsedSpssGridCard formId="f-ux" structure={structure} rows={rows} group={group} onOpenSpssTab={openTab} />);

    expect(screen.getByText('Nhóm SPSS · 3 hàng')).toBeInTheDocument();
    expect(screen.queryByText('Chân thành')).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Xem 3 hàng/ }));
    expect(screen.getByText('Chân thành')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Chỉnh trong tab SPSS/ }));
    expect(openTab).toHaveBeenCalledTimes(1);
  });

  it('bộ lọc nhanh ẩn khi form ngắn (<10 câu) và hiện đúng số đếm khi form dài', () => {
    const onChange = vi.fn();
    const { rerender } = render(
      <QuestionFilterBar active="all" counts={{ all: 5, attention: 1, text: 1, branch: 1 }} onChange={onChange} />,
    );
    expect(screen.queryByRole('radiogroup')).not.toBeInTheDocument();

    rerender(<QuestionFilterBar active="all" counts={{ all: 53, attention: 5, text: 5, branch: 1 }} onChange={onChange} />);
    fireEvent.click(screen.getByRole('radio', { name: /Cần xử lý/ }));
    expect(onChange).toHaveBeenCalledWith('attention');
  });

  it('câu Cần bạn tự chọn xuất hiện trong readiness.manualReviews và tự tắt cờ khi người dùng chỉnh', () => {
    const structure = sampleStructure();
    const meta: AdvisorAppliedMeta = {
      tier: 'SUFFICIENT',
      sourceKind: 'SHEET_URL',
      validRows: 100,
      appliedCount: 4,
      spssCount: 0,
      pendingManualCount: 1,
      appliedAt: '2026-12-19T10:00:00Z',
      perQuestion: {
        '1': { source: 'MANUAL', kind: 'CATEGORICAL', nEffective: 100, requiresManual: true, manualReason: 'Cần tự chọn' },
      },
    };
    const store = useFormConfigStore.getState();
    store.applyAdvisorConfig('f-ux', [], [], meta);

    const before = computeReadiness(structure, useFormConfigStore.getState().configs['f-ux']!.rules, [], useFormConfigStore.getState().configs['f-ux']!.advisorMeta);
    expect(before.manualReviews).toHaveLength(1);
    expect(before.manualReviews[0]?.entryId).toBe('1');

    // Người dùng tự chỉnh câu 1 → tự xóa cờ requiresManual và giảm pendingManualCount về 0
    store.updateRule('f-ux', { entry_id: '1', question_type: 2, weights: { Nam: 100, Nữ: 0 } });
    const updated = useFormConfigStore.getState().configs['f-ux']!;
    expect(updated.advisorMeta?.pendingManualCount).toBe(0);
    expect(updated.advisorMeta?.perQuestion['1']?.requiresManual).toBe(false);
    expect(computeReadiness(structure, updated.rules, [], updated.advisorMeta).manualReviews).toHaveLength(0);
  });
});
