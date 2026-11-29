'use client';

import { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { ClipboardList } from 'lucide-react';
import { apiRequest } from '@/lib/api/client';
import { createIdempotentRequest, newIdempotencyKey } from '@/lib/api/bookings';
import { DashboardCard } from '@/features/dashboard/components/DashboardCard';

type Refund = {
  id: string;
  status: string;
  amount_paise: number | null;
  amount_basis: string;
  decision_reason: string | null;
};
type Data = {
  location_sharing_status: string;
  internal_activity: { action: string; reason: string | null; created_at: string }[];
  support_tickets: { id: string; subject: string; status: string }[];
  refund_requests: Refund[];
  note: string;
};
const control = 'min-h-11 rounded-xl border border-midnight/20 px-3 text-sm disabled:opacity-40';

export function BookingOperationsTools({ bookingId }: { bookingId: string }) {
  const [data, setData] = useState<Data | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [reason, setReason] = useState('');
  const [action, setAction] = useState('notes');
  const [confirming, setConfirming] = useState(false);
  const [reviewId, setReviewId] = useState('');
  const [reviewStatus, setReviewStatus] = useState('under_review');
  const load = useCallback(async () => {
    setLoading(true);
    try {
      setData(await apiRequest<Data>(`admin/marketplace/bookings/${bookingId}`));
    } catch {
      setError('Operational detail is unavailable to this session. Refresh to retry.');
    } finally {
      setLoading(false);
    }
  }, [bookingId]);
  useEffect(() => {
    void load();
  }, [load]);
  async function submit() {
    setBusy(true);
    setError('');
    const path =
      action === 'review'
        ? `admin/marketplace/refund-requests/${reviewId}/review`
        : `admin/marketplace/bookings/${bookingId}/${action}`;
    const body = action === 'review' ? { reason, status: reviewStatus } : { reason };
    try {
      await apiRequest(path, createIdempotentRequest('POST', body, newIdempotencyKey()));
      setReason('');
      setConfirming(false);
      await load();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Operation failed. Refresh and retry.');
    } finally {
      setBusy(false);
    }
  }
  return (
    <DashboardCard
      title="Marketplace operational review"
      description="Admin-only notes, support linkage and non-financial refund preparation. Existing booking actions still enforce eligibility and PriceLock approval."
      icon={ClipboardList}
    >
      {loading ? <p role="status">Loading operational records…</p> : null}
      {error ? (
        <p role="alert" className="mb-3 text-sm text-red-800">
          {error}
        </p>
      ) : null}
      {data ? (
        <div className="grid gap-4">
          <p className="text-sm">
            Location sharing: <strong>{data.location_sharing_status.replace(/_/g, ' ')}</strong>.
            Status only; no location history or coordinates.
          </p>
          <p className="text-xs text-midnight/60">{data.note}</p>
          <h3 className="font-semibold">Linked support / disputes</h3>
          {!data.support_tickets.length ? (
            <p className="text-sm">No linked support tickets.</p>
          ) : (
            <ul>
              {data.support_tickets.map((t) => (
                <li key={t.id} className="text-sm">
                  <Link className="underline" href="/admin/support">
                    {t.subject} · {t.status}
                  </Link>
                </li>
              ))}
            </ul>
          )}
          <h3 className="font-semibold">Refund review preparation — no financial execution</h3>
          <p className="text-sm">
            No real payment record is established. This form records an amount-unverified manual
            request only; it cannot process or approve a refund. The API can optionally reference a
            verified simulation, explicitly not money paid.
          </p>
          {!data.refund_requests.length ? (
            <p className="text-sm">No refund review requests.</p>
          ) : (
            <ul className="grid gap-2">
              {data.refund_requests.map((r) => (
                <li key={r.id} className="break-all rounded-xl border p-3 text-sm">
                  {r.id} · {r.status.replace(/_/g, ' ')} ·{' '}
                  {r.amount_paise === null
                    ? 'Amount unverified'
                    : `${r.amount_paise} paise (simulation only)`}
                  {r.decision_reason ? <p>Decision: {r.decision_reason}</p> : null}
                  {r.status !== 'rejected' ? (
                    <button
                      type="button"
                      className={`${control} mt-2`}
                      onClick={() => {
                        setAction('review');
                        setReviewId(r.id);
                        setConfirming(false);
                      }}
                    >
                      Review this request
                    </button>
                  ) : null}
                </li>
              ))}
            </ul>
          )}
          <form
            className="grid gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              setConfirming(true);
            }}
          >
            <label className="grid gap-1 text-sm">
              Operational action
              <select
                className={control}
                value={action}
                onChange={(e) => {
                  setAction(e.target.value);
                  setConfirming(false);
                }}
              >
                <option value="notes">Add internal booking note</option>
                <option value="support-escalation">Escalate booking to support</option>
                <option value="refund-requests">Record refund request — manual review only</option>
                {reviewId ? <option value="review">Review selected refund request</option> : null}
              </select>
            </label>
            {action === 'review' ? (
              <label className="grid gap-1 text-sm">
                Review decision
                <select
                  className={control}
                  value={reviewStatus}
                  onChange={(e) => setReviewStatus(e.target.value)}
                >
                  <option value="under_review">Under manual review — not executed</option>
                  <option value="rejected">Reject review request</option>
                </select>
              </label>
            ) : null}
            <label className="grid gap-1 text-sm">
              Internal operational reason (required)
              <textarea
                className={control}
                required
                minLength={10}
                maxLength={1000}
                value={reason}
                onChange={(e) => {
                  setReason(e.target.value);
                  setConfirming(false);
                }}
              />
            </label>
            <button type="submit" className={control} disabled={busy || reason.trim().length < 10}>
              Prepare operation
            </button>
            {confirming ? (
              <div
                role="group"
                aria-label="Confirm operational action"
                className="rounded-xl border border-amber-300 p-3 text-sm"
              >
                <p>
                  Confirm this audited operation? Internal text is not copied into customer
                  messages. No refund will be executed.
                </p>
                <div className="mt-3 flex flex-wrap gap-3">
                  <button
                    type="button"
                    className={control}
                    disabled={busy}
                    onClick={() => void submit()}
                  >
                    Confirm operation
                  </button>
                  <button
                    type="button"
                    className={control}
                    disabled={busy}
                    onClick={() => setConfirming(false)}
                  >
                    Cancel operation
                  </button>
                </div>
              </div>
            ) : null}
          </form>
          <details>
            <summary className="min-h-11 cursor-pointer text-sm font-semibold">
              Internal operational history (latest 100)
            </summary>
            <ul className="grid gap-2">
              {data.internal_activity.map((event, index) => (
                <li
                  key={`${event.created_at}-${index}`}
                  className="break-words border-b py-2 text-sm"
                >
                  {event.action}
                  {event.reason ? <p>{event.reason}</p> : null}
                </li>
              ))}
            </ul>
          </details>
        </div>
      ) : null}
    </DashboardCard>
  );
}
