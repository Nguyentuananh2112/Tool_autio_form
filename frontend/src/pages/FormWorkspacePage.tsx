import { useEffect, useState } from 'react';
import { useParams, useSearchParams } from 'react-router-dom';

import { formsApi } from '@/api/endpoints';
import { StepIndicator } from '@/components/layout/StepIndicator';
import { SpssPanel } from '@/components/spss/SpssPanel';
import { ErrorAlert } from '@/components/ui/Alert';
import { Spinner } from '@/components/ui/EmptyState';
import { AutoConfigBanner } from '@/components/workspace/advisor/AutoConfigBanner';
import { AutoConfigDialog } from '@/components/workspace/advisor/AutoConfigDialog';
import { EmailConfigCard } from '@/components/workspace/EmailConfigCard';
import { ExcelImportPanel } from '@/components/workspace/excel/ExcelImportPanel';
import { MissingConfigAlert } from '@/components/workspace/MissingConfigAlert';
import { PageRail } from '@/components/workspace/PageRail';
import { type QuestionFilter, QuestionFilterBar } from '@/components/workspace/QuestionFilterBar';
import { QuestionList } from '@/components/workspace/QuestionList';
import { RunSettingsPanel } from '@/components/workspace/run-settings/RunSettingsPanel';
import { SourceTabs, type WorkspaceTab } from '@/components/workspace/SourceTabs';
import { UnsupportedItemsAlert } from '@/components/workspace/UnsupportedItemsAlert';
import { WorkspaceHeader } from '@/components/workspace/WorkspaceHeader';
import { useAsyncData } from '@/hooks/useAsyncData';
import { isBranching, isText } from '@/lib/questions';
import { computeReadiness } from '@/lib/readiness';
import { useFormConfig } from '@/store/formConfigStore';
import type { FormDetail } from '@/types/form';

const TABS: WorkspaceTab[] = ['weights', 'spss', 'excel'];

function WorkspaceBody({ form }: { form: FormDetail }) {
  const [params, setParams] = useSearchParams();
  const config = useFormConfig(form.id);
  const requested = params.get('tab') as WorkspaceTab | null;
  const tab: WorkspaceTab = requested && TABS.includes(requested) ? requested : 'weights';
  const readiness = computeReadiness(form.structure, config.rules, config.groups, config.advisorMeta);
  const [advisorOpen, setAdvisorOpen] = useState(false);
  const [filter, setFilter] = useState<QuestionFilter>('all');

  const filterCounts = {
    all: form.structure.questions.length,
    attention: readiness.issues.length + readiness.manualReviews.length,
    text: form.structure.questions.filter(isText).length,
    branch: form.structure.questions.filter(isBranching).length,
  };

  // Ngay sau bước ① Phân tích Form thật (chưa có cấu hình): hỏi nhanh 1 lần, luôn có nút Bỏ qua
  useEffect(() => {
    if (params.get('suggest') !== '1' || form.is_demo) return;
    const isFresh = Object.keys(config.rules).length === 0 && config.groups.length === 0 && !config.advisorMeta;
    if (isFresh) setAdvisorOpen(true);
    const next = new URLSearchParams(params);
    next.delete('suggest');
    setParams(next, { replace: true });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [form.id]);

  return (
    <>
      <StepIndicator current={2} />
      <WorkspaceHeader form={form} />
      <UnsupportedItemsAlert structure={form.structure} />
      <SourceTabs active={tab} onChange={(next) => setParams({ tab: next }, { replace: true })} counts={{ spss: config.groups.length }} />
      {/* ISS-009 + SPEC-026: < 1600px (laptop 13–15") danh sách trang nằm ngang phía trên để cột câu hỏi rộng ~820px */}
      <div className={tab === 'weights' ? 'grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_300px] wide:grid-cols-[220px_minmax(0,1fr)_300px]' : 'grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_300px] wide:grid-cols-[minmax(0,1fr)_300px]'}>
        {tab === 'weights' && <PageRail structure={form.structure} readiness={readiness} onSelectPage={() => setFilter('all')} />}
        <div className="flex min-w-0 flex-col gap-3.5">
          {tab === 'weights' && (
            <>
              {config.dataSource !== 'EXCEL' && <AutoConfigBanner form={form} onOpen={() => setAdvisorOpen(true)} />}
              {config.dataSource !== 'EXCEL' && <EmailConfigCard formId={form.id} structure={form.structure} />}
              {config.dataSource !== 'EXCEL' && <MissingConfigAlert formId={form.id} structure={form.structure} readiness={readiness} />}
              <QuestionFilterBar active={filter} counts={filterCounts} onChange={setFilter} />
              <QuestionList
                formId={form.id}
                structure={form.structure}
                filter={filter}
                readiness={readiness}
                onOpenSpssTab={() => setParams({ tab: 'spss' }, { replace: true })}
                onResetFilter={() => setFilter('all')}
              />
            </>
          )}
          {tab === 'spss' && <SpssPanel formId={form.id} structure={form.structure} />}
          {tab === 'excel' && <ExcelImportPanel formId={form.id} structure={form.structure} />}
        </div>
        <RunSettingsPanel form={form} readiness={readiness} />
      </div>
      <AutoConfigDialog form={form} open={advisorOpen} onClose={() => setAdvisorOpen(false)} />
    </>
  );
}

export function FormWorkspacePage() {
  const { formId = '' } = useParams();
  const form = useAsyncData(() => formsApi.get(formId), [formId]);
  if (form.loading && !form.data) return <Spinner label="Đang mở form…" />;
  if (!form.data) return <ErrorAlert error={form.error ?? { message: 'Không tìm thấy form.' }} />;
  return <WorkspaceBody form={form.data} />;
}
