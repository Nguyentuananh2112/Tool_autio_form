import { useRef, useState } from 'react';

import { Alert } from '@/components/ui/Alert';
import { Button } from '@/components/ui/Button';
import { useGeminiPool } from '@/hooks/useGeminiPool';
import { isText } from '@/lib/questions';
import type { Readiness } from '@/lib/readiness';
import { useFormConfigStore } from '@/store/formConfigStore';
import type { ParsedFormStructure } from '@/types/form';

/** Cảnh báo câu còn thiếu + nút sinh tất cả câu tự luận trống bằng Gemini tuần tự (có nút Dừng an toàn). */
export function MissingConfigAlert({ formId, structure, readiness }: {
  formId: string;
  structure: ParsedFormStructure;
  readiness: Readiness;
}) {
  const updateRule = useFormConfigStore((s) => s.updateRule);
  const { error, generate } = useGeminiPool();
  const [running, setRunning] = useState(false);
  const [progress, setProgress] = useState<string | null>(null);
  const [stoppedNote, setStoppedNote] = useState<string | null>(null);
  const cancelRef = useRef(false);

  if (readiness.issues.length === 0) return null;

  const missingText = structure.questions.filter(
    (q) => isText(q) && readiness.issues.some((issue) => issue.entryId === q.entry_id),
  );

  const generateAll = async () => {
    cancelRef.current = false;
    setStoppedNote(null);
    setRunning(true);
    let saved = 0;
    const queue = [...missingText];
    try {
      for (const [index, question] of queue.entries()) {
        if (cancelRef.current) break;
        setProgress(`Đang sinh ${index + 1} / ${queue.length}…`);
        const latestConfig = useFormConfigStore.getState().configs[formId];
        const existing = latestConfig?.rules[question.entry_id];
        const context = existing?.ai_context?.trim() || structure.title;
        const persona = existing?.ai_persona?.trim() || undefined;
        const refs = latestConfig?.advisorMeta?.perQuestion[question.entry_id]?.referenceExamples;
        const answers = await generate(question.title, context, persona, refs);
        if (!answers) break;
        updateRule(formId, {
          ...existing,
          entry_id: question.entry_id,
          question_type: question.type_id,
          text_pool: answers,
          ai_context: context,
        });
        saved += 1;
      }
      if (cancelRef.current) {
        setStoppedNote(saved > 0 ? `Đã dừng — đã lưu ${saved} câu vừa sinh.` : 'Đã dừng sinh câu tự luận.');
      }
    } finally {
      setRunning(false);
      setProgress(null);
    }
  };

  return (
    <Alert
      tone="warn"
      title={`${readiness.issues.length} câu chưa cấu hình xong`}
      action={missingText.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" variant="primary" onClick={() => void generateAll()} loading={running}>
            {progress ?? `Sinh ${missingText.length} câu tự luận bằng Gemini`}
          </Button>
          {running && (
            <Button size="sm" variant="secondary" onClick={() => { cancelRef.current = true; }}>
              Dừng
            </Button>
          )}
        </div>
      )}
    >
      Cần bổ sung trước khi chạy. Các câu có viền cam là câu còn thiếu.
      {stoppedNote && <div className="mt-1 text-muted">{stoppedNote}</div>}
      {error && <div className="mt-1 text-bad">{error.message}</div>}
    </Alert>
  );
}
