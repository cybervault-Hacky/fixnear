'use client';

import Link from 'next/link';
import { useCallback, useEffect, useRef, useState } from 'react';
import { AdminShell } from '@/features/admin/components/AdminShell';
import { DashboardPageHeader } from '@/features/dashboard/components/DashboardPageHeader';
import { apiRequest } from '@/lib/api/client';
import { useRealtimeRefresh } from '@/features/notifications/useRealtimeRefresh';

type Queue = {
  matching_failures: { booking_id: string; state: string; expires_at: string }[];
  metrics: {
    matching_failures: number;
    accepted: number;
    declined: number;
    expired: number;
    pending: number;
    withdrawn: number;
    decision_count: number;
    acceptance_rate: number | null;
    rejection_rate: number | null;
    pending_reports: number;
    note: string;
  };
  reports: {
    id: string;
    booking_id: string;
    kind: string;
    reason_code: string;
    created_at: string;
  }[];
  invitations: {
    id: string;
    booking_id: string;
    state: string;
    expires_at: string;
    rejection_reason: string | null;
  }[];
};
export default function TechnicianJobManagement() {
  const [data, setData] = useState<Queue | null>(null);
  const [offset, setOffset] = useState(0);
  const [error, setError] = useState('');
  const generation = useRef(0);
  const load = useCallback(async () => {
    const current = ++generation.current;
    try {
      const result = await apiRequest<Queue>(
        `admin/technician-job-management?limit=25&offset=${offset}`,
      );
      if (generation.current === current) {
        setData(result);
        setError('');
      }
    } catch {
      if (generation.current === current)
        setError('Unable to load authorized technician job operations.');
    }
  }, [offset]);
  useEffect(() => {
    setData(null);
    void load();
    return () => {
      generation.current++;
    };
  }, [load]);
  const connection = useRealtimeRefresh(load);
  const rate = (value: number | null) =>
    value === null ? 'No decisions recorded' : `${(value * 100).toFixed(1)}%`;
  return (
    <AdminShell>
      <section className="space-y-5">
        <DashboardPageHeader
          eyebrow="Technician operations"
          title="Acceptance and operational review"
          description="Recorded invitation outcomes and pending technician requests. Every intervention must use the authorized booking controls and record an admin reason."
        />
        <p className="text-sm">{connection}</p>
        {error && <p role="alert">{error}</p>}
        {!data && !error && <p role="status">Loading recorded job operations…</p>}
        <button className="min-h-11 rounded-xl border px-4" onClick={() => void load()}>
          Refresh job operations
        </button>
        {data && (
          <>
            <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {Object.entries({
                'Matching needs intervention': data.metrics.matching_failures,
                Accepted: data.metrics.accepted,
                Declined: data.metrics.declined,
                Expired: data.metrics.expired,
                Pending: data.metrics.pending,
                Withdrawn: data.metrics.withdrawn,
                'Pending operational requests': data.metrics.pending_reports,
              }).map(([label, value]) => (
                <div className="ui-card p-4" key={label}>
                  <dt className="text-sm">{label}</dt>
                  <dd className="text-xl font-semibold">{value}</dd>
                </div>
              ))}
            </dl>
            <p className="text-sm">
              Acceptance: {rate(data.metrics.acceptance_rate)} · Rejection:{' '}
              {rate(data.metrics.rejection_rate)} · {data.metrics.decision_count} decisions
            </p>
            <p className="text-sm">{data.metrics.note}</p>
            <section className="space-y-3">
              <h2 className="text-lg font-semibold">Matching needs intervention</h2>
              {!data.matching_failures.length && (
                <p>No unresolved matching failures on this page.</p>
              )}
              <ul className="grid gap-3">
                {data.matching_failures.map((row) => (
                  <li key={row.booking_id} className="ui-card p-4 text-sm">
                    <p>
                      {row.state.replaceAll('_', ' ')} · Invitation deadline:{' '}
                      {new Date(row.expires_at).toLocaleString()}
                    </p>
                    <Link
                      className="inline-flex min-h-11 items-center underline"
                      href={`/admin/bookings/${row.booking_id}`}
                    >
                      Review matching failure
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
            <section className="space-y-3">
              <h2 className="text-lg font-semibold">Pending technician requests</h2>
              {!data.reports.length && <p>No pending requests on this page.</p>}
              <ul className="grid gap-3">
                {data.reports.map((item) => (
                  <li className="ui-card p-4 text-sm" key={item.id}>
                    <p>
                      {item.kind.replaceAll('_', ' ')} · {item.reason_code.replaceAll('_', ' ')} ·{' '}
                      {new Date(item.created_at).toLocaleString()}
                    </p>
                    <Link
                      className="inline-flex min-h-11 items-center underline"
                      href={`/admin/bookings/${item.booking_id}`}
                    >
                      Review booking request
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
            <section className="space-y-3">
              <h2 className="text-lg font-semibold">Rejected and expired invitations</h2>
              {!data.invitations.length && <p>No failed invitations on this page.</p>}
              <ul className="grid gap-3">
                {data.invitations.map((item) => (
                  <li className="ui-card p-4 text-sm" key={item.id}>
                    <p>
                      {item.state} ·{' '}
                      {item.rejection_reason?.replaceAll('_', ' ') ??
                        'No rejection reason recorded'}{' '}
                      · Deadline: {new Date(item.expires_at).toLocaleString()}
                    </p>
                    <Link
                      className="inline-flex min-h-11 items-center underline"
                      href={`/admin/bookings/${item.booking_id}`}
                    >
                      Inspect assignment
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
            <p className="text-xs">Each list shows up to 25 records per page.</p>
            <div className="flex flex-wrap gap-3">
              <button
                className="min-h-11 rounded-xl border px-4"
                disabled={!offset}
                onClick={() => setOffset(Math.max(0, offset - 25))}
              >
                Previous operations
              </button>
              <button
                className="min-h-11 rounded-xl border px-4"
                disabled={
                  data.reports.length < 25 &&
                  data.invitations.length < 25 &&
                  data.matching_failures.length < 25
                }
                onClick={() => setOffset(offset + 25)}
              >
                Next operations
              </button>
            </div>
          </>
        )}
      </section>
    </AdminShell>
  );
}
