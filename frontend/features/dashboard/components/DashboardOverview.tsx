'use client';

import Link from 'next/link';
import { ArrowUpRight, CalendarDays, ClipboardList, House, ShieldCheck } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { useCustomerDashboard } from '@/features/dashboard/components/CustomerWorkspace';
import { customerActions, customerCopy as copy } from '@/features/dashboard/data/customer-copy';
import type { DashboardBooking } from '@/lib/api/customer-dashboard';
import type { ReactNode } from 'react';

const statusLabels: Record<DashboardBooking['status'], string> = {
  requested: 'Requested',
  assigned: 'Assigned',
  accepted: 'Technician accepted',
  preparing: 'Technician preparing',
  inspection_pending: 'Inspection pending',
  quote_pending: 'Quote pending',
  quote_rejected: 'Quote rejected',
  approved: 'Approved',
  in_progress: 'In progress',
  completed: 'Completed',
  cancelled: 'Cancelled',
};
export function RecordSection({
  title,
  children,
  href,
  action,
}: {
  title: string;
  children: ReactNode;
  href: string;
  action: string;
}) {
  return (
    <section aria-label={title} className="customer-record-section">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-xl font-semibold tracking-tight text-midnight">{title}</h2>
        <Link className="customer-text-link" href={href}>
          {action}
          <ArrowUpRight aria-hidden="true" size={15} />
        </Link>
      </div>
      <div className="mt-5">{children}</div>
    </section>
  );
}
function Empty({ children }: { children: ReactNode }) {
  return (
    <p className="rounded-2xl border border-dashed border-midnight/15 bg-[#F8FAFC] p-5 text-sm leading-7 text-muted">
      {children}
    </p>
  );
}
export function BookingPreview({
  title,
  bookings,
}: {
  title: string;
  bookings: DashboardBooking[];
}) {
  return (
    <RecordSection title={title} href="/bookings" action="All bookings">
      {bookings.length === 0 ? (
        <Empty>
          {copy.emptyBookings}{' '}
          <Link className="underline" href="/services">
            Explore services
          </Link>
        </Empty>
      ) : (
        <ul className="grid gap-3">
          {bookings.map((booking) => (
            <li key={booking.id} className="customer-record-row">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <h3 className="font-semibold text-midnight">{booking.service_title}</h3>
                  <p className="mt-1 text-xs text-muted">
                    Reference {booking.id.slice(0, 8).toUpperCase()} · shortened booking reference
                  </p>
                </div>
                <span className="rounded-full bg-[#EEF0FF] px-3 py-1 text-xs font-semibold text-[#3730A3]">
                  {statusLabels[booking.status]}
                </span>
              </div>
              <p className="mt-3 text-sm leading-6 text-muted">
                Requested: {booking.preferred_date}, {booking.preferred_start.slice(0, 5)}–
                {booking.preferred_end.slice(0, 5)} ({booking.timezone_name})
              </p>
              <p className="mt-1 text-sm text-muted">
                {booking.technician_assigned
                  ? 'Technician assigned — review acceptance in your booking.'
                  : 'No technician assigned yet.'}
              </p>
              {booking.completed_at && (
                <p className="mt-2 text-sm text-muted">
                  Completion recorded: {booking.completed_at.slice(0, 10)}
                </p>
              )}
              <Link className="customer-text-link mt-3" href={`/bookings/${booking.id}`}>
                {booking.status === 'quote_pending' ? 'Review booking status' : 'View booking'}
                <ArrowUpRight aria-hidden="true" size={15} />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </RecordSection>
  );
}
export function ServiceActivity() {
  const data = useCustomerDashboard();
  return (
    <RecordSection title={copy.history} href="/dashboard/homepassport" action="Open HomePassport">
      {data.history.length ? (
        <ul className="grid gap-3">
          {data.history.map((item) => (
            <li key={item.id} className="customer-record-row">
              <h3 className="font-semibold text-midnight">{item.service_category}</h3>
              <p className="mt-2 text-sm text-muted">
                {item.service_date} ·{' '}
                {item.source === 'fixnear_verified'
                  ? 'FixNear verified record'
                  : 'Customer-reported history'}
              </p>
              <Link
                className="customer-text-link mt-2"
                href={`/dashboard/homepassport/${item.appliance_id}`}
              >
                View service record
                <ArrowUpRight aria-hidden="true" size={15} />
              </Link>
            </li>
          ))}
        </ul>
      ) : (
        <Empty>{copy.emptyHistory}</Empty>
      )}
    </RecordSection>
  );
}
export function CustomerAccount() {
  const { profile } = useCustomerDashboard();
  return (
    <RecordSection title={copy.account} href="/dashboard/account" action="Account settings">
      <dl className="grid gap-4 text-sm">
        <div>
          <dt className="text-muted">Name</dt>
          <dd className="mt-1 font-semibold text-midnight">
            {profile.display_name ?? 'Not provided'}
          </dd>
        </div>
        <div>
          <dt className="text-muted">Verified email</dt>
          <dd className="mt-1 break-words text-midnight">
            {profile.verified_email ?? 'No verified email available'}
          </dd>
        </div>
      </dl>
    </RecordSection>
  );
}
export function DashboardOverview() {
  const data = useCustomerDashboard();
  const stats = [
    { label: 'Upcoming requests', value: data.counts.upcoming, icon: CalendarDays },
    { label: 'Active requests', value: data.counts.active, icon: ClipboardList },
    { label: 'Registered appliances', value: data.counts.appliances, icon: House },
    { label: 'Warranty records', value: data.counts.warranties, icon: ShieldCheck },
  ];
  return (
    <div className="space-y-6 sm:space-y-8">
      <section className="customer-home-hero">
        <p className="text-xs font-semibold uppercase tracking-[0.13em] text-indigo-200">
          {copy.eyebrow} · {data.as_of}
        </p>
        <h1 className="mt-4 text-3xl font-semibold tracking-[-0.04em] sm:text-4xl">
          {data.profile.display_name ? `Welcome, ${data.profile.display_name}.` : 'Welcome home.'}
        </h1>
        <p className="mt-3 max-w-xl text-base leading-7 text-white/80">{copy.description}</p>
        <div className="mt-6">
          <Button href="/services" variant="lime" size="medium">
            {copy.book}
            <ArrowUpRight aria-hidden="true" size={17} />
          </Button>
        </div>
      </section>
      <ul aria-label="Household overview" className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        {stats.map(({ label, value, icon: Icon }) => (
          <li key={label} className="rounded-2xl border border-midnight/10 bg-white p-4 sm:p-5">
            <Icon aria-hidden="true" size={20} className="text-[#4F46E5]" />
            <p className="mt-4 text-3xl font-semibold text-midnight">{value}</p>
            <p className="mt-2 text-sm leading-6 text-muted">{label}</p>
          </li>
        ))}
      </ul>
      <section aria-labelledby="quick-actions-title">
        <h2 id="quick-actions-title" className="text-xl font-semibold text-midnight">
          {copy.quickActions}
        </h2>
        <ul className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {customerActions.map((item) => (
            <li key={item.href}>
              <Link href={item.href} className="customer-action-card">
                <span className="flex items-start justify-between gap-3 font-semibold text-midnight">
                  {item.title}
                  <ArrowUpRight aria-hidden="true" size={17} className="shrink-0 text-[#4F46E5]" />
                </span>
                <span className="mt-2 block text-sm leading-6 text-muted">{item.description}</span>
              </Link>
            </li>
          ))}
        </ul>
      </section>
      <p className="text-sm leading-7 text-muted">
        {copy.requestNote} Showing up to three records in each preview; open the linked pages for
        more.
      </p>
      <div className="grid items-start gap-6 xl:grid-cols-2">
        <BookingPreview title={copy.upcoming} bookings={data.upcoming} />
        <BookingPreview title={copy.active} bookings={data.active} />
        <BookingPreview title={copy.completed} bookings={data.completed} />
        <ServiceActivity />
        <RecordSection title={copy.home} href="/dashboard/homepassport" action="Manage appliances">
          {data.appliances.length ? (
            <ul className="grid gap-3">
              {data.appliances.map((item) => (
                <li key={item.id} className="customer-record-row">
                  <h3 className="font-semibold text-midnight">{item.name}</h3>
                  <p className="mt-1 text-sm capitalize text-muted">
                    {item.category.replaceAll('_', ' ')}
                  </p>
                  <Link
                    className="customer-text-link mt-2"
                    href={`/dashboard/homepassport/${item.id}`}
                  >
                    View appliance
                    <ArrowUpRight aria-hidden="true" size={15} />
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <Empty>
              {copy.emptyHome}{' '}
              <Link className="underline" href="/dashboard/homepassport">
                Register an appliance
              </Link>
            </Empty>
          )}
        </RecordSection>
        <RecordSection title={copy.warranties} href="/dashboard/warranties" action="All warranties">
          {data.warranties.length ? (
            <ul className="grid gap-3">
              {data.warranties.map((item) => (
                <li key={item.id} className="customer-record-row">
                  <h3 className="font-semibold text-midnight">
                    {item.appliance_name ?? 'Recorded warranty'} · {item.provider}
                  </h3>
                  <p className="mt-2 text-sm capitalize text-muted">
                    {item.status.replaceAll('_', ' ')} · ends {item.end_date}
                  </p>
                  <Link
                    className="customer-text-link mt-2"
                    href={`/dashboard/warranties/${item.id}`}
                  >
                    Warranty details
                    <ArrowUpRight aria-hidden="true" size={15} />
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <Empty>{copy.emptyWarranties}</Empty>
          )}
        </RecordSection>
        <CustomerAccount />
      </div>
    </div>
  );
}
