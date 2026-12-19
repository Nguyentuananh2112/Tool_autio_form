import { Sparkles } from 'lucide-react';
import { useState } from 'react';

import { AiQuotaDialog } from '@/components/logic/AiQuotaDialog';
import { Button } from '@/components/ui/Button';
import { Dialog } from '@/components/ui/Dialog';
import { useConfigAdvisor } from '@/hooks/useConfigAdvisor';
import { useFormConfigStore } from '@/store/formConfigStore';
import type { BlendStrength, ConfigSuggestionResponse, SensitiveChoice } from '@/types/advisor';
import type { FormDetail } from '@/types/form';

import { buildAppliedConfig } from './advisorApply';
import { type InputMode, SourceInputStep } from './SourceInputStep';
import { SuggestionReviewStep } from './SuggestionReviewStep';

/** Màn 14: Hộp thoại Tự cấu hình nhanh (2 bước: chọn nguồn Sheet/File/AI → rà soát & áp dụng). */
export function AutoConfigDialog({
  form,
  open,
  onClose,
}: {
  form: FormDetail;
  open: boolean;
  onClose: () => void;
}) {
  const applyAdvisorConfig = useFormConfigStore((s) => s.applyAdvisorConfig);
  const advisor = useConfigAdvisor(form.id);

  const [mode, setMode] = useState<InputMode>('sheet');
  const [sheetUrl, setSheetUrl] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [audience, setAudience] = useState('');

  // State cho bước xem trước
  const [blend, setBlend] = useState<BlendStrength>('SMOOTH');
  const [keepMinOne, setKeepMinOne] = useState(false);
  const [selectedGroups, setSelectedGroups] = useState<Set<string>>(new Set());
  const [sensitiveDecisions, setSensitiveDecisions] = useState<Record<string, SensitiveChoice>>({});
  const [useTextRefs, setUseTextRefs] = useState(true);

  const initReviewDefaults = (res: ConfigSuggestionResponse) => {
    setBlend('SMOOTH');
    setKeepMinOne(false);
    setSelectedGroups(new Set(res.spss_groups.filter((g) => g.recommended_checked).map((g) => g.group_id)));
    setSensitiveDecisions(Object.fromEntries(res.sensitive_entries.map((id) => [id, { mode: 'skip' as const }])));
    setUseTextRefs(res.text_with_examples > 0);
  };

  const runAnalyze = async () => {
    const res = await advisor.analyze({
      sheetUrl: mode === 'sheet' ? sheetUrl : undefined,
      file: mode === 'sheet' ? file : null,
      targetAudience: audience,
      blendStrength: 'SMOOTH',
    });
    if (res) initReviewDefaults(res);
  };

  const toggleGroup = (groupId: string) => {
    setSelectedGroups((prev) => {
      const next = new Set(prev);
      if (next.has(groupId)) next.delete(groupId);
      else next.add(groupId);
      return next;
    });
  };

  const handleApply = () => {
    if (!advisor.result) return;
    const { rules, groups, meta } = buildAppliedConfig(advisor.result, {
      blend,
      keepMinOne,
      selectedGroupIds: selectedGroups,
      sensitiveDecisions,
      useTextReferences: useTextRefs,
    });
    applyAdvisorConfig(form.id, rules, groups, meta);
    advisor.reset();
    onClose();
  };

  const handleClose = () => {
    advisor.reset();
    onClose();
  };

  const canAnalyze = mode === 'ai' || Boolean(sheetUrl.trim()) || Boolean(file);
  const result = advisor.result;
  const appliedEstimate = result
    ? result.questions.filter((q) => !q.requires_manual_choice || (sensitiveDecisions[q.entry_id]?.mode ?? 'skip') !== 'skip').length
    : 0;

  return (
    <>
      <Dialog
        open={open}
        onClose={handleClose}
        size="lg"
        title={result ? 'Xem trước & áp dụng gợi ý cấu hình' : 'Tự cấu hình nhanh cho form này'}
        description={
          result
            ? 'Rà nhanh các điểm quan trọng bên dưới rồi bấm Áp dụng. Bạn luôn có thể chỉnh tay lại hoặc bấm Hoàn tác.'
            : `Form có ${form.question_count} câu (${form.total_pages} trang). Học tỷ lệ từ bảng câu trả lời đã có hoặc để AI gợi ý thay vì kéo từng câu.`
        }
        footer={
          result ? (
            <>
              <Button key="back" variant="quiet" onClick={advisor.reset}>← Chọn nguồn khác</Button>
              <Button key="apply" variant="primary" onClick={handleApply}>
                Áp dụng cho {appliedEstimate} câu{selectedGroups.size > 0 ? ` + ${selectedGroups.size} nhóm SPSS` : ''}
              </Button>
            </>
          ) : (
            <>
              <Button key="skip" variant="quiet" onClick={handleClose}>Bỏ qua, tự chỉnh tay</Button>
              <Button key="analyze" variant="primary" disabled={!canAnalyze} loading={advisor.busy} onClick={() => void runAnalyze()}>
                <Sparkles aria-hidden className="size-4" />
                {mode === 'ai' ? 'Để AI gợi ý cả form' : 'Phân tích & gợi ý'}
              </Button>
            </>
          )
        }
      >
        {result ? (
          <SuggestionReviewStep
            structure={form.structure}
            result={result}
            blend={blend}
            onBlendChange={setBlend}
            keepMinOne={keepMinOne}
            onKeepMinOneChange={setKeepMinOne}
            selectedGroups={selectedGroups}
            onToggleGroup={toggleGroup}
            sensitiveDecisions={sensitiveDecisions}
            onSensitiveChange={(entryId, choice) => setSensitiveDecisions((prev) => ({ ...prev, [entryId]: choice }))}
            useTextRefs={useTextRefs}
            onUseTextRefsChange={setUseTextRefs}
          />
        ) : (
          <SourceInputStep
            mode={mode}
            onModeChange={setMode}
            sheetUrl={sheetUrl}
            onSheetUrlChange={setSheetUrl}
            file={file}
            onFileChange={setFile}
            audience={audience}
            onAudienceChange={setAudience}
            error={advisor.error}
          />
        )}
      </Dialog>

      {advisor.quota && (
        <AiQuotaDialog
          keys={advisor.quota.keys}
          message={advisor.quota.message}
          onClose={advisor.dismissQuota}
          onSaved={advisor.retryAfterKeySaved}
        />
      )}
    </>
  );
}
