'use client';

import { UnreadNotifications } from '@/features/notifications/components/UnreadNotifications';

import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { Menu, X } from 'lucide-react';
import { LogoutButton } from '@/features/auth/components/LogoutButton';
import { Brand } from '@/components/shared/Brand';
import { useDrawerFocus } from '@/components/navigation/useDrawerFocus';
import { TechnicianDemoProvider } from '@/features/technician/context/TechnicianDemoContext';
import { TechnicianDashboardShell } from './TechnicianDashboardShell';
import { FixNearApiError } from '@/lib/api/client';
import {
  getTechnicianDashboard,
  technicianWeekdays,
  type TechnicianDashboard,
} from '@/lib/api/technician-dashboard';
import { DashboardCard } from '@/features/dashboard/components/DashboardCard';

const links = [
  ['Overview', '/technician'],
  ['Edit professional account', '/technician/manage'],
  ['My profile', '/technician#profile'],
  ['My skills', '/technician#skills'],
  ['Service areas', '/technician#coverage'],
  ['Availability', '/technician#availability'],
  ['Online / offline', '/technician/presence'],
  ['Account & help', '/technician#help'],
] as const;
const statuses = {
  not_submitted: 'Not submitted',
  pending_review: 'Pending review',
  approved: 'Approved',
  rejected: 'Rejected',
};
const requirements: Record<string, string> = {
  display_name: 'Add your professional name',
  professional_description: 'Write a description of at least 30 characters',
  years_experience: 'Add your years of experience',
  skills: 'Select an active service skill',
  coverage_areas: 'Add a service area',
};

