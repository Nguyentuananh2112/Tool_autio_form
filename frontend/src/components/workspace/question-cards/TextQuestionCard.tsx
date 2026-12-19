import { Sparkles } from 'lucide-react';
import { useId, useState } from 'react';
import { Link } from 'react-router-dom';

import { Alert } from '@/components/ui/Alert';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Field, Select, TextArea } from '@/components/ui/Field';
import { useGeminiPool, POOL_SIZE } from '@/hooks/useGeminiPool';
import { useQuestionRule } from '@/hooks/useQuestionRule';
import { useFormConfig } from '@/store/formConfigStore';
import type { ParsedQuestion } from '@/types/form';

import { AnswerPoolEditor } from '../weights/AnswerPoolEditor';
import { QuestionCardFrame } from './QuestionCardFrame';

const PERSONAS = ['Sinh viên đại học tại Việt Nam, 18–25 tuổi', 'Nhân viên văn phòng', 'Người làm tự do', 'Người lớn tuổi, viết ngắn gọn'];

/** Câu tự luận: pool câu trả lời mẫu (Gemini hoặc tự dán). */
export function TextQuestionCard({ formId, formTitle, question, tourId }: {
  formId: string;
  formTitle: string;
  question: ParsedQuestion;
  tourId?: string;
}) {
  const config = useFormConfig(formId);
  const referenceExamples = config.advisorMeta?.perQuestion[question.entry_id]?.referenceExamples;
  const { rule, update } = useQuestionRule(formId, question);
  const { busy, error, generate } = useGeminiPool();
  const contextId = useId();
  const personaId = useId();
  const [context, setContext] = useState(rule?.ai_context ?? formTitle);
  const [persona, setPersona] = useState(rule?.ai_persona ?? PERSONAS[0] ?? '');
  const pool = rule?.text_pool ?? [];
  const missing = question.is_required && pool.length === 0;

  const runGemini = async () => {
    const answers = await generate(question.title, context, persona, referenceExamples);
    if (answers) update({ text_pool: answers, ai_context: context, ai_persona: persona });
  };

  return (
    <QuestionCardFrame
      question={question}
      tourId={tourId}
      state={missing ? 'missing' : 'normal'}
      badges={(
        <>
          {missing ? <Badge tone="warn">Thiếu câu trả lời mẫu</Badge> : pool.length > 0 && <Badge tone="ok">{pool.length} câu mẫu</Badge>}
          {referenceExamples && referenceExamples.length > 0 && (
            <Badge tone="accent">Kèm bối cảnh bảng ({referenceExamples.length} mẫu)</Badge>
          )}
        </>
      )}
    >
      <div className="flex flex-wrap gap-3">
        <div className="min-w-[260px] flex-[2]">
          <Field label="Ngữ cảnh cho AI" htmlFor={contextId}>
            <TextArea id={contextId} rows={2} spellCheck={false} value={context} onChange={(e) => setContext(e.target.value)} />
          </Field>
        </div>
        <div className="min-w-[240px] flex-1">
          <Field label="Chân dung người trả lời" htmlFor={personaId}>
            <Select id={personaId} value={persona} onChange={(e) => setPersona(e.target.value)}>
              {PERSONAS.map((p) => <option key={p}>{p}</option>)}
            </Select>
          </Field>
        </div>
      </div>
      <div className="flex flex-wrap gap-2">
        <Button variant="primary" onClick={() => void runGemini()} loading={busy}><Sparkles aria-hidden className="size-4" />Sinh {POOL_SIZE} câu bằng Gemini</Button>
      </div>
      {error && (
        <Alert tone="bad" title={error.message}>
          {error.status === 400 && <Link to="/settings">Mở Cài đặt để nhập Gemini API key</Link>}
        </Alert>
      )}
      <AnswerPoolEditor label="Câu trả lời mẫu" value={pool} onChange={(lines) => update({ text_pool: lines })}
        emptyHint="Chưa có câu nào — bấm “Sinh bằng Gemini”, tự thêm từng câu, hoặc “Dán / sửa hàng loạt”." />
    </QuestionCardFrame>
  );
}
