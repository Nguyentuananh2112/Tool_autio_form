import { Mail } from 'lucide-react';
import { useId } from 'react';

import { Badge } from '@/components/ui/Badge';
import { Card } from '@/components/ui/Card';
import { Field, TextArea, TextInput } from '@/components/ui/Field';
import { SegmentedControl } from '@/components/ui/SegmentedControl';
import { useFormConfig, useFormConfigStore } from '@/store/formConfigStore';
import type { EmailConfig } from '@/types/campaign';
import type { ParsedFormStructure } from '@/types/form';

const DEFAULT_EMAIL_CONFIG: EmailConfig = { mode: 'AUTO', domains: ['gmail.com'], custom_emails: [] };
const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

/** Thẻ cấu hình email cho form bật "Thu thập email — Người trả lời nhập" (RISK-003). */
export function EmailConfigCard({ formId, structure }: { formId: string; structure: ParsedFormStructure }) {
  const config = useFormConfig(formId);
  const patch = useFormConfigStore((s) => s.patchConfig);
  const domainsId = useId();
  const customId = useId();

  if (structure.email_collection !== 'RESPONDER_INPUT') return null;

  const emailCfg = config.emailConfig ?? DEFAULT_EMAIL_CONFIG;
  const setEmail = (next: Partial<EmailConfig>) => patch(formId, { emailConfig: { ...emailCfg, ...next } });
  const validCustomCount = emailCfg.custom_emails.filter((e) => EMAIL_RE.test(e.trim())).length;

  return (
    <Card className="flex flex-col gap-3 border-accent-line p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Mail aria-hidden className="size-4 text-accent" />
          <strong className="text-sm">Form này yêu cầu nhập Địa chỉ email</strong>
          <Badge tone="accent">Bắt buộc</Badge>
        </div>
        <SegmentedControl<'AUTO' | 'CUSTOM'>
          label="Cách tạo email"
          value={emailCfg.mode}
          onChange={(mode) => setEmail({ mode })}
          options={[
            { value: 'AUTO', label: 'Tự sinh email' },
            { value: 'CUSTOM', label: 'Danh sách riêng' },
          ]}
        />
      </div>

      {emailCfg.mode === 'AUTO' ? (
        <Field
          label="Đuôi email (cách nhau bằng dấu phẩy)"
          htmlFor={domainsId}
          hint="App tự ghép tên tiếng Việt không dấu + năm sinh, đảm bảo không trùng nhau trong cùng chiến dịch."
        >
          <TextInput
            id={domainsId}
            value={emailCfg.domains.join(', ')}
            placeholder="gmail.com, outlook.com"
            onChange={(e) => setEmail({ domains: e.target.value.split(',').map((d) => d.trim()).filter(Boolean) })}
          />
        </Field>
      ) : (
        <Field
          label={`Danh sách email (mỗi dòng 1 email · ${validCustomCount} hợp lệ)`}
          htmlFor={customId}
          hint="Nếu ít hơn số phản hồi cần gửi, app sẽ xoay vòng từ danh sách này."
        >
          <TextArea
            id={customId}
            rows={3}
            value={emailCfg.custom_emails.join('\n')}
            placeholder={'minhanh04@gmail.com\ntuananh.le@st.neu.edu.vn'}
            onChange={(e) => setEmail({ custom_emails: e.target.value.split(/\r?\n/).map((l) => l.trim()).filter(Boolean) })}
          />
        </Field>
      )}
    </Card>
  );
}
