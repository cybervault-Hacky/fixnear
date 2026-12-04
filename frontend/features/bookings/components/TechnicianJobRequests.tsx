'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { useRealtimeRefresh } from '@/features/notifications/useRealtimeRefresh';
import { ClipboardList } from 'lucide-react';
import { DashboardCard } from '@/features/dashboard/components/DashboardCard';
import { decideJobOffer, listJobOffers, type JobOffer } from '@/lib/api/booking-matching';
import { newIdempotencyKey } from '@/lib/api/bookings';
import { messageForBookingError } from './booking-ui';

export function TechnicianJobRequests() {
  const [history, setHistory] = useState(false);
  const [reasons, setReasons] = useState<Record<string, string>>({});
  const [notes, setNotes] = useState<Record<string, string>>({});
  const generation = useRef(0);
  const [items, setItems] = useState<JobOffer[]>([]);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [assigned, setAssigned] = useState<string | null>(null);
  const pending = useRef(false);
  const keys = useRef<Record<string, string>>({});
  const load = useCallback(
    async (background = false) => {
      const version = ++generation.current;
      if (!background) setLoading(true);
      try {
        const result = await listJobOffers(offset, history);
        if (version !== generation.current) return;
        setItems(result);
        setError('');
      } catch (err) {
        if (version !== generation.current) return;
        setItems([]);
        setError(messageForBookingError(err));
      } finally {
        if (version === generation.current) setLoading(false);
      }
    },
    [offset, history],
  );
  useEffect(() => {
    void load();
    return () => {
      generation.current++;
    };
  }, [load]);
  const connection = useRealtimeRefresh(() => load(true), !busy);
  const decide = async (offer: JobOffer, decision: 'accept' | 'decline') => {
    if (pending.current) return;
    pending.current = true;
    setBusy(true);
    setError('');
    setNotice('');
    const action = `${offer.id}:${decision}`;
    keys.current[action] ??= newIdempotencyKey();
    try {
      const result = await decideJobOffer(
        offer.id,
        decision,
        keys.current[action],
        decision === 'decline'
          ? {
              rejection_reason: reasons[offer.id] ?? 'other',
              rejection_note: notes[offer.id]?.trim() || undefined,
            }
          : undefined,
      );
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
      <p className="mb-3 text-xs text-midnight/65">{connection}</p>
      <label className="mb-4 flex min-h-11 items-center gap-2 text-sm">
        <input
          type="checkbox"
          checked={history}
          disabled={busy}
          onChange={(event) => {
            setHistory(event.target.checked);
            setOffset(0);
          }}
        />
        Show invitation history
      </label>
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
            {item.category && <p className="mt-2 text-sm">Category: {item.category}</p>}
            {item.service_description && <p className="mt-2 text-sm">{item.service_description}</p>}
            {item.area && <p className="mt-2 text-sm">Approximate area: {item.area}</p>}
            <p className="mt-2 text-sm">Status: {item.state ?? 'pending'}</p>
            {item.rejection_reason && (
              <p className="mt-2 text-sm">Declined: {item.rejection_reason.replaceAll('_', ' ')}</p>
            )}
            {item.rejection_note && (
              <p className="mt-2 text-sm">Your explanation: {item.rejection_note}</p>
            )}
            <p className="mt-2 text-sm">
              {item.preferred_date} · {item.preferred_start}–{item.preferred_end} (
              {item.timezone_name})
            </p>
            <p className="mt-2 text-xs leading-5">{item.explanation}</p>
            <p className="mt-2 text-xs">
              Invitation expires {new Date(item.expires_at).toLocaleString()}. This is a response
              deadline, not an ETA.
            </p>
            {!history && (item.state ?? 'pending') === 'pending' && (
              <>
                <label htmlFor={`decline-reason-${item.id}`} className="mt-3 grid gap-1 text-sm">
                  Reason if declining
                  <select
                    id={`decline-reason-${item.id}`}
                    className="ui-field"
                    value={reasons[item.id] ?? 'other'}
                    disabled={busy}
                    onChange={(event) => {
                      setReasons({ ...reasons, [item.id]: event.target.value });
                      delete keys.current[`${item.id}:decline`];
                    }}
                  >
                    <option value="schedule_conflict">Schedule conflict</option>
                    <option value="outside_expertise">Outside my expertise</option>
                    <option value="travel_constraints">Travel constraints</option>
                    <option value="equipment">Equipment unavailable</option>
                    <option value="other">Other</option>
                  </select>
                </label>
                <label htmlFor={`decline-note-${item.id}`} className="mt-3 grid gap-1 text-sm">
                  Optional private explanation
                  <textarea
                    id={`decline-note-${item.id}`}
                    className="ui-field"
                    maxLength={500}
                    disabled={busy}
                    value={notes[item.id] ?? ''}
                    onChange={(event) => {
                      setNotes({ ...notes, [item.id]: event.target.value });
                      delete keys.current[`${item.id}:decline`];
                    }}
                  />
                </label>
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
              </>
            )}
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
