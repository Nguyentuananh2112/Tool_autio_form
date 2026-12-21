import { Download, RefreshCw, Upload } from 'lucide-react';
import { useId, useRef, useState } from 'react';

import { Alert } from '@/components/ui/Alert';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { TextInput } from '@/components/ui/Field';
import { useFormParse } from '@/hooks/useFormParse';
import { importFormConfig, serializeFormConfig } from '@/lib/configTransfer';
import { isBranching } from '@/lib/questions';
import { useFormConfig, useFormConfigStore } from '@/store/formConfigStore';
import type { FormDetail } from '@/types/form';

export function WorkspaceHeader({ form }: { form: FormDetail }) {
  const config = useFormConfig(form.id);
  const patchConfig = useFormConfigStore((s) => s.patchConfig);
  const patchRules = useFormConfigStore((s) => s.patchRules);
  const urlId = useId();
  const fileRef = useRef<HTMLInputElement>(null);
  const [url, setUrl] = useState(form.view_url);
  const [showUrlBar, setShowUrlBar] = useState(false);
  const [transferNote, setTransferNote] = useState<{ tone: 'ok' | 'warn' | 'bad'; text: string } | null>(null);
  const { busy, error, parse } = useFormParse();
  const branches = form.structure.questions.filter(isBranching).length;
  const chips = [`${form.total_pages} trang`, `${form.question_count} câu hỏi`];
  if (branches > 0) chips.push(`${branches} câu rẽ nhánh`);
  if (config.groups.length > 0) chips.push(`${config.groups.length} nhóm SPSS`);

  const handleExport = () => {
    const payload = serializeFormConfig(form.structure, config);
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
    const href = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = href;
    link.download = `cau-hinh-${form.id.slice(0, 8)}.json`;
    link.click();
    URL.revokeObjectURL(href);
  };

  const handleImport = async (file: File | undefined) => {
    if (!file) return;
    try {
      const res = importFormConfig(await file.text(), form.structure);
      patchRules(form.id, res.rules);
      patchConfig(form.id, {
        ...(res.groups.length > 0 ? { groups: res.groups } : {}),
        ...(res.target ? { target: res.target } : {}),
        ...(res.schedule ? { schedule: res.schedule } : {}),
        ...(res.emailConfig ? { emailConfig: res.emailConfig } : {}),
      });
      const extra = res.matchedGroups > 0 ? ` · ${res.matchedGroups} nhóm SPSS` : '';
      const miss = res.unmatchedTitles.length > 0 ? ` (${res.unmatchedTitles.length} câu khác tên giữ mặc định)` : '';
      setTransferNote({
        tone: res.unmatchedTitles.length > 0 ? 'warn' : 'ok',
        text: `Đã nhập ${res.matchedCount}/${res.totalExported} câu${extra}${miss}.`,
      });
    } catch (err) {
      setTransferNote({ tone: 'bad', text: err instanceof Error ? err.message : 'Không nhập được file cấu hình.' });
    }
  };

  return (
    <header className="flex flex-col gap-2.5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex min-w-0 flex-col gap-1">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="m-0 text-xl font-bold tracking-tight sm:text-2xl">{form.title}</h1>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {form.is_demo && <Badge tone="accent">Chế độ tập dùng — không gửi gì ra ngoài</Badge>}
            {chips.map((chip) => <Badge key={chip}>{chip}</Badge>)}
          </div>
        </div>
        {!form.is_demo && (
          <div className="flex flex-wrap items-center gap-1.5">
            <Button size="sm" variant="secondary" onClick={handleExport} title="Xuất cấu hình (.json) để chia sẻ nhóm">
              <Download aria-hidden className="size-3.5" />
              Xuất cấu hình
            </Button>
            <Button size="sm" variant="secondary" onClick={() => fileRef.current?.click()} title="Nhập cấu hình (.json) từ đồng đội">
              <Upload aria-hidden className="size-3.5" />
              Nhập cấu hình
            </Button>
            <input
              ref={fileRef}
              type="file"
              accept=".json,application/json"
              className="hidden"
              onChange={(e) => { void handleImport(e.target.files?.[0]); e.target.value = ''; }}
            />
            <Button size="sm" variant="secondary" onClick={() => setShowUrlBar((v) => !v)} aria-expanded={showUrlBar}>
              <RefreshCw aria-hidden className="size-3.5" />
              {showUrlBar ? 'Ẩn ô link' : 'Đổi link'}
            </Button>
          </div>
        )}
      </div>
      {!form.is_demo && showUrlBar && (
        <form className="flex flex-wrap gap-2 rounded-xl border border-line bg-surface p-3" onSubmit={(e) => { e.preventDefault(); void parse(url); }}>
          <label htmlFor={urlId} className="sr-only">Link Google Form</label>
          <TextInput id={urlId} value={url} onChange={(e) => setUrl(e.target.value)} className="min-w-[260px] flex-1 font-mono text-[13px]" />
          <Button type="submit" variant="secondary" loading={busy === 'parse'}>Phân tích lại</Button>
        </form>
      )}
      {transferNote && <Alert tone={transferNote.tone} title={transferNote.text} />}
      {error && <Alert tone="bad" title={error.message} />}
    </header>
  );
}
