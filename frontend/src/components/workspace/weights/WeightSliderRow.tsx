import { useId, type ReactNode } from 'react';

/**
 * Một dòng "lựa chọn — thanh kéo — ô %". Bố cục theo bề rộng của chính dòng (container query), không theo màn hình:
 * - Hẹp (< 28rem): tên lựa chọn nằm trên, thanh kéo + ô % ở dòng dưới.
 * - Rộng: 3 cột; tên co lại trước, thanh kéo luôn ≥ 8rem (BUG-022: trước đây được phép co về 0px).
 */
export function WeightSliderRow({ label, sublabel, value, onChange, disabled = false }: {
  label: string;
  sublabel?: ReactNode;
  value: number;
  onChange: (value: number) => void;
  disabled?: boolean;
}) {
  const id = useId();
  return (
    <div className="@container">
      <div
        data-testid="weight-row"
        className="grid grid-cols-[minmax(8rem,1fr)_72px] items-center gap-x-3.5 gap-y-1.5 @md:grid-cols-[minmax(6rem,14rem)_minmax(8rem,1fr)_72px]"
      >
        <div className="col-span-2 flex min-w-0 flex-col gap-0.5 @md:col-span-1">
          <label htmlFor={id} className="text-sm break-words">{label}</label>
          {sublabel && <span className="text-xs text-accent">{sublabel}</span>}
        </div>
        <input id={id} type="range" min={0} max={100} step={1} value={value} disabled={disabled} onChange={(e) => onChange(Number(e.target.value))} className="w-full min-w-0" />
        <div className="flex items-center justify-end gap-1">
          <input
            type="number"
            min={0}
            max={100}
            value={value}
            disabled={disabled}
            aria-label={`Tỷ lệ % cho ${label}`}
            onChange={(e) => onChange(Math.max(0, Math.min(100, Number(e.target.value) || 0)))}
            className="tabular w-14 rounded-md border border-line bg-bg px-1.5 py-1 text-right text-sm font-semibold"
          />
          <span aria-hidden className="text-sm text-muted">%</span>
        </div>
      </div>
    </div>
  );
}
