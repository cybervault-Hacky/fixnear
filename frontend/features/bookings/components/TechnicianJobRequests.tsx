'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { ClipboardList } from 'lucide-react';
import { DashboardCard } from '@/features/dashboard/components/DashboardCard';
import { decideJobOffer, listJobOffers, type JobOffer } from '@/lib/api/booking-matching';
import { newIdempotencyKey } from '@/lib/api/bookings';
import { messageForBookingError } from './booking-ui';

export function TechnicianJobRequests() {
  const [items, setItems] = useState<JobOffer[]>([]);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [assigned, setAssigned] = useState<string | null>(null);
  const pending = useRef(false);
  const keys = useRef<Record<string, string>>({});
  const load = useCallback(async () => {
    setLoading(true);
    try {
      setItems(await listJobOffers(offset));
      setError('');
    } catch (err) {
      setItems([]);
      setError(messageForBookingError(err));
    } finally {
      setLoading(false);
    }
  }, [offset]);
  useEffect(() => {
    void load();
  }, [load]);
  const decide = async (offer: JobOffer, decision: 'accept' | 'decline') => {
    if (pending.current) return;
    pending.current = true;
    setBusy(true);
    setError('');
    setNotice('');
    const action = `${offer.id}:${decision}`;
    keys.current[action] ??= newIdempotencyKey();
    try {
      const result = await decideJobOffer(offer.id, decision, keys.current[action]);
      setAssigned(result.booking_id);
      setNotice(
        decision === 'accept'
          ? 'Acceptance recorded. You may now open the authorized booking details.'
          : 'Invitation declined. No assignment was made to you.',
      );
      await load();
    } catch (err) {
      setError(messageForBookingError(err));
    } finally {
      pending.current = false;
      setBusy(false);
    }
  };
  return (
    <DashboardCard
      title="Eligible job requests"
      description="Invitations are not assignments. Only coarse service information is shared until you accept."
      icon={ClipboardList}
    >
      {loading ? <p role="status">Loading job invitations…</p> : null}
      {error ? (
        <p role="alert" className="mb-3 text-sm">
          {error}
        </p>
      ) : null}
      {notice ? (
        <p role="status" className="mb-3 text-sm">
          {notice}
        </p>
      ) : null}
      {assigned ? (
        <Link
          className="my-3 inline-flex min-h-11 items-center underline"
          href={`/technician/bookings/${assigned}`}
        >
          Open accepted booking
        </Link>
      ) : null}
      {!loading && !error && items.length === 0 ? (
        <p className="text-sm">
          No eligible job requests are available. Refresh later; FixNear does not guarantee work or
          availability.
        </p>
      ) : null}
      <ul className="grid gap-4">
        {items.map((item) => (
          <li className="rounded-xl border p-4" key={item.id}>
            <h3 className="font-semibold">
              {item.service_title} · {item.city}
            </h3>
            <p className="mt-2 text-sm">
              {item.preferred_date} · {item.preferred_start}–{item.preferred_end} (
              {item.timezone_name})
            </p>
            <p className="mt-2 text-xs leading-5">{item.explanation}</p>
            <p className="mt-2 text-xs">
              Invitation expires {new Date(item.expires_at).toLocaleString()}. This is a response
              deadline, not an ETA.
            </p>
            <div className="mt-3 flex flex-wrap gap-3">
              <button
                type="button"
                disabled={busy}
                onClick={() => void decide(item, 'accept')}
                className="min-h-11 rounded-xl bg-midnight px-4 text-sm font-semibold text-white disabled:opacity-50"
              >
                Accept request
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => void decide(item, 'decline')}
                className="min-h-11 rounded-xl border px-4 text-sm font-semibold disabled:opacity-50"
              >
                Decline request
              </button>
            </div>
          </li>
        ))}
      </ul>
      <div className="mt-4 flex flex-wrap gap-3">
        <button
          type="button"
          disabled={busy || loading}
          onClick={() => void load()}
          className="min-h-11 rounded-xl border px-4 text-sm disabled:opacity-50"
        >
          Refresh job requests
        </button>
        <button
          type="button"
          disabled={busy || loading || offset === 0}
          onClick={() => setOffset(Math.max(0, offset - 25))}
          className="min-h-11 rounded-xl border px-4 text-sm disabled:opacity-50"
        >
          Previous requests
        </button>
        <button
          type="button"
          disabled={busy || loading || items.length < 25}
          onClick={() => setOffset(offset + 25)}
          className="min-h-11 rounded-xl border px-4 text-sm disabled:opacity-50"
        >
          Next requests
        </button>
      </div>
    </DashboardCard>
  );
}
