'use client';

import { UnreadNotifications } from '@/features/notifications/components/UnreadNotifications';

import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import {
  ArrowUpRight,
  ClipboardList,
  FileText,
  House,
  LifeBuoy,
  LayoutDashboard,
  MapPinned,
  Menu,
  NotebookTabs,
  ShieldCheck,
  Star,
  UserRound,
  X,
} from 'lucide-react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';

import { useDrawerFocus } from '@/components/navigation/useDrawerFocus';
import { PageEntrance } from '@/components/shared/PageEntrance';
import { LogoutButton } from '@/features/auth/components/LogoutButton';
import { Brand } from '@/components/shared/Brand';
import { DemoDataNotice } from '@/features/dashboard/components/DemoDataNotice';
import { useDashboardDemo } from '@/features/dashboard/context/DashboardDemoContext';

const accountLinkedPrefixes = [
  '/dashboard/homepassport',
  '/dashboard/warranties',
  '/dashboard/claims',
  '/dashboard/documents',
  '/dashboard/support',
  '/dashboard/reviews',
  '/dashboard/notifications',
  '/dashboard/simulated-payments',
] as const;

const dashboardLinks = [
  { label: 'Overview', href: '/dashboard', icon: LayoutDashboard },
  { label: 'Profile', href: '/dashboard/profile', icon: UserRound },
  { label: 'Addresses', href: '/dashboard/addresses', icon: MapPinned },
  { label: 'Service activity', href: '/dashboard/activity', icon: ClipboardList },
  { label: 'HomePassport', href: '/dashboard/homepassport', icon: House },
  { label: 'Warranties', href: '/dashboard/warranties', icon: ShieldCheck },
  { label: 'Claims', href: '/dashboard/claims', icon: NotebookTabs },
  { label: 'Documents', href: '/dashboard/documents', icon: FileText },
  { label: 'My reviews', href: '/dashboard/reviews', icon: Star },
  { label: 'Simulated payments', href: '/dashboard/simulated-payments', icon: ClipboardList },
  { label: 'Notifications', href: '/dashboard/notifications', icon: ClipboardList },
  { label: 'Support', href: '/dashboard/support', icon: LifeBuoy },
] as const;

const customerLinks = [
  { label: 'Overview', href: '/dashboard', icon: LayoutDashboard },
  { label: 'My bookings', href: '/bookings', icon: ClipboardList },
  { label: 'HomePassport', href: '/dashboard/homepassport', icon: House },
  { label: 'Service history', href: '/dashboard/history', icon: FileText },
  { label: 'Warranties', href: '/dashboard/warranties', icon: ShieldCheck },
  { label: 'Claims', href: '/dashboard/claims', icon: NotebookTabs },
  { label: 'Documents', href: '/dashboard/documents', icon: FileText },
  { label: 'Account settings', href: '/dashboard/account', icon: UserRound },
  { label: 'Help & support', href: '/dashboard/support', icon: LifeBuoy },
] as const;

type DashboardShellProps = {
  children: ReactNode;
};

type DashboardNavigationProps = {
  pathname: string;
  onNavigate?: () => void;
  id?: string;
  label: string;
  customer?: boolean;
};

function DashboardNavigation({
  pathname,
  onNavigate,
  id,
  label,
  customer = false,
}: DashboardNavigationProps) {
  return (
    <nav id={id} aria-label={label}>
      <ul className="grid gap-1.5">
        {(customer ? customerLinks : dashboardLinks).map(
          ({ label: itemLabel, href, icon: Icon }) => {
            const active = pathname === href;

            return (
              <li key={href}>
                <Link
                  href={href}
                  aria-current={active ? 'page' : undefined}
                  onClick={onNavigate}
                  className={`group flex min-h-11 items-center gap-3 rounded-xl px-3.5 text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-midnight motion-reduce:transition-none ${active ? 'bg-midnight text-white shadow-sm' : 'text-midnight/65 hover:bg-midnight/[0.05] hover:text-midnight'}`}
                >
                  <Icon
                    aria-hidden="true"
                    size={18}
                    strokeWidth={1.8}
                    className={active ? 'text-lime' : 'text-muted group-hover:text-midnight'}
                  />
                  {itemLabel}
                  {active ? (
                    <span aria-hidden="true" className="ml-auto size-1.5 rounded-full bg-lime" />
                  ) : null}
                </Link>
              </li>
            );
          },
        )}
      </ul>
    </nav>
  );
}

export function DashboardShell({ children }: DashboardShellProps) {
  const { profile } = useDashboardDemo();
  return <DashboardFrame displayName={profile.fullName}>{children}</DashboardFrame>;
}

