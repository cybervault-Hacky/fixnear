'use client';

import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { usePathname, useRouter } from 'next/navigation';
import Link from 'next/link';
import { Brand } from '@/components/shared/Brand';
import { DashboardFrame, DashboardShell } from '@/features/dashboard/components/DashboardShell';
import { DashboardDemoProvider } from '@/features/dashboard/context/DashboardDemoContext';
import { getCustomerDashboard, type CustomerDashboard } from '@/lib/api/customer-dashboard';
import { FixNearApiError } from '@/lib/api/client';

const CustomerContext = createContext<CustomerDashboard | null>(null);
export function useCustomerDashboard() {
  const data = useContext(CustomerContext);
  if (!data) throw new Error('Customer dashboard requires an authorized workspace.');
  return data;
}

export function CustomerWorkspace({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  // Preserve unrelated legacy examples without linking them from the actual product.
  const legacy = [
    '/dashboard/profile',
    '/dashboard/addresses',
    '/dashboard/activity',
    '/dashboard/simulated-payments',
  ].includes(pathname);
  const [visitedLegacy, setVisitedLegacy] = useState(legacy);
  useEffect(() => {
    if (legacy) setVisitedLegacy(true);
  }, [legacy]);
  return (
    <>
      {visitedLegacy && (
        <DashboardDemoProvider>
          {legacy ? <DashboardShell>{children}</DashboardShell> : null}
        </DashboardDemoProvider>
      )}
      {!legacy && <AuthorizedWorkspace>{children}</AuthorizedWorkspace>}
    </>
  );
}

function AuthorizedWorkspace({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [data, setData] = useState<CustomerDashboard | null>(null);
  const [state, setState] = useState<'loading' | 'ready' | 'error' | 'forbidden'>('loading');
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setData(null);
    setState('loading');
    void getCustomerDashboard(controller.signal)
      .then((result) => {
        if (controller.signal.aborted) return;
        setData(result);
        setState('ready');
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        setData(null);
        if (error instanceof FixNearApiError && error.status === 401) {
          router.replace(`/login?next=${encodeURIComponent(pathname)}`);
          return;
        }
        setState(error instanceof FixNearApiError && error.status === 403 ? 'forbidden' : 'error');
      });
    return () => controller.abort();
  }, [pathname, attempt, router]);
  useEffect(() => {
    const refresh = () => {
      if (document.visibilityState === 'visible') setAttempt((value) => value + 1);
    };
    window.addEventListener('focus', refresh);
    return () => window.removeEventListener('focus', refresh);
  }, []);
  if (state !== 'ready' || !data)
    return (
      <div className="public-home min-h-screen p-5 sm:p-10">
        <Brand />
        <main
          id="dashboard-main"
          className="mx-auto mt-12 max-w-xl rounded-3xl border border-midnight/10 bg-white p-6 sm:p-10"
          aria-busy={state === 'loading'}
        >
          <h1 className="text-2xl font-semibold text-midnight">
            {state === 'forbidden'
              ? 'Customer access required'
              : state === 'error'
                ? 'Your dashboard could not be loaded'
                : 'Opening your customer home…'}
          </h1>
          {state === 'loading' ? (
            <>
              <p role="status" className="mt-4 text-muted">
                Checking your account and loading your records securely.
              </p>
              <div aria-hidden="true" className="mt-6 grid gap-3">
                <div className="h-16 rounded-xl bg-[#EEF0FF]" />
                <div className="h-24 rounded-xl bg-[#F8FAFC]" />
              </div>
            </>
          ) : (
            <>
              <p role="alert" className="mt-4 leading-7 text-muted">
                {state === 'forbidden'
                  ? 'This workspace requires an active customer-only account. No customer records are displayed.'
                  : 'We could not retrieve your records. No sample data has been substituted. Please retry.'}
              </p>
              <button
                type="button"
                onClick={() => setAttempt((value) => value + 1)}
                className="mt-5 min-h-11 rounded-xl bg-midnight px-5 text-sm font-semibold text-white"
              >
                Retry dashboard
              </button>
              <Link
                href="/login"
                className="ml-4 inline-flex min-h-11 items-center text-sm font-semibold underline"
              >
                Account access
              </Link>
            </>
          )}
        </main>
      </div>
    );
  return (
    <CustomerContext.Provider value={data}>
      <DashboardFrame customer displayName={data.profile.display_name ?? 'Your account'}>
        {children}
      </DashboardFrame>
    </CustomerContext.Provider>
  );
}
