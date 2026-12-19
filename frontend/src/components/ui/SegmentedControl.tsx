import { cn } from '@/lib/cn';

export interface SegmentOption<T> {
  value: T;
  label: string;
}

/** Nhóm nút chọn một (radiogroup), kiểu "Sáng · Tối · Theo Windows". */
export function SegmentedControl<T extends string>({ label, options, value, onChange, className }: {
  label: string;
  options: SegmentOption<T>[];
  value: T | null;
  onChange: (value: T) => void;
  className?: string;
}) {
  return (
    <div role="radiogroup" aria-label={label} className={cn('flex max-w-md gap-1 rounded-[10px] bg-sunken p-1', className)}>
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          role="radio"
          aria-checked={value === option.value}
          onClick={() => onChange(option.value)}
          className={cn('min-h-10 flex-1 cursor-pointer rounded-[7px] border-0 px-2 text-[13px]', value === option.value ? 'bg-surface font-semibold text-ink' : 'bg-transparent text-muted')}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}
