import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { ApiError } from '@/api/client';
import { isOrdinalQuestion, presetWeights } from '@/lib/presets';
import { useFormConfigStore } from '@/store/formConfigStore';
import { sampleStructure } from '@/test/fixtures';
import type { ConfigSuggestionResponse } from '@/types/advisor';
import type { FormDetail } from '@/types/form';

import { buildAppliedConfig } from './advisorApply';
import { AutoConfigDialog } from './AutoConfigDialog';

const suggestMock = vi.fn();

vi.mock('@/api/endpoints', () => ({
  advisorApi: { suggest: (...args: unknown[]) => suggestMock(...args) },
  settingsApi: { saveGeminiKey: vi.fn() },
}));

function demoForm(): FormDetail {
  const structure = sampleStructure();
  return {
    id: 'f-adv',
    title: structure.title,
    view_url: structure.view_url,
    submit_url: structure.submit_url,
    total_pages: structure.total_pages,
    question_count: structure.questions.length,
    is_demo: false,
    created_at: '2026-12-19T10:00:00Z',
    structure,
  };
}

function makeSuggestion(tier: 'EMPTY' | 'SMALL' | 'SUFFICIENT'): ConfigSuggestionResponse {
  return {
    tier,
    used_ai: tier !== 'SUFFICIENT',
    model: tier !== 'SUFFICIENT' ? 'gemini-test' : null,
    elapsed_ms: 420,
    quality: {
      source_kind: tier === 'EMPTY' ? 'AI_ONLY' : 'SHEET_URL',
      total_rows: tier === 'SUFFICIENT' ? 120 : tier === 'SMALL' ? 15 : 0,
      valid_rows: tier === 'SUFFICIENT' ? 118 : tier === 'SMALL' ? 15 : 0,
      invalid_rows: tier === 'SUFFICIENT' ? 2 : 0,
      straight_liner_rows: 0,
      matched_questions: 5,
      total_questions: 5,
      zero_option_count: tier === 'EMPTY' ? 0 : 1,
      warnings: [],
    },
    questions: [
      {
        entry_id: '1001',
        title: 'Bạn mua online không?',
        page_index: 0,
        question_type: 2,
        tier,
        source: tier === 'SUFFICIENT' ? 'SHEET' : tier === 'SMALL' ? 'BLENDED' : 'AI',
        kind: 'CATEGORICAL',
        n_effective: tier === 'SUFFICIENT' ? 118 : tier === 'SMALL' ? 15 : 0,
        matched_column: 'Bạn mua online không?',
        rule: { entry_id: '1001', question_type: 2, weights: { Có: 70, Không: 30 } },
        raw_weights: { Có: 100, Không: 0 },
        weights_by_blend: {
          SMOOTH: { Có: 65, Không: 35 },
          BALANCED: { Có: 78, Không: 22 },
          STRICT: { Có: 95, Không: 5 },
        },
        weights_with_floor: { Có: 99, Không: 1 },
        requires_manual_choice: false,
        manual_reason: null,
        reference_examples: [],
        other_samples: [],
      },
      {
        entry_id: '1005',
        title: 'Góp ý thêm',
        page_index: 2,
        question_type: 1,
        tier,
        source: tier === 'SUFFICIENT' ? 'SHEET' : 'AI',
        kind: 'TEXT',
        n_effective: tier === 'SUFFICIENT' ? 90 : 0,
        matched_column: 'Góp ý thêm',
        rule: { entry_id: '1005', question_type: 1, answer_rate: 80 },
        raw_weights: {},
        weights_by_blend: {},
        weights_with_floor: {},
        requires_manual_choice: true,
        manual_reason: 'Câu theo dõi nguồn — cần tự chọn.',
        reference_examples: ['Giao nhanh', 'Giá hợp lý'],
        other_samples: [],
      },
    ],
    spss_groups: [
      {
        group_id: 'spss_auto_1',
        name: 'Đánh giá dịch vụ',
        entries: ['1003', '1004'],
        n_effective: tier === 'SUFFICIENT' ? 100 : 10,
        mean: 4.15,
        std: 0.78,
        r: 0.5,
        alpha_target: 0.82,
        observed_mean: tier === 'EMPTY' ? null : 4.15,
        observed_std: tier === 'EMPTY' ? null : 0.78,
        observed_alpha: tier === 'SUFFICIENT' ? 0.82 : null,
        warning: null,
        recommended_checked: true,
      },
    ],
    branches: [],
    sensitive_entries: ['1005'],
    text_with_examples: 1,
  };
}

