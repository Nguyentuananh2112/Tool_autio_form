import { FileSpreadsheet, Sparkles, Upload } from 'lucide-react';
import { useId, useRef } from 'react';

import type { ApiError } from '@/api/client';
import { Alert, ErrorAlert } from '@/components/ui/Alert';
import { Badge } from '@/components/ui/Badge';
import { TextInput } from '@/components/ui/Field';
import { cn } from '@/lib/cn';

export type InputMode = 'sheet' | 'ai';

export function SourceInputStep({
  mode,
  onModeChange,
  sheetUrl,
  onSheetUrlChange,
  file,
  onFileChange,
  audience,
  onAudienceChange,
  error,
}: {
  mode: InputMode;
  onModeChange: (mode: InputMode) => void;
  sheetUrl: string;
  onSheetUrlChange: (url: string) => void;
  file: File | null;
  onFileChange: (file: File | null) => void;
  audience: string;
  onAudienceChange: (value: string) => void;
  error: ApiError | null;
}) {
  const urlId = useId();
  const audienceId = useId();
  const fileRef = useRef<HTMLInputElement>(null);

  const pickFile = (picked: File | null) => {
    onFileChange(picked);
    if (picked) onSheetUrlChange('');
  };

  return (
    <div className="flex flex-col gap-4">
      <div className="grid gap-3 sm:grid-cols-2" role="radiogroup" aria-label="Nguồn gợi ý cấu hình">
        <button
          type="button"
          role="radio"
          aria-checked={mode === 'sheet'}
          onClick={() => onModeChange('sheet')}
          className={cn(
            'flex cursor-pointer flex-col gap-1.5 rounded-xl border p-4 text-left transition',
            mode === 'sheet' ? 'border-accent bg-accent-soft' : 'border-line bg-surface hover:bg-sunken',
          )}
        >
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-sm font-semibold">
              <FileSpreadsheet aria-hidden className="size-4 text-accent" />
              Có sẵn bảng câu trả lời
            </span>
            <Badge tone="accent">Chính xác nhất</Badge>
          </div>
          <span className="text-xs text-muted">
            Dán link Google Sheet hoặc chọn file Excel/CSV tải từ Google Forms.
          </span>
        </button>

        <button
          type="button"
          role="radio"
          aria-checked={mode === 'ai'}
          onClick={() => onModeChange('ai')}
          className={cn(
            'flex cursor-pointer flex-col gap-1.5 rounded-xl border p-4 text-left transition',
            mode === 'ai' ? 'border-accent bg-accent-soft' : 'border-line bg-surface hover:bg-sunken',
          )}
        >
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-sm font-semibold">
              <Sparkles aria-hidden className="size-4 text-accent" />
              Chưa có ai điền
            </span>
            <Badge>1 lượt AI</Badge>
          </div>
          <span className="text-xs text-muted">
            Gemini đọc toàn bộ câu hỏi và tự điền tỷ lệ thực tế thay cho chia đều.
          </span>
        </button>
      </div>

      {mode === 'sheet' && (
        <div className="flex flex-col gap-3">
          <div className="flex flex-col gap-1.5">
            <label htmlFor={urlId} className="text-xs font-semibold">Link Google Sheet câu trả lời</label>
            <TextInput
              id={urlId}
              type="url"
              value={sheetUrl}
              onChange={(e) => { onSheetUrlChange(e.target.value); if (e.target.value) onFileChange(null); }}
              placeholder="https://docs.google.com/spreadsheets/d/.../edit"
              className="font-mono text-[13px]"
            />
            <span className="text-xs text-muted">
              Sheet cần bật <b>Chia sẻ → Bất kỳ ai có đường liên kết (Người xem)</b>. Nếu muốn giữ riêng tư, chọn file bên dưới.
            </span>
          </div>

          <div className="flex items-center gap-3 text-xs text-muted">
            <span className="h-px flex-1 bg-line" />
            <span>hoặc chọn file Excel / CSV trên máy (Sheet riêng tư)</span>
            <span className="h-px flex-1 bg-line" />
          </div>

          <div
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              const dropped = e.dataTransfer.files?.[0];
              if (dropped) pickFile(dropped);
            }}
            className="flex flex-col items-center gap-2 rounded-xl border border-dashed border-line bg-sunken px-4 py-4 text-center"
          >
            <input
              ref={fileRef}
              type="file"
              accept=".xlsx,.xlsm,.csv"
              className="hidden"
              onChange={(e) => pickFile(e.target.files?.[0] ?? null)}
            />
            {file ? (
              <div className="flex flex-wrap items-center justify-center gap-2 text-sm">
                <Badge tone="ok">{file.name}</Badge>
                <button type="button" onClick={() => onFileChange(null)} className="cursor-pointer border-0 bg-transparent text-xs text-muted underline">
                  Gỡ file
                </button>
              </div>
            ) : (
              <>
                <button
                  type="button"
                  onClick={() => fileRef.current?.click()}
                  className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-xs font-semibold hover:bg-bg"
                >
                  <Upload aria-hidden className="size-3.5" />
                  Chọn file .xlsx hoặc .csv
                </button>
                <span className="text-xs text-muted">Trong Google Sheets: Tệp → Tải xuống → Excel (.xlsx) hoặc CSV</span>
              </>
            )}
          </div>
        </div>
      )}

      {mode === 'ai' ? (
        <div className="flex flex-col gap-1.5">
          <label htmlFor={audienceId} className="text-xs font-semibold">
            Mô tả ngắn đối tượng khảo sát <span className="font-normal text-muted">(tùy chọn — giúp AI gợi ý sát hơn)</span>
          </label>
          <TextInput
            id={audienceId}
            value={audience}
            onChange={(e) => onAudienceChange(e.target.value)}
            placeholder="VD: Sinh viên đại học tại Hà Nội, chủ yếu 18–24 tuổi"
          />
        </div>
      ) : (
        <details className="rounded-xl border border-line bg-sunken/60 px-3.5 py-2.5">
          <summary className="cursor-pointer text-xs font-medium text-muted">
            Tùy chọn thêm: mô tả đối tượng khảo sát (chỉ cần nếu bảng còn ít dòng)
          </summary>
          <div className="mt-2.5 flex flex-col gap-1.5">
            <label htmlFor={audienceId} className="sr-only">Mô tả ngắn đối tượng khảo sát</label>
            <TextInput
              id={audienceId}
              value={audience}
              onChange={(e) => onAudienceChange(e.target.value)}
              placeholder="VD: Sinh viên đại học tại Hà Nội, chủ yếu 18–24 tuổi"
            />
          </div>
        </details>
      )}

      {error?.code === 'SHEET_PRIVATE' ? (
        <Alert tone="bad" title="Không mở được Google Sheet này vì đang ở chế độ riêng tư">
          Chọn 1 trong 2 cách: (1) Trong Google Sheets bấm <b>Chia sẻ → Bất kỳ ai có đường liên kết (Người xem)</b> rồi bấm thử lại;
          hoặc (2) Tải file <code className="font-mono">.xlsx</code> / <code className="font-mono">.csv</code> rồi chọn file ở khung phía trên.
        </Alert>
      ) : (
        <ErrorAlert error={error} />
      )}
    </div>
  );
}