export function DashboardFrame({
  children,
  displayName = 'Your account',
  customer = false,
}: DashboardShellProps & { displayName?: string; customer?: boolean }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const panelRef = useRef<HTMLElement>(null);
  useDrawerFocus(mobileOpen, panelRef, triggerRef);
  const pathname = usePathname();
  const reducedMotion = useReducedMotion();

  useEffect(() => {
    if (!mobileOpen) return;

    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setMobileOpen(false);
        triggerRef.current?.focus();
      }
    };

    const desktop = window.matchMedia('(min-width: 1024px)');
    const closeForDesktop = () => {
      if (desktop.matches) setMobileOpen(false);
    };
    desktop.addEventListener('change', closeForDesktop);
    window.addEventListener('keydown', closeOnEscape);
    return () => {
      window.removeEventListener('keydown', closeOnEscape);
      desktop.removeEventListener('change', closeForDesktop);
    };
  }, [mobileOpen]);

  const closeMobileNavigation = () => setMobileOpen(false);

  const accountLinked =
    customer ||
    accountLinkedPrefixes.some(
      (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`),
    );

  return (
    <div
      className={`workspace min-h-screen bg-paper text-midnight ${customer ? 'public-home customer-dashboard' : ''}`}
    >
      <a href="#dashboard-main" className="skip-link">
        Skip to dashboard content
      </a>
      <div
        inert={mobileOpen}
        className="min-h-screen lg:grid lg:grid-cols-[250px_minmax(0,1fr)] xl:grid-cols-[270px_minmax(0,1fr)]"
      >
        <aside className="sticky top-0 hidden h-dvh overflow-y-auto flex-col border-r border-midnight/10 bg-white px-4 py-6 lg:flex xl:px-5">
          <div className="px-2">
            <Brand />
            <p className="mt-4 text-[0.65rem] font-semibold uppercase tracking-[0.15em] text-muted">
              Customer workspace
            </p>
          </div>
          <div className="mt-7">
            <DashboardNavigation
              customer={customer}
              pathname={pathname}
              label="Customer dashboard"
            />
            {customer && (
              <div className="mt-5">
                <LogoutButton />
              </div>
            )}
          </div>
          <div className="mt-auto rounded-2xl border border-midnight/10 bg-[#f8faf7] p-4">
            {accountLinked ? (
              <>
                <p className="text-[0.65rem] font-semibold uppercase tracking-[0.12em] text-muted">
                  Account-linked
                </p>
                <p className="mt-2 text-sm font-semibold text-midnight">
                  Records from your FixNear account
                </p>
                <p className="mt-1 text-xs leading-5 text-muted">
                  {customer
                    ? 'Your records are private to your authenticated customer account.'
                    : 'HomePassport, warranties, claims and documents use your session. Profile, addresses and activity examples remain session-only.'}
                </p>
              </>
            ) : (
              <>
                <p className="text-[0.65rem] font-semibold uppercase tracking-[0.12em] text-muted">
                  Demo profile
                </p>
                <p className="mt-2 truncate text-sm font-semibold text-midnight">{displayName}</p>
                <p className="mt-1 text-xs leading-5 text-muted">Session-only sample details</p>
              </>
            )}
            <Link
              href="/"
              className="mt-3 inline-flex min-h-10 items-center gap-1.5 rounded-lg text-xs font-semibold text-midnight/70 underline decoration-midnight/20 underline-offset-4 hover:text-midnight focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-midnight"
            >
              Back to FixNear <ArrowUpRight aria-hidden="true" size={14} />
            </Link>
          </div>
        </aside>

        <div className="min-w-0">
          <header className="sticky top-0 z-30 flex min-h-[68px] items-center justify-between gap-3 border-b border-midnight/8 bg-white px-4 sm:px-6 lg:hidden">
            <Brand />
            <button
              ref={triggerRef}
              type="button"
              aria-label={mobileOpen ? 'Close dashboard navigation' : 'Open dashboard navigation'}
              aria-expanded={mobileOpen}
              aria-controls={mobileOpen ? 'dashboard-mobile-navigation' : undefined}
              onClick={() => setMobileOpen((open) => !open)}
              className="grid size-11 shrink-0 place-items-center rounded-xl border border-midnight/12 text-midnight transition-colors hover:bg-[#f4f6f8] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-midnight motion-reduce:transition-none"
            >
              {mobileOpen ? (
                <X aria-hidden="true" size={19} />
              ) : (
                <Menu aria-hidden="true" size={19} />
              )}
            </button>
          </header>

          <header className="hidden min-h-[76px] items-center justify-between border-b border-midnight/8 bg-white px-8 lg:flex xl:px-10">
            <div>
              <p className="text-xs font-semibold uppercase tracking-[0.14em] text-muted">
                Customer workspace
              </p>
              <p className="mt-1 text-sm font-semibold text-midnight">
                A clearer view of home care
              </p>
            </div>
            <div className="flex items-center gap-4">
              {accountLinked ? (
                <span className="inline-flex items-center gap-2 rounded-full border border-midnight/10 bg-[#f8faf7] px-3 py-2 text-xs font-medium text-midnight/65">
                  <span aria-hidden="true" className="size-2 rounded-full bg-lime" />
                  Account session
                </span>
              ) : (
                <span className="inline-flex items-center gap-2 rounded-full border border-midnight/10 bg-[#f8faf7] px-3 py-2 text-xs font-medium text-midnight/65">
                  <span aria-hidden="true" className="size-2 rounded-full bg-lime" />
                  Local demo
                </span>
              )}
              <Link
                href="/services"
                className="inline-flex min-h-11 items-center gap-2 rounded-xl px-3 text-sm font-semibold text-midnight/70 transition-colors hover:bg-midnight/[0.05] hover:text-midnight focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-midnight motion-reduce:transition-none"
              >
                Explore services <ArrowUpRight aria-hidden="true" size={16} />
              </Link>
            </div>
          </header>

          <main
            id="dashboard-main"
            tabIndex={-1}
            className="mx-auto w-full max-w-[1540px] px-4 py-6 outline-none sm:px-6 sm:py-8 lg:px-8 lg:py-10 xl:px-10"
          >
            {accountLinked ? null : <DemoDataNotice />}
            {customer && <UnreadNotifications href="/dashboard/notifications" />}
            <PageEntrance>{children}</PageEntrance>
          </main>

          <footer className="border-t border-midnight/8 bg-white px-4 py-5 text-center text-xs leading-5 text-muted sm:px-6 lg:px-8">
            {customer
              ? 'FixNear — Home repairs. Without the guesswork. Your private customer workspace.'
              : accountLinked
                ? 'HomePassport, warranties, claims and documents are connected to your FixNear account. Other dashboard sections remain session-only samples.'
                : 'FixNear demo workspace · Profile, addresses and activity examples are not connected to an account.'}
          </footer>
        </div>
      </div>

      <AnimatePresence initial={false}>
        {mobileOpen ? (
          <motion.div
            key="dashboard-mobile-drawer"
            initial={reducedMotion ? false : { opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: reducedMotion ? 0 : 0.18 }}
            className="fixed inset-0 z-50 lg:hidden"
          >
            <button
              type="button"
              aria-label="Close dashboard navigation"
              onClick={closeMobileNavigation}
              className="absolute inset-0 cursor-default bg-midnight/40"
            />
            <motion.aside
              ref={panelRef}
              role="dialog"
              aria-modal="true"
              aria-label="Customer navigation menu"
              initial={reducedMotion ? false : { x: -20, opacity: 0 }}
              animate={{ x: 0, opacity: 1 }}
              exit={{ x: -20, opacity: 0 }}
              transition={{ duration: reducedMotion ? 0 : 0.2, ease: 'easeOut' }}
              className="relative z-10 flex h-dvh overflow-y-auto w-[min(19rem,calc(100vw-2.5rem))] flex-col border-r border-midnight/10 bg-white p-4 shadow-2xl sm:p-5"
            >
              <div className="flex items-center justify-between gap-3 border-b border-midnight/8 pb-4">
                <div>
                  <p className="text-[0.65rem] font-semibold uppercase tracking-[0.15em] text-muted">
                    Customer workspace
                  </p>
                  <p className="mt-1 text-sm font-semibold text-midnight">{displayName}</p>
                </div>
                <button
                  type="button"
                  aria-label="Close dashboard navigation"
                  onClick={closeMobileNavigation}
                  className="grid size-10 shrink-0 place-items-center rounded-xl border border-midnight/12 text-midnight focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-midnight"
                >
                  <X aria-hidden="true" size={18} />
                </button>
              </div>
              <div className="mt-5 min-h-0 overflow-y-auto">
                <DashboardNavigation
                  customer={customer}
                  id="dashboard-mobile-navigation"
                  label="Customer dashboard mobile"
                  pathname={pathname}
                  onNavigate={closeMobileNavigation}
                />
                {customer && (
                  <div className="mt-5">
                    <LogoutButton />
                  </div>
                )}
              </div>
              <div className="mt-auto border-t border-midnight/8 pt-4">
                <Link
                  href="/"
                  onClick={closeMobileNavigation}
                  className="inline-flex min-h-11 items-center gap-2 rounded-lg px-2 text-sm font-semibold text-midnight/70 focus-visible:outline-2 focus-visible:outline-midnight"
                >
                  Back to FixNear <ArrowUpRight aria-hidden="true" size={15} />
                </Link>
              </div>
            </motion.aside>
          </motion.div>
        ) : null}
      </AnimatePresence>
    </div>
  );
}
