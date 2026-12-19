import { Button } from '@/components/ui/Button';
import { PRESET_LABELS, type PresetKind } from '@/lib/presets';

const ORDINAL_KINDS: PresetKind[] = ['uniform', 'bell', 'agree'];
const CATEGORICAL_KINDS: PresetKind[] = ['uniform', 'concentrated'];

export function PresetButtons({ onPick, ordinal = true }: { onPick: (kind: PresetKind) => void; ordinal?: boolean }) {
  const kinds = ordinal ? ORDINAL_KINDS : CATEGORICAL_KINDS;
  return (
    <div className="flex flex-wrap gap-1.5" role="group" aria-label="Phân phối nhanh">
      {kinds.map((kind) => (
        <Button key={kind} size="sm" onClick={() => onPick(kind)}>{PRESET_LABELS[kind]}</Button>
      ))}
    </div>
  );
}

export function WeightTotal({ total }: { total: number }) {
  const ok = Math.round(total) === 100;
  return (
    <span className={ok ? 'text-[13px] font-semibold text-ok' : 'text-[13px] font-semibold text-warn'}>
      Tổng {Math.round(total)}% {ok ? '✓' : '— sẽ được tự chia lại cho đủ 100%'}
    </span>
  );
}
