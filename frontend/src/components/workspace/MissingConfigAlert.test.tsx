import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, vi } from 'vitest';

import { aiApi } from '@/api/endpoints';
import { TourProvider } from '@/components/tour/TourProvider';
import { MissingConfigAlert } from '@/components/workspace/MissingConfigAlert';
import { computeReadiness } from '@/lib/readiness';
import { HelpPage } from '@/pages/HelpPage';
import { useFormConfig, useFormConfigStore } from '@/store/formConfigStore';
import type { ParsedFormStructure } from '@/types/form';

vi.mock('@/api/endpoints', async (orig) => {
  const actual = await orig<typeof import('@/api/endpoints')>();
  return {
    ...actual,
    aiApi: { ...actual.aiApi, generatePool: vi.fn() },
  };
});

const STRUCTURE: ParsedFormStructure = {
  title: 'Khảo sát trải nghiệm',
  description: null,
  view_url: 'https://docs.google.com/forms/d/e/test/viewform',
  submit_url: 'https://docs.google.com/forms/d/e/test/formResponse',
  fbzx: '1',
  total_pages: 1,
  sections: [{ page_index: 0, section_item_id: null, title: 'Trang 1', description: null, navigation_action: 'NEXT_PAGE', jump_to_section_id: null }],
  questions: [
    { item_id: 1, entry_id: 't1', title: 'Cảm nhận của bạn?', description: null, type_id: 0, type_name: 'SHORT_ANSWER', page_index: 0, is_required: true, options: [], scale_low_label: null, scale_high_label: null, grid_item_id: null, grid_title: null, row_label: null, is_multi_select: false },
    { item_id: 2, entry_id: 't2', title: 'Góp ý cải thiện?', description: null, type_id: 1, type_name: 'PARAGRAPH', page_index: 0, is_required: true, options: [], scale_low_label: null, scale_high_label: null, grid_item_id: null, grid_title: null, row_label: null, is_multi_select: false },
    { item_id: 3, entry_id: 't3', title: 'Mong muốn thêm?', description: null, type_id: 0, type_name: 'SHORT_ANSWER', page_index: 0, is_required: true, options: [], scale_low_label: null, scale_high_label: null, grid_item_id: null, grid_title: null, row_label: null, is_multi_select: false },
  ],
  unsupported_items: [],
};

function AlertHarness({ formId }: { formId: string }) {
  const config = useFormConfig(formId);
  const readiness = computeReadiness(STRUCTURE, config.rules, config.groups, config.advisorMeta);
  return <MissingConfigAlert formId={formId} structure={STRUCTURE} readiness={readiness} />;
}

describe('#3 Sinh tự luận hàng loạt (TC-3-1..3) & #4 Trang Hướng dẫn (TC-4-1)', () => {
  afterEach(() => {
    vi.clearAllMocks();
    useFormConfigStore.setState({ configs: {} });
  });

  it('TC-3-1: sinh tuần tự đủ 3 câu, giữ đúng ai_context / ai_persona / referenceExamples từ Sheet', async () => {
    const formId = 'form-batch-1';
    useFormConfigStore.getState().patchConfig(formId, {
      rules: {
        t1: { entry_id: 't1', question_type: 0, ai_context: 'Ngữ cảnh riêng câu 1', ai_persona: 'Sinh viên năm 3' },
      },
      advisorMeta: {
        tier: 'SUFFICIENT',
        sourceKind: 'SHEET_URL',
        appliedAt: '2026-12-21T00:00:00Z',
        validRows: 120,
        appliedCount: 3,
        spssCount: 0,
        pendingManualCount: 0,
        perQuestion: {
          t1: { source: 'SHEET', kind: 'TEXT', nEffective: 120, requiresManual: false, referenceExamples: ['rất ổn', 'giao nhanh'] },
        },
      },
    });
    const mockGen = vi.mocked(aiApi.generatePool);
    mockGen.mockResolvedValue({ answers: ['câu mẫu 1', 'câu mẫu 2'] });

    render(<AlertHarness formId={formId} />);
    fireEvent.click(screen.getByRole('button', { name: 'Sinh 3 câu tự luận bằng Gemini' }));

    await waitFor(() => expect(mockGen).toHaveBeenCalledTimes(3));
    expect(mockGen).toHaveBeenNthCalledWith(1, expect.objectContaining({
      question_title: 'Cảm nhận của bạn?',
      survey_context: 'Ngữ cảnh riêng câu 1',
      persona: 'Sinh viên năm 3',
      reference_examples: ['rất ổn', 'giao nhanh'],
    }));
    const rules = useFormConfigStore.getState().configs[formId]?.rules;
    expect(rules?.t1?.text_pool).toEqual(['câu mẫu 1', 'câu mẫu 2']);
    expect(rules?.t2?.text_pool).toEqual(['câu mẫu 1', 'câu mẫu 2']);
    expect(rules?.t3?.text_pool).toEqual(['câu mẫu 1', 'câu mẫu 2']);
  });

  it('TC-3-2: bấm Dừng giữa chừng giữ nguyên câu đã sinh và không gọi câu tiếp theo', async () => {
    const formId = 'form-batch-stop';
    let resolveFirst!: (val: { answers: string[] }) => void;
    const mockGen = vi.mocked(aiApi.generatePool);
    mockGen.mockImplementationOnce(() => new Promise((resolve) => { resolveFirst = resolve; }));

    render(<AlertHarness formId={formId} />);
    fireEvent.click(screen.getByRole('button', { name: 'Sinh 3 câu tự luận bằng Gemini' }));

    const stopBtn = await screen.findByRole('button', { name: 'Dừng' });
    fireEvent.click(stopBtn);
    resolveFirst({ answers: ['đã lưu câu 1'] });

    expect(await screen.findByText(/Đã dừng — đã lưu 1 câu vừa sinh/)).toBeInTheDocument();
    expect(mockGen).toHaveBeenCalledTimes(1);
    const rules = useFormConfigStore.getState().configs[formId]?.rules;
    expect(rules?.t1?.text_pool).toEqual(['đã lưu câu 1']);
    expect(rules?.t2?.text_pool).toBeUndefined();
  });

  it('TC-4-1: trang Hướng dẫn có đầy đủ Cấu hình nhanh Sheet/AI, Cỡ giao diện và FAQ Sheet riêng tư', () => {
    render(
      <MemoryRouter>
        <TourProvider>
          <HelpPage />
        </TourProvider>
      </MemoryRouter>,
    );
    const search = screen.getByLabelText('Tìm trong hướng dẫn');

    fireEvent.change(search, { target: { value: 'cấu hình nhanh' } });
    expect(screen.getByText('Tự cấu hình nhanh từ Google Sheet / Excel / AI')).toBeInTheDocument();
    expect(screen.getByText(/chế độ riêng tư/)).toBeInTheDocument();

    fireEvent.change(search, { target: { value: 'cỡ giao diện' } });
    expect(screen.getByText('Cỡ giao diện & Chế độ tối (Laptop)')).toBeInTheDocument();
  });
});
