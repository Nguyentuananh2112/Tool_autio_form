import type { QuestionKind } from '@/types/advisor';
import { type ParsedQuestion, QuestionType } from '@/types/form';

import { choiceOptions } from './questions';

/** Preset tỷ lệ cho câu một lựa chọn (Mục 7 spec + SPEC-025): kết quả là % nguyên, tổng = 100. */
export type PresetKind = 'uniform' | 'concentrated' | 'bell' | 'agree';

export const PRESET_LABELS: Record<PresetKind, string> = {
  uniform: 'Phân phối đều',
  concentrated: 'Tập trung 1 đáp án',
  bell: 'Hình chuông',
  agree: 'Nghiêng về cao',
};

const ORDINAL_HINTS = [
  'rất đồng ý', 'hoàn toàn', 'đồng ý', 'hài lòng', 'thường xuyên', 'hiếm khi', 'không bao giờ',
  'luôn luôn', 'thỉnh thoảng', 'rất tốt', 'rất kém', 'bình thường', 'dưới ', 'trên ', 'từ ',
  'tháng', 'năm', 'triệu', 'tuổi', 'mức độ', 'không biết', 'rất rõ',
];

/** Phân biệt câu có thứ bậc (Likert, thang đo, độ tuổi…) với câu danh mục (Giới tính, nghề nghiệp…). */
export function isOrdinalQuestion(question: ParsedQuestion, advisorKind?: QuestionKind): boolean {
  if (advisorKind === 'ORDINAL') return true;
  if (advisorKind === 'CATEGORICAL') return false;
  if (
    question.type_id === QuestionType.LINEAR_SCALE ||
    question.type_id === QuestionType.RATING ||
    question.type_id === QuestionType.GRID
  ) {
    return true;
  }
  const options = choiceOptions(question);
  if (options.length === 0) return false;
  if (options.every((o) => /^-?\d+$/.test(o.value.trim()))) return true;
  const joined = options.map((o) => o.label.toLowerCase()).join(' ');
  const hits = ORDINAL_HINTS.filter((hint) => joined.includes(hint)).length;
  return hits >= 2;
}

function normalizeTo100(raw: number[]): number[] {
  const total = raw.reduce((sum, v) => sum + v, 0);
  if (total <= 0 || raw.length === 0) return raw.map(() => 0);
  const scaled = raw.map((v) => (v * 100) / total);
  const floored = scaled.map(Math.floor);
  let remainder = 100 - floored.reduce((sum, v) => sum + v, 0);
  // Phần dư chia cho các ô có phần thập phân lớn nhất
  const order = scaled.map((v, i) => ({ i, frac: v - Math.floor(v) })).sort((a, b) => b.frac - a.frac);
  for (const { i } of order) {
    if (remainder <= 0) break;
    floored[i] = (floored[i] ?? 0) + 1;
    remainder -= 1;
  }
  return floored;
}

export function presetWeights(kind: PresetKind, count: number): number[] {
  if (count <= 0) return [];
  const indices = Array.from({ length: count }, (_, i) => i);
  if (kind === 'uniform') return normalizeTo100(indices.map(() => 1));
  if (kind === 'concentrated') {
    if (count === 1) return [100];
    // Tập trung mạnh vào đáp án đầu (~70%), phần còn lại giảm dần cho các đáp án khác
    return normalizeTo100(indices.map((i) => (i === 0 ? 70 : 30 / (count - 1) / (i === 1 ? 0.8 : 1.1))));
  }
  if (kind === 'bell') {
    const center = (count - 1) / 2;
    const spread = Math.max(count / 4, 0.75);
    return normalizeTo100(indices.map((i) => Math.exp(-((i - center) ** 2) / (2 * spread ** 2))));
  }
  // Nghiêng về các mức cao (VD Đồng ý / Rất đồng ý)
  return normalizeTo100(indices.map((i) => (i + 1) ** 2));
}
