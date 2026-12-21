import { defaultFormConfig } from '@/store/formConfigStore';
import type { ParsedFormStructure } from '@/types/form';

import { importFormConfig, serializeFormConfig } from './configTransfer';

function makeForm(idPrefix: string): ParsedFormStructure {
  return {
    title: 'Khảo sát mẫu',
    description: null,
    view_url: `https://docs.google.com/forms/d/e/${idPrefix}/viewform`,
    submit_url: `https://docs.google.com/forms/d/e/${idPrefix}/formResponse`,
    fbzx: '1',
    total_pages: 1,
    sections: [{ page_index: 0, section_item_id: null, title: 'Trang 1', description: null, navigation_action: 'NEXT_PAGE', jump_to_section_id: null }],
    questions: [
      { item_id: 1, entry_id: `${idPrefix}1`, title: 'Giới tính của bạn?', description: null, type_id: 2, type_name: 'MULTIPLE_CHOICE', page_index: 0, is_required: true, options: [{ label: 'Nam', value: 'Nam', is_other: false, jump_to_section_id: null }, { label: 'Nữ', value: 'Nữ', is_other: false, jump_to_section_id: null }], scale_low_label: null, scale_high_label: null, grid_item_id: null, grid_title: null, row_label: null, is_multi_select: false },
      { item_id: 2, entry_id: `${idPrefix}2`, title: 'Đánh giá tốc độ', description: null, type_id: 5, type_name: 'LINEAR_SCALE', page_index: 0, is_required: true, options: ['1', '2', '3', '4', '5'].map((v) => ({ label: v, value: v, is_other: false, jump_to_section_id: null })), scale_low_label: null, scale_high_label: null, grid_item_id: null, grid_title: null, row_label: null, is_multi_select: false },
      { item_id: 3, entry_id: `${idPrefix}3`, title: 'Đánh giá ổn định', description: null, type_id: 5, type_name: 'LINEAR_SCALE', page_index: 0, is_required: true, options: ['1', '2', '3', '4', '5'].map((v) => ({ label: v, value: v, is_other: false, jump_to_section_id: null })), scale_low_label: null, scale_high_label: null, grid_item_id: null, grid_title: null, row_label: null, is_multi_select: false },
    ],
  };
}

describe('#7 Xuất / Nhập cấu hình form (.json) với so khớp 3 tầng', () => {
  it('xuất JSON sạch (không lộ proxy) và nhập khớp 100% sang bản sao khác entry_id', () => {
    const sourceForm = makeForm('100');
    const cloneForm = makeForm('999');
    const cfg = {
      ...defaultFormConfig(),
      target: 150,
      proxy: 'http://secret:pass@1.2.3.4:8080',
      rules: {
        '1001': { entry_id: '1001', question_type: 2, weights: { Nam: 40, Nữ: 60 } },
        '1002': { entry_id: '1002', question_type: 5, weights: { '4': 60, '5': 40 } },
      },
      groups: [
        { group_id: 'g1', name: 'Chất lượng', mean: 4.0, std: 0.7, r: null, alpha_target: 0.85, entries: ['1002', '1003'], reversed_entries: [], calibrate: true },
      ],
    };

    const json = JSON.stringify(serializeFormConfig(sourceForm, cfg));
    expect(json).not.toContain('secret:pass');

    const imported = importFormConfig(json, cloneForm);
    expect(imported.matchedCount).toBe(2);
    expect(imported.unmatchedTitles).toEqual([]);
    expect(imported.rules.map((r) => r.entry_id)).toEqual(['9991', '9992']);
    expect(imported.groups[0]?.entries).toEqual(['9992', '9993']);
    expect(imported.target).toBe(150);
  });

  it('báo rõ câu không khớp và từ chối file JSON hỏng', () => {
    const sourceForm = makeForm('100');
    const partialForm = { ...makeForm('999'), questions: makeForm('999').questions.slice(0, 1) };
    const cfg = {
      ...defaultFormConfig(),
      rules: {
        '1001': { entry_id: '1001', question_type: 2, weights: { Nam: 50, Nữ: 50 } },
        '1002': { entry_id: '1002', question_type: 5, weights: { '5': 100 } },
      },
    };
    const res = importFormConfig(JSON.stringify(serializeFormConfig(sourceForm, cfg)), partialForm);
    expect(res.matchedCount).toBe(1);
    expect(res.unmatchedTitles).toEqual(['Đánh giá tốc độ']);
    expect(() => importFormConfig('not-json', partialForm)).toThrow(/JSON hợp lệ/);
  });
});
