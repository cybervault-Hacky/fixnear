'use client';

import { UnreadNotifications } from '@/features/notifications/components/UnreadNotifications';

import type { PropsWithChildren, ReactNode } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import {
  ClipboardList,
  House,
  LayoutDashboard,
  LifeBuoy,
  Menu,
  ScrollText,
  Star,
  Store,
  Users,
  Wrench,
  X,
} from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import { PageEntrance } from '@/components/shared/PageEntrance';
import { EmptyState, ErrorState, LoadingState } from '@/components/ui/Feedback';

import { Brand } from '@/components/shared/Brand';
import { Container } from '@/components/layout/Container';

const NAV_SECTIONS: { label: string; href: string; icon: typeof LayoutDashboard }[] = [
  { label: 'Overview', href: '/admin', icon: LayoutDashboard },
  {
    label: 'Technician job management',
    href: '/admin/technician-job-management',
    icon: ClipboardList,
  },
  { label: 'Marketplace operations', href: '/admin/operations', icon: ClipboardList },
  { label: 'Bookings', href: '/admin/bookings', icon: ClipboardList },
  { label: 'Invoices', href: '/admin/invoices', icon: ClipboardList },
  { label: 'Pricing rules', href: '/admin/pricing', icon: ClipboardList },
  { label: 'Customers', href: '/admin/customers', icon: Users },
  { label: 'Technicians', href: '/admin/technicians', icon: Wrench },
  { label: 'Service Catalog', href: '/admin/service-catalog', icon: Store },
  { label: 'Reviews', href: '/admin/reviews', icon: Star },
  { label: 'Communication safety', href: '/admin/communication-reports', icon: LifeBuoy },
  { label: 'Support', href: '/admin/support', icon: LifeBuoy },
  { label: 'HomePassport', href: '/admin/homepassport', icon: House },
  { label: 'Notifications', href: '/admin/notifications', icon: ClipboardList },
  { label: 'Notification deliveries', href: '/admin/notification-deliveries', icon: ClipboardList },
  { label: 'Audit Logs', href: '/admin/audit', icon: ScrollText },
];

function isActive(pathname: string, href: string) {
  return href === '/admin'
    ? pathname === '/admin'
    : pathname === href || pathname.startsWith(`${href}/`);
}

function Navigation({
  pathname,
  onNavigate,
  id,
  label,
}: {
  pathname: string;
  onNavigate?: () => void;
  id?: string;
  label: string;
}) {
  return (
    <nav id={id} aria-label={label}>
      <ul className="grid gap-1.5">
        {NAV_SECTIONS.map((item) => {
          const active = isActive(pathname, item.href);
          const Icon = item.icon;
          return (
            <li key={item.href}>
              <Link
                href={item.href}
                onClick={onNavigate}
                aria-current={active ? 'page' : undefined}
                className={`flex min-h-11 items-center gap-2.5 rounded-xl px-3 text-sm font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-midnight ${
                  active
                    ? 'bg-midnight text-white'
                    : 'text-midnight/75 hover:bg-midnight/6 hover:text-midnight'
                }`}
              >
                <Icon size={16} aria-hidden="true" />
                {item.label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

export function AdminShell({ children }: PropsWithChildren) {
  const pathname = usePathname();
  const [menuOpen, setMenuOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  const reduced = useReducedMotion();
  const section = NAV_SECTIONS.find((item) => isActive(pathname, item.href))?.label ?? 'Admin';
  useEffect(() => {
    if (!menuOpen) return;
    const close = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setMenuOpen(false);
        trigger.current?.focus();
      }
    };
    const desktop = window.matchMedia('(min-width: 1024px)');
    const resize = () => {
      if (desktop.matches) setMenuOpen(false);
    };
    window.addEventListener('keydown', close);
    desktop.addEventListener('change', resize);
    return () => {
      window.removeEventListener('keydown', close);
      desktop.removeEventListener('change', resize);
    };
  }, [menuOpen]);

  return (
    <div className="workspace min-h-screen bg-paper text-midnight">
      <a href="#admin-main" className="skip-link">
        Skip to admin content
      </a>
      <header className="sticky top-0 z-40 border-b border-midnight/8 bg-white">
        <Container className="flex min-h-[68px] flex-wrap items-center justify-between gap-3 py-3">
          <div className="flex items-center gap-3">
            <Brand />
            <span className="hidden rounded-full border border-midnight/12 bg-[#f4f6f8] px-3 py-1 text-[0.65rem] font-semibold uppercase tracking-wide text-midnight/60 sm:inline-flex">
              Admin · {section}
            </span>
          </div>
          <button
            ref={trigger}
            type="button"
            className="inline-flex min-h-11 min-w-11 items-center justify-center rounded-xl border border-midnight/15 text-midnight lg:hidden"
            aria-expanded={menuOpen}
            aria-controls="admin-mobile-nav"
            onClick={() => setMenuOpen((open) => !open)}
          >
            {menuOpen ? <X size={20} aria-hidden="true" /> : <Menu size={20} aria-hidden="true" />}
            <span className="sr-only">Toggle admin navigation</span>
          </button>
        </Container>
        <AnimatePresence initial={false}>
          {menuOpen ? (
            <motion.div
              initial={reduced ? false : { opacity: 0, y: -6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              transition={{ duration: reduced ? 0 : 0.2 }}
              id="admin-mobile-nav"
              className="max-h-[calc(100dvh-5rem)] overflow-y-auto border-t border-midnight/8 bg-white px-4 py-4 lg:hidden"
            >
              <Navigation
                pathname={pathname}
                label="Admin navigation"
                onNavigate={() => setMenuOpen(false)}
              />
              <Link
                href="/"
                className="mt-3 block rounded-xl px-3 py-2 text-xs font-semibold text-midnight/60 hover:text-midnight"
              >
                ← Back to FixNear
              </Link>
            </motion.div>
          ) : null}
        </AnimatePresence>
      </header>

      <Container className="grid gap-6 py-6 lg:grid-cols-[240px_minmax(0,1fr)] lg:py-8">
        <aside className="hidden lg:block">
          <div className="sticky top-24 max-h-[calc(100dvh-7rem)] overflow-y-auto rounded-2xl border border-midnight/10 bg-white p-4">
            <Navigation pathname={pathname} label="Admin navigation" />
            <Link
              href="/"
              className="mt-4 block rounded-xl px-3 py-2 text-xs font-semibold text-midnight/60 hover:text-midnight"
            >
              ← Back to FixNear
            </Link>
          </div>
        </aside>
        <main id="admin-main" tabIndex={-1} className="min-w-0 outline-none">
          <UnreadNotifications href="/admin/notifications" />
          <PageEntrance>{children}</PageEntrance>
        </main>
      </Container>
      <footer className="border-t border-midnight/8 bg-white px-4 py-5 text-center text-xs leading-5 text-muted">
        FixNear admin tools · all operations are restricted to the server-managed admin role and are
        recorded in the audit log.
      </footer>
    </div>
  );
}

export function AdminEmptyState({ title, hint }: { title: string; hint?: ReactNode }) {
  return <EmptyState title={title} description={hint} />;
}
export function AdminErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return <ErrorState message={message} onRetry={onRetry} />;
}
export function AdminLoadingState({ label = 'Loading…' }: { label?: string }) {
  return <LoadingState label={label} />;
}