describe('presets thông minh & advisorApply & store undo', () => {
  beforeEach(() => {
    useFormConfigStore.getState().resetConfig('f-adv');
    suggestMock.mockReset();
  });

  it('phân biệt câu danh mục (Giới tính) với câu thang đo & preset concentrated cộng đúng 100%', () => {
    const structure = sampleStructure();
    const categorical = structure.questions[0]!; // Giới tính
    const grid = { ...categorical, type_id: 7, type_name: 'GRID' };
    const age = {
      ...categorical,
      options: ['dưới 18 tuổi', 'từ 18 - 24 tuổi', 'từ 25 - 34 tuổi', 'trên 45 tuổi'].map((v) => ({
        label: v, value: v, is_other: false, jump_to_section_id: null,
      })),
    };
    expect(isOrdinalQuestion(categorical)).toBe(false);
    expect(isOrdinalQuestion(grid)).toBe(true);
    expect(isOrdinalQuestion(age)).toBe(true);
    const weights = presetWeights('concentrated', 4);
    expect(weights.reduce((s, v) => s + v, 0)).toBe(100);
    expect(weights[0]!).toBeGreaterThan(60);
  });

  it('áp cấu hình từ advisor và hoàn tác khôi phục đúng trạng thái trước đó', () => {
    const store = useFormConfigStore.getState();
    store.updateRule('f-adv', { entry_id: '1001', question_type: 2, weights: { Có: 50, Không: 50 } });

    const { rules, groups, meta } = buildAppliedConfig(makeSuggestion('SMALL'), {
      blend: 'STRICT',
      keepMinOne: false,
      selectedGroupIds: new Set(['spss_auto_1']),
      sensitiveDecisions: { '1005': { mode: 'skip' } },
      useTextReferences: true,
    });
    expect(rules).toHaveLength(1); // 1005 bị bỏ qua do mode='skip'
    expect(rules[0]?.weights).toEqual({ Có: 95, Không: 5 });
    expect(groups).toHaveLength(1);
    expect(meta.pendingManualCount).toBe(1);
    expect(meta.perQuestion['1005']?.referenceExamples).toEqual(['Giao nhanh', 'Giá hợp lý']);

    store.applyAdvisorConfig('f-adv', rules, groups, meta);
    expect(useFormConfigStore.getState().configs['f-adv']?.rules['1001']?.weights).toEqual({ Có: 95, Không: 5 });
    expect(useFormConfigStore.getState().configs['f-adv']?.groups).toHaveLength(1);

    store.undoAdvisorConfig('f-adv');
    expect(useFormConfigStore.getState().configs['f-adv']?.rules['1001']?.weights).toEqual({ Có: 50, Không: 50 });
    expect(useFormConfigStore.getState().configs['f-adv']?.groups).toHaveLength(0);
  });

  it('TH 3 chạy 0 lượt AI, hiển thị nhóm SPSS và áp vào store khi bấm Áp dụng', async () => {
    suggestMock.mockResolvedValue(makeSuggestion('SUFFICIENT'));
    const onClose = vi.fn();
    render(<AutoConfigDialog form={demoForm()} open onClose={onClose} />);

    fireEvent.change(screen.getByLabelText('Link Google Sheet câu trả lời'), {
      target: { value: 'https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Phân tích & gợi ý/ }));

    expect(await screen.findByText(/Trường hợp 3 · Đủ dữ liệu/)).toBeInTheDocument();
    expect(screen.getByText(/0 lượt AI/)).toBeInTheDocument();
    expect(screen.getByText(/Đánh giá dịch vụ/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Áp dụng cho/ }));
    expect(onClose).toHaveBeenCalledTimes(1);
    expect(useFormConfigStore.getState().configs['f-adv']?.groups).toHaveLength(1);
  });

  it('TH 2 đổi mức làm mượt cập nhật tỷ lệ tức thì mà không gọi lại API', async () => {
    suggestMock.mockResolvedValue(makeSuggestion('SMALL'));
    render(<AutoConfigDialog form={demoForm()} open onClose={vi.fn()} />);

    fireEvent.click(screen.getByRole('radio', { name: /Chưa có ai điền/ }));
    fireEvent.click(screen.getByRole('button', { name: /Để AI gợi ý cả form/ }));

    expect(await screen.findByText(/Trường hợp 2 · Dữ liệu còn ít/)).toBeInTheDocument();
    expect(screen.getByText('65%')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('radio', { name: 'Bám sát Sheet' }));
    expect(screen.getByText('95%')).toBeInTheDocument();
    expect(suggestMock).toHaveBeenCalledTimes(1);
  });

  it('Sheet riêng tư (403 SHEET_PRIVATE) hiện hướng dẫn 2 cách xử lý', async () => {
    suggestMock.mockRejectedValue(new ApiError('Sheet riêng tư', 403, [], 'SHEET_PRIVATE'));
    render(<AutoConfigDialog form={demoForm()} open onClose={vi.fn()} />);

    fireEvent.change(screen.getByLabelText('Link Google Sheet câu trả lời'), {
      target: { value: 'https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Phân tích & gợi ý/ }));

    await waitFor(() => expect(screen.getByText(/đang ở chế độ riêng tư/)).toBeInTheDocument());
    expect(screen.getAllByText(/Bất kỳ ai có đường liên kết/).length).toBeGreaterThanOrEqual(2);
  });
});
