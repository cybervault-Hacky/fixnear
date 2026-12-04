'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { apiRequest } from '@/lib/api/client';
import { createIdempotentRequest, newIdempotencyKey } from '@/lib/api/bookings';
import { useRealtimeRefresh } from '@/features/notifications/useRealtimeRefresh';
import { messageForBookingError } from './booking-ui';

type Report = {
  id: string;
  kind: string;
  reason_code: string;
  note: string | null;
  state: string;
  created_at: string;
  review_note: string | null;
  reviewed_at: string | null;
  reviewed_by_user_id: string | null;
  requested_window: {
    preferred_date: string;
    preferred_start: string;
    preferred_end: string;
    timezone_name: string;
  } | null;
};

export function TechnicianJobReports({
  bookingId,
  admin = false,
  active = true,
}: {
  bookingId: string;
  admin?: boolean;
  active?: boolean;
}) {
  const [items, setItems] = useState<Report[]>([]);
  const [kind, setKind] = useState('cannot_attend');
  const [reason, setReason] = useState('other');
  const [note, setNote] = useState('');
  const [date, setDate] = useState('');
  const [start, setStart] = useState('09:00');
  const [end, setEnd] = useState('12:00');
  const [reviews, setReviews] = useState<Record<string, string>>({});
  const [offset, setOffset] = useState(0);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const keys = useRef<Record<string, string>>({});
  const version = useRef(0);
  const base = `${admin ? 'admin' : 'technician'}/bookings/${encodeURIComponent(bookingId)}/job-reports`;
  const load = useCallback(async () => {
    const current = ++version.current;
    try {
      const result = await apiRequest<Report[]>(`${base}?limit=25&offset=${offset}`);
      if (version.current === current) {
        setItems(result);
        setError('');
      }
    } catch (err) {
      if (version.current === current) setError(messageForBookingError(err));
    } finally {
      if (version.current === current) setLoading(false);
    }
  }, [base, offset]);
  useEffect(() => {
    void load();
    return () => {
      version.current++;
    };
  }, [load]);
  useRealtimeRefresh(load, !busy);
  const submit = async (action: string, body: unknown, path: string) => {
    if (busy) return;
    setBusy(true);
    setError('');
    setNotice('');
    keys.current[action] ??= newIdempotencyKey();
    try {
      await apiRequest(path, createIdempotentRequest('POST', body, keys.current[action]));
      delete keys.current[action];
      setNotice(
        'Request saved. Review its recorded status below. No replacement or arrival time is guaranteed.',
      );
      if (action === 'create') setNote('');
      await load();
    } catch (err) {
      setError(messageForBookingError(err));
    } finally {
      setBusy(false);
    }
  };
  return (
    <section className="ui-card space-y-4 p-4 sm:p-6" aria-labelledby="job-report-title">
      <h2 id="job-report-title" className="text-lg font-semibold">
        Job assistance and rescheduling requests
      </h2>
      <p className="text-sm">
        Reporting a problem does not cancel the booking or release its reserved window. Private
        explanations are shared only with authorized support administrators. Rescheduling requires
        admin approval and all existing schedule checks.
      </p>
      {loading && <p role="status">Loading operational requests…</p>}
      {error && <p role="alert">{error}</p>}
      {notice && <p role="status">{notice}</p>}
      {!admin && active && (
        <form
          className="grid gap-3"
          onChange={() => {
            delete keys.current.create;
          }}
          onSubmit={(event) => {
            event.preventDefault();
            void submit(
              'create',
              {
                kind,
                reason_code: reason,
                note: note.trim() || null,
                ...(kind === 'reschedule'
                  ? {
                      requested_window: {
                        preferred_date: date,
                        preferred_start: start,
                        preferred_end: end,
                        timezone_name: 'Asia/Kolkata',
                        reason: 'Technician requested an authorized service-window change.',
                      },
                    }
                  : {}),
              },
              base,
            );
          }}
        >
          <label className="grid gap-1 text-sm">
            Request type
            <select
              className="ui-field"
              value={kind}
              disabled={busy}
              onChange={(e) => setKind(e.target.value)}
            >
              <option value="cannot_attend">I cannot attend</option>
              <option value="cannot_complete">I cannot complete this job</option>
              <option value="reschedule">Request a different time</option>
            </select>
          </label>
          <label className="grid gap-1 text-sm">
            Reason
            <select
              className="ui-field"
              value={reason}
              disabled={busy}
              onChange={(e) => setReason(e.target.value)}
            >
              <option value="schedule_conflict">Schedule conflict</option>
              <option value="illness">Health or personal emergency</option>
              <option value="equipment">Equipment unavailable</option>
              <option value="safety">Safety concern</option>
              <option value="other">Other</option>
            </select>
          </label>
          <label className="grid gap-1 text-sm">
            Optional explanation
            <textarea
              className="ui-field"
              value={note}
              disabled={busy}
              maxLength={1000}
              onChange={(e) => setNote(e.target.value)}
            />
          </label>
          {kind === 'reschedule' && (
            <fieldset className="grid gap-3 sm:grid-cols-3">
              <legend className="text-sm">Proposed window · Asia/Kolkata (not confirmed)</legend>
              <label className="grid gap-1 text-sm">
                Date
                <input
                  className="ui-field min-w-0"
                  type="date"
                  required
                  disabled={busy}
                  value={date}
                  onChange={(e) => setDate(e.target.value)}
                />
              </label>
              <label className="grid gap-1 text-sm">
                From
                <input
                  className="ui-field min-w-0"
                  type="time"
                  required
                  disabled={busy}
                  value={start}
                  onChange={(e) => setStart(e.target.value)}
                />
              </label>
              <label className="grid gap-1 text-sm">
                Until
                <input
                  className="ui-field min-w-0"
                  type="time"
                  required
                  disabled={busy}
                  value={end}
                  onChange={(e) => setEnd(e.target.value)}
                />
              </label>
            </fieldset>
          )}
          <button
            disabled={busy}
            className="min-h-12 rounded-xl bg-midnight px-4 font-semibold text-white disabled:opacity-50"
          >
            {busy ? 'Saving request…' : 'Send request for admin review'}
          </button>
        </form>
      )}
      {!loading && !items.length && <p>No operational requests on this page.</p>}
      <ul className="grid gap-3">
        {items.map((item) => (
          <li key={item.id} className="space-y-2 rounded-xl border p-3 text-sm">
            <h3 className="font-semibold">
              {item.kind.replaceAll('_', ' ')} · {item.state}
            </h3>
            <p>Reason: {item.reason_code.replaceAll('_', ' ')}</p>
            {item.note && <p className="break-words">{item.note}</p>}
            <p>Submitted: {new Date(item.created_at).toLocaleString()}</p>
            {item.requested_window && (
              <p>
                Proposed: {item.requested_window.preferred_date},{' '}
                {item.requested_window.preferred_start}–{item.requested_window.preferred_end} (
                {item.requested_window.timezone_name})
              </p>
            )}
            {item.review_note && (
              <p className="break-words">
                Admin review: {item.review_note} ·{' '}
                {item.reviewed_at ? new Date(item.reviewed_at).toLocaleString() : ''}
              </p>
            )}
            {admin && item.state === 'pending' && (
              <form
                className="grid gap-2"
                onSubmit={(e) => {
                  e.preventDefault();
                }}
              >
                <label htmlFor={`review-${item.id}`} className="grid gap-1">
                  Admin reason (at least 10 characters)
                  <textarea
                    className="ui-field"
                    id={`review-${item.id}`}
                    value={reviews[item.id] ?? ''}
                    maxLength={1000}
                    disabled={busy}
                    onChange={(e) => {
                      setReviews({ ...reviews, [item.id]: e.target.value });
                      delete keys.current[`${item.id}:resolved`];
                      delete keys.current[`${item.id}:declined`];
                    }}
                  />
                </label>
                <p>
                  {item.kind === 'reschedule'
                    ? 'Approving applies this proposed window only if all existing rescheduling checks pass.'
                    : 'Resolve records your review only. Use the authorized assignment/cancellation controls for any booking change.'}
                </p>
                <div className="flex flex-wrap gap-2">
                  {(['resolved', 'declined'] as const).map((decision) => (
                    <button
                      type="button"
                      key={decision}
                      disabled={busy || (reviews[item.id]?.trim().length ?? 0) < 10}
                      className="min-h-11 rounded-xl border px-3 disabled:opacity-50"
                      onClick={() =>
                        void submit(
                          `${item.id}:${decision}`,
                          { decision, note: reviews[item.id].trim() },
                          `${base}/${item.id}/review`,
                        )
                      }
                    >
                      {decision === 'resolved'
                        ? item.kind === 'reschedule'
                          ? 'Approve proposed window'
                          : 'Record resolution'
                        : 'Decline request'}
                    </button>
                  ))}
                </div>
              </form>
            )}
          </li>
        ))}
      </ul>
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          className="min-h-11 rounded-xl border px-3"
          disabled={busy}
          onClick={() => void load()}
        >
          Refresh requests
        </button>
        <button
          type="button"
          className="min-h-11 rounded-xl border px-3"
          disabled={busy || offset === 0}
          onClick={() => setOffset(Math.max(0, offset - 25))}
        >
          Previous operational requests
        </button>
        <button
          type="button"
          className="min-h-11 rounded-xl border px-3"
          disabled={busy || items.length < 25}
          onClick={() => setOffset(offset + 25)}
        >
          Next operational requests
        </button>
      </div>
    </section>
  );
}
