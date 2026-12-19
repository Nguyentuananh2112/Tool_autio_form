import { Activity, Download, HelpCircle, LayoutGrid, Settings, SlidersHorizontal, type LucideIcon } from 'lucide-react';
import { NavLink } from 'react-router-dom';

import { Button } from '@/components/ui/Button';
import { useUpdaterContext } from '@/components/update/UpdaterProvider';
import { cn } from '@/lib/cn';

interface NavItem {
  to: string;
  label: string;
  Icon: LucideIcon;
  end?: boolean;
}

const MAIN_ITEMS: NavItem[] = [
  { to: '/', label: 'Tổng quan', Icon: LayoutGrid, end: true },
  { to: '/forms', label: 'Cấu hình khảo sát', Icon: SlidersHorizontal },
  { to: '/campaigns', label: 'Chiến dịch', Icon: Activity },
];

/**
 * Thanh bên 3 cỡ (ISS-009): < md nằm ngang phía trên · md → 1100px chỉ icon (rộng 72px, nhường chỗ cho nội dung
 * trên laptop) · ≥ 1100px đầy đủ chữ (224px). Chữ ở chế độ icon vẫn còn cho trình đọc màn hình + tooltip.
 */
const HIDE_WHEN_COMPACT = 'md:sr-only navfull:not-sr-only';

const linkClass = ({ isActive }: { isActive: boolean }) =>
  cn(
    'flex min-h-11 items-center gap-3 rounded-[10px] px-3 text-sm no-underline md:justify-center navfull:justify-start',
    isActive ? 'bg-accent-soft font-semibold text-accent' : 'font-medium text-muted hover:bg-sunken hover:text-ink',
  );

function NavItemLink({ item }: { item: NavItem }) {
  return (
    <NavLink to={item.to} end={item.end} title={item.label} className={linkClass}>
      <item.Icon aria-hidden className="size-5 shrink-0" strokeWidth={1.8} />
      <span className={HIDE_WHEN_COMPACT}>{item.label}</span>
    </NavLink>
  );
}

function UpdateNotice() {
  const updater = useUpdaterContext();
  if (!updater.info) return null;
  if (updater.phase === 'available' && updater.snoozed) return null;
  if (updater.phase !== 'available' && updater.phase !== 'ready') return null;
  const isReady = updater.phase === 'ready';
  const title = isReady ? `Sẵn sàng cài ${updater.info.version}` : `Có bản cập nhật ${updater.info.version}`;
  return (
    <>
      <div className="flex flex-col gap-2.5 rounded-xl bg-accent-soft p-3.5 md:hidden navfull:flex">
        <strong className="flex items-center gap-2 text-[13px]"><span aria-hidden className="size-2 rounded-full bg-accent" />{title}</strong>
        <Button variant="primary" size="sm" onClick={updater.openDialog}>{isReady ? 'Cài đặt' : 'Cập nhật'}</Button>
      </div>
      <div className="hidden md:flex md:justify-center navfull:hidden">
        <Button variant="primary" size="sm" onClick={updater.openDialog} title={title} aria-label={title}>
          <Download aria-hidden className="size-4" />
        </Button>
      </div>
    </>
  );
}

export function Sidebar({ version }: { version: string | null }) {
  return (
    <nav aria-label="Điều hướng chính" className="flex w-full flex-col gap-7 border-b border-line bg-surface px-3.5 py-5 md:sticky md:top-0 md:h-screen md:w-[72px] md:shrink-0 md:border-r md:border-b-0 md:px-2.5 navfull:w-56 navfull:px-3.5">
      <div className="flex items-center gap-2.5 px-2 md:justify-center md:px-0 navfull:justify-start navfull:px-2">
        <svg width="32" height="32" viewBox="0 0 32 32" aria-hidden className="shrink-0">
          <rect x="1" y="1" width="30" height="30" rx="8" className="fill-accent" />
          <path d="M9 11h14M9 16h10M9 21h6" className="stroke-accent-ink" strokeWidth="2.4" strokeLinecap="round" />
        </svg>
        <div className={cn('flex flex-col', HIDE_WHEN_COMPACT)}>
          <span className="text-base font-bold">Auto-Form</span>
          <span className="text-xs text-muted">Trợ lý khảo sát</span>
        </div>
      </div>
      <div data-tour="nav" className="flex flex-col gap-1">
        {MAIN_ITEMS.map((item) => <NavItemLink key={item.to} item={item} />)}
      </div>
      <div className="flex flex-col gap-1">
        <div data-tour="help"><NavItemLink item={{ to: '/help', label: 'Hướng dẫn', Icon: HelpCircle }} /></div>
        <NavItemLink item={{ to: '/settings', label: 'Cài đặt', Icon: Settings }} />
      </div>
      <div className="mt-auto flex flex-col gap-3">
        <UpdateNotice />
        {version && (
          <span title={`Phiên bản ${version}`} className="px-2 text-xs text-muted md:px-0 md:text-center navfull:px-2 navfull:text-left">
            <span className={HIDE_WHEN_COMPACT}>Phiên bản </span>
            <span aria-hidden className="hidden md:inline navfull:hidden">v</span>
            {version}
          </span>
        )}
      </div>
    </nav>
  );
}