export function TechnicianProWorkspace({ children }: { children: ReactNode }) {
  const path = usePathname();
  const legacy =
    ![
      '/technician',
      '/technician/manage',
      '/technician/presence',
      '/technician/notifications',
      '/technician/reviews',
    ].includes(path) && !path.startsWith('/technician/bookings');
  const [visited, setVisited] = useState(legacy);
  useEffect(() => {
    if (legacy) setVisited(true);
  }, [legacy]);
  return (
    <>
      {visited && (
        <TechnicianDemoProvider>
          {legacy ? <TechnicianDashboardShell>{children}</TechnicianDashboardShell> : null}
        </TechnicianDemoProvider>
      )}
      {!legacy && <ProFrame>{children}</ProFrame>}
    </>
  );
}
function ProFrame({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLElement>(null);
  const path = usePathname();
  useDrawerFocus(open, panel, trigger);
  useEffect(() => {
    setOpen(false);
  }, [path]);
  useEffect(() => {
    const close = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false);
    };
    window.addEventListener('keydown', close);
    return () => window.removeEventListener('keydown', close);
  }, []);
  const nav = (
    <nav aria-label="FixNear Pro">
      <ul className="grid gap-2">
        {links.map(([label, href]) => (
          <li key={href}>
            <Link
              onClick={() => setOpen(false)}
              href={href}
              className="flex min-h-12 items-center rounded-xl px-3 text-base font-semibold text-midnight hover:bg-[#EEF0FF] focus-visible:outline-2 focus-visible:outline-indigo-600"
              aria-current={path === href ? 'page' : undefined}
            >
              {label}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
  return (
    <div className="public-home min-h-screen bg-[#F8FAFC] text-midnight">
      <a href="#pro-main" className="sr-only focus:not-sr-only focus:block focus:p-4">
        Skip to content
      </a>
      <header className="flex min-h-20 items-center justify-between gap-4 border-b border-midnight/10 bg-white px-5 sm:px-8">
        <Brand />
        <span className="font-semibold">FixNear Pro</span>
        <button
          ref={trigger}
          onClick={() => setOpen(true)}
          aria-label="Open Pro navigation"
          aria-expanded={open}
          className="grid size-12 place-items-center rounded-xl border border-midnight/20 lg:hidden"
        >
          <Menu aria-hidden="true" />
        </button>
      </header>
      <div className="mx-auto flex max-w-[1600px]">
        <aside className="hidden w-64 shrink-0 border-r border-midnight/10 bg-white p-5 lg:block">
          {nav}
          <div className="mt-5">
            <LogoutButton />
          </div>
        </aside>
        <main id="pro-main" className="min-w-0 flex-1 space-y-6 p-4 pb-12 sm:p-8">
          <UnreadNotifications href="/technician/notifications" />
          {children}
        </main>
      </div>
      {open && (
        <div className="fixed inset-0 z-50 bg-midnight/40" onClick={() => setOpen(false)}>
          <aside
            ref={panel}
            role="dialog"
            aria-modal="true"
            aria-label="Pro navigation menu"
            onClick={(e) => e.stopPropagation()}
            className="h-dvh w-[min(20rem,calc(100vw-2rem))] overflow-y-auto bg-white p-4"
          >
            <div className="mb-6 flex items-center justify-between">
              <p className="font-semibold">FixNear Pro</p>
              <button
                onClick={() => setOpen(false)}
                aria-label="Close Pro navigation"
                className="grid size-12 place-items-center rounded-xl border border-midnight/20"
              >
                <X aria-hidden="true" />
              </button>
            </div>
            {nav}
            <div className="mt-5">
              <LogoutButton />
            </div>
          </aside>
        </div>
      )}
    </div>
  );
}
export function TechnicianProOverview() {
  const router = useRouter();
  const [data, setData] = useState<TechnicianDashboard | null>(null);
  const [state, setState] = useState('loading');
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setData(null);
    setState('loading');
    void getTechnicianDashboard(controller.signal)
      .then((result) => {
        if (!controller.signal.aborted) {
          setData(result);
          setState('ready');
        }
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        if (error instanceof FixNearApiError && error.status === 401) {
          router.replace('/login?next=%2Ftechnician');
          return;
        }
        setState(error instanceof FixNearApiError && error.status === 403 ? 'forbidden' : 'error');
      });
    return () => controller.abort();
  }, [attempt, router]);
  useEffect(() => {
    const refresh = () => setAttempt((x) => x + 1);
    window.addEventListener('focus', refresh);
    return () => window.removeEventListener('focus', refresh);
  }, []);
  if (!data)
    return (
      <section
        className="mx-auto max-w-xl rounded-3xl border border-midnight/10 bg-white p-6 sm:p-10"
        aria-busy={state === 'loading'}
      >
        <h1 className="text-2xl font-semibold">
          {state === 'loading'
            ? 'Opening FixNear Pro…'
            : state === 'forbidden'
              ? 'Technician access required'
              : 'Your workspace could not be loaded'}
        </h1>
        <p role={state === 'loading' ? 'status' : 'alert'} className="mt-4 leading-7 text-muted">
          {state === 'loading'
            ? 'Checking your account and loading your professional records.'
            : 'No technician records are displayed. Sign in with an active technician account, or retry if the service is unavailable.'}
        </p>
        {state !== 'loading' && (
          <>
            <button
              className="mt-5 min-h-12 rounded-xl bg-midnight px-5 font-semibold text-white"
              onClick={() => setAttempt((x) => x + 1)}
            >
              Retry workspace
            </button>
            <Link className="ml-4 inline-flex min-h-12 items-center underline" href="/login">
              Account access
            </Link>
          </>
        )}
      </section>
    );
  return (
    <>
      <section className="rounded-3xl bg-[#101B35] p-6 text-white sm:p-9">
        <p className="text-sm font-semibold text-indigo-200">
          FixNear Pro · Your work. Your business. Your growth.
        </p>
        <h1 className="mt-4 break-words text-3xl font-semibold sm:text-4xl">
          {data.display_name ? `Welcome, ${data.display_name}.` : 'Welcome to FixNear Pro.'}
        </h1>
        <p className="mt-4 text-lg">Verification: {statuses[data.verification_status]}</p>
        <Link
          href="/technician/manage"
          className="mt-6 inline-flex min-h-12 items-center rounded-xl bg-white px-5 font-semibold text-midnight"
        >
          Manage professional account
        </Link>
      </section>
      <DashboardCard title="Your next step">
        <p className="leading-7">
          {data.verification_status === 'approved'
            ? 'Your verification is approved. Changes to your professional profile, skills or coverage require review again.'
            : data.verification_status === 'pending_review'
              ? 'Your submission is waiting for an authorized review. You cannot approve it yourself.'
              : data.verification_status === 'rejected'
                ? 'Your submission was rejected. Review the private feedback in account management, update the required information and submit again.'
                : 'Complete the required information, then submit for review in account management.'}
        </p>
        <p className="mt-3 font-semibold">
          {data.missing_requirements.length
            ? 'Required information is incomplete'
            : 'Required profile information is complete'}
        </p>
        <ul className="mt-3 list-inside list-disc space-y-2">
          {data.missing_requirements.map((item) => (
            <li key={item}>{requirements[item] ?? 'Review required account information'}</li>
          ))}
        </ul>
        <p className="mt-4 text-sm leading-6 text-muted">
          Profile completeness is not verification approval. Only approved technicians can access
          existing operational booking tools.
        </p>
      </DashboardCard>
      <div className="grid items-start gap-6 xl:grid-cols-2">
        <div id="profile" className="scroll-mt-5">
          <DashboardCard title="My profile">
            <p className="break-words font-semibold">
              {data.display_name || 'Professional name not added'}
            </p>
            <p className="mt-3 whitespace-pre-wrap break-words leading-7">
              {data.professional_description || 'No professional description added.'}
            </p>
            <p className="mt-4">
              {data.years_experience === null
                ? 'Experience not added'
                : `Self-reported experience: ${data.years_experience} years`}
            </p>
            <p className="mt-3 text-sm leading-6 text-muted">
              Photo, languages and contact-verification details are not provided by this profile
              API.
            </p>
          </DashboardCard>
        </div>
        <div id="skills" className="scroll-mt-5">
          <DashboardCard title="My skills">
            <p className="mb-4 text-sm leading-6 text-muted">
              Skills are self-reported service selections, not verified credentials.
            </p>
            {data.skills.length ? (
              <ul className="space-y-4">
                {data.skills.map((skill) => (
                  <li key={skill.service_id} className="rounded-xl bg-[#EEF0FF] p-4">
                    <p className="font-semibold">{skill.title}</p>
                    <p className="mt-1">Category: {skill.category_title}</p>
                    <p className="mt-1">
                      {skill.is_active ? 'Active service' : 'Service no longer active'}
                    </p>
                    {skill.years_experience !== null && (
                      <p className="mt-1">
                        Experience: {skill.years_experience} years (self-reported)
                      </p>
                    )}
                  </li>
                ))}
              </ul>
            ) : (
              <p>No service skills selected.</p>
            )}
          </DashboardCard>
        </div>
        <div id="coverage" className="scroll-mt-5">
          <DashboardCard title="Service areas">
            <p className="mb-4 text-sm leading-6 text-muted">
              Your saved coverage preferences are not a promise of service availability.
            </p>
            {data.coverage.length ? (
              <ul className="space-y-4">
                {data.coverage.map((area, index) => (
                  <li key={index} className="rounded-xl border border-midnight/10 p-4">
                    <p className="break-words font-semibold">{area.area_name}</p>
                    <p className="mt-1 break-words">
                      {area.city}, {area.state}
                    </p>
                    <p className="mt-1">
                      {area.is_active
                        ? 'Active coverage preference'
                        : 'Inactive coverage preference'}
                    </p>
                  </li>
                ))}
              </ul>
            ) : (
              <p>No service areas saved.</p>
            )}
          </DashboardCard>
        </div>
        <div id="availability" className="scroll-mt-5">
          <DashboardCard title="Availability preferences">
            <p className="leading-7">
              {data.schedule_saved
                ? `Saved weekly preferences · ${data.availability.timezone_name}`
                : 'No weekly schedule saved.'}
            </p>
            {data.schedule_saved && (
              <ul className="mt-4 space-y-3">
                {technicianWeekdays.map((day) => {
                  const value = data.availability.weekly_schedule[day];
                  return (
                    <li
                      key={day}
                      className="flex flex-wrap justify-between gap-2 border-b border-midnight/10 py-2"
                    >
                      <span className="capitalize">{day}</span>
                      <span>
                        {value.available
                          ? `${value.start?.slice(0, 5)}–${value.end?.slice(0, 5)}`
                          : 'Not scheduled'}
                      </span>
                    </li>
                  );
                })}
              </ul>
            )}
            <p className="mt-4 text-sm leading-6 text-muted">
              These are weekly preferences, not live appointment availability. Online/offline status
              is not supported. Change your schedule in account management.
            </p>
          </DashboardCard>
        </div>
      </div>
      <DashboardCard title="Assigned work">
        {data.verification_status === 'approved' ? (
          <Link
            className="inline-flex min-h-12 items-center font-semibold underline"
            href="/technician/bookings"
          >
            Open assigned bookings
          </Link>
        ) : (
          <p className="leading-7">
            Assigned-booking tools require approved verification. No job requests, job counts or
            customer details are shown here.
          </p>
        )}
        <p className="mt-3 text-sm leading-6 text-muted">
          Existing assignment and privacy rules apply. This home does not offer live tracking,
          earnings, payouts or performance estimates.
        </p>
      </DashboardCard>
      <div id="help" className="scroll-mt-5">
        <DashboardCard title="Account & help">
          <p className="leading-7">
            Edit your profile, services, coverage and weekly preferences in account management.
            Changes to reviewed professional information reset verification. No identity-document
            upload is available here.
          </p>
          <Link
            href="/technician/manage"
            className="mt-3 flex min-h-12 items-center font-semibold underline"
          >
            Open account management
          </Link>
          <Link
            href="/forgot-password"
            className="flex min-h-12 items-center font-semibold underline"
          >
            Reset account password
          </Link>
          <p className="mt-3 leading-7">
            A technician support-ticket channel is not currently provided. No unsupported contact
            details or pretend chat are shown.
          </p>
        </DashboardCard>
      </div>
    </>
  );
}
