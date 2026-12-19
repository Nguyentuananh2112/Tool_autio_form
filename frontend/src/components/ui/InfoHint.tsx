import { HelpCircle } from 'lucide-react';
import { useId, useState } from 'react';

import { cn } from '@/lib/cn';

const ALIGN_CLASS = {
  center: 'left-1/2 -translate-x-1/2',
  left: 'left-0',
  right: 'right-0',
} as const;

/** Nút "?" giải thích thuật ngữ bằng lời thường (quy tắc 4 trong CLAUDE.md). */
export function InfoHint({
  term,
  children,
  align = 'center',
}: {
  term: string;
  children: string;
  align?: 'center' | 'left' | 'right';
}) {
  const [open, setOpen] = useState(false);
  const id = useId();
  return (
    <span className="relative inline-flex">
      <button
        type="button"
        aria-label={`Giải thích: ${term}`}
        aria-expanded={open}
        aria-controls={id}
        onClick={(e) => {
          e.preventDefault();
          e.stopPropagation();
          setOpen((v) => !v);
        }}
        onBlur={() => setOpen(false)}
        onKeyDown={(e) => e.key === 'Escape' && setOpen(false)}
        className="inline-flex size-6 cursor-pointer items-center justify-center rounded-full text-muted hover:text-accent"
      >
        <HelpCircle aria-hidden className="size-4" />
      </button>
      {open && (
        <span
          id={id}
          role="tooltip"
          className={cn(
            'absolute bottom-7 z-40 w-72 rounded-lg bg-ink px-3 py-2 text-xs font-normal leading-relaxed text-surface shadow-lg',
            ALIGN_CLASS[align],
          )}
        >
          <strong className="mb-0.5 block">{term}</strong>
          {children}
        </span>
      )}
    </span>
  );
}
