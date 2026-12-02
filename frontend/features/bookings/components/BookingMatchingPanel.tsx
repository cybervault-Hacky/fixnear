'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { Search } from 'lucide-react';
import { DashboardCard } from '@/features/dashboard/components/DashboardCard';
import { findTechnician, readMatching, type Matching } from '@/lib/api/booking-matching';
import { newIdempotencyKey } from '@/lib/api/bookings';
import { messageForBookingError } from './booking-ui';

export function BookingMatchingPanel({
  bookingId,
  onAccepted,
}: {
  bookingId: string;
  onAccepted: () => void;
}) {
  const [data, setData] = useState<Matching | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const pending = useRef(false);
  const key = useRef<string | null>(null);
  const accepted = useRef(false);
  const update = useCallback(
    (result: Matching) => {
      setData(result);
      if (result.state === 'accepted' && !accepted.current) {
        accepted.current = true;
        onAccepted();
      }
    },
    [onAccepted],
  );
  const refresh = useCallback(async () => {
    try {
      update(await readMatching(bookingId));
      setError('');
    } catch (err) {
      setError(messageForBookingError(err));
    } finally {
      setLoading(false);
    }
  }, [bookingId, update]);
  useEffect(() => {
    void refresh();
  }, [refresh]);
  useEffect(() => {
    if (data?.state !== 'offers_pending') return;
    // Poll application state, not invented live positions or a fabricated countdown.
    const interval = setInterval(() => {
      if (!document.hidden) void refresh();
    }, 15000);
    return () => clearInterval(interval);
  }, [data?.state, refresh]);
  const start = async () => {
    if (pending.current) return;
    pending.current = true;
    setBusy(true);
    setError('');
    key.current ??= newIdempotencyKey();
    try {
      update(await findTechnician(bookingId, key.current));
      key.current = null;
    } catch (err) {
      setError(messageForBookingError(err));
    } finally {
      pending.current = false;
      setBusy(false);
    }
  };
  return (
    <DashboardCard
      title="Find Technician"
      description="Matching progress is separate from arrival time."
      icon={Search}
    >
      {loading ? <p role="status">Loading matching status…</p> : null}
      {error ? (
        <p role="alert" className="mb-3 text-sm">
          {error}
        </p>
      ) : null}
      {data ? (
        <>
          <p role="status" className="text-sm leading-6">
            {data.message}
          </p>
          {data.state === 'offers_pending' ? (
            <p className="mt-2 text-sm">
              {data.pending_offers} pending invitation(s). Matching-time estimate unavailable; no
              reliable history yet.
            </p>
          ) : null}
          <details className="mt-4 text-sm">
            <summary className="min-h-11 cursor-pointer">How matching works</summary>
            <ul className="list-disc space-y-2 pl-5">
              {data.criteria.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </details>
        </>
      ) : null}
      <div className="mt-4 flex flex-wrap gap-3">
        {!loading && (!data || ['not_started', 'no_candidates', 'expired'].includes(data.state)) ? (
          <button
            type="button"
            disabled={busy}
            onClick={() => void start()}
            className="min-h-11 rounded-xl bg-midnight px-4 text-sm font-semibold text-white disabled:opacity-50"
          >
            {busy ? 'Searching…' : 'Find Technician'}
          </button>
        ) : null}
        <button
          type="button"
          disabled={busy}
          onClick={() => void refresh()}
          className="min-h-11 rounded-xl border px-4 text-sm font-semibold disabled:opacity-50"
        >
          Refresh matching status
        </button>
      </div>
    </DashboardCard>
  );
}
