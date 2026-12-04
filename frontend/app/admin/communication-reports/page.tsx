'use client';
import { useCallback, useEffect, useRef, useState } from 'react';
import { AdminShell } from '@/features/admin/components/AdminShell';
import { apiRequest, jsonRequest } from '@/lib/api/client';
type Case = { id: string; booking_id: string; category: string; state: string; created_at: string };
type Evidence = {
  id: string;
  category: string;
  state: string;
  note: string | null;
  review_reason: string | null;
  reported_message: { body: string | null; state: string } | null;
};
export default function CommunicationReports() {
  const [items, setItems] = useState<Case[]>([]);
  const [offset, setOffset] = useState(0);
  const [next, setNext] = useState<number | null>(null);
  const [selected, setSelected] = useState('');
  const [reason, setReason] = useState('');
  const [evidence, setEvidence] = useState<Evidence | null>(null);
  const [error, setError] = useState('');
  const [status, setStatus] = useState('');
  const [busy, setBusy] = useState(false);
  const requestKeys = useRef(new Map<string, string>());
  const load = useCallback(async () => {
    try {
      const data = await apiRequest<{ items: Case[]; next_offset: number | null }>(
        `admin/communication-reports?limit=25&offset=${offset}`,
      );
      setItems(data.items);
      setNext(data.next_offset);
    } catch {
      setItems([]);
      setError('Communication reports unavailable. Check your administrator session.');
    }
  }, [offset]);
  useEffect(() => {
    void load();
  }, [load]);
  async function act(state?: 'restricted' | 'resolved') {
    if (busy) return;
    setBusy(true);
    setError('');
    setStatus('');
    try {
      if (state) {
        const fingerprint = JSON.stringify({ selected, state, reason });
        if (!requestKeys.current.has(fingerprint))
          requestKeys.current.set(fingerprint, crypto.randomUUID());
        await apiRequest(`admin/communication-reports/${selected}/review`, {
          ...jsonRequest('POST', { state, reason }),
          headers: { 'Idempotency-Key': requestKeys.current.get(fingerprint)! },
        });
        requestKeys.current.delete(fingerprint);
        setEvidence(null);
        setStatus('Administrative decision recorded.');
        void load();
      } else
        setEvidence(
          await apiRequest<Evidence>(
            `admin/communication-reports/${selected}/evidence`,
            jsonRequest('POST', { reason }),
          ),
        );
    } catch {
      setEvidence(null);
      setError('Action was not confirmed. Refresh and check the case before retrying.');
    } finally {
      setBusy(false);
    }
  }
  return (
    <AdminShell>
      <section className="mx-auto max-w-3xl space-y-5 p-4 sm:p-6">
        <h1 className="text-2xl font-semibold">Communication safety reports</h1>
        <p>
          Only reported evidence is available here, not unrestricted conversations. Enter an
          operational reason for each evidence access or decision. Reasons are recorded in the
          internal audit; do not copy private message text into audit reasons.
        </p>
        {error && <p role="alert">{error}</p>}
        {status && <p role="status">{status}</p>}
        <button
          className="min-h-12 rounded-xl border px-4"
          disabled={busy}
          onClick={() => void load()}
        >
          Refresh reports
        </button>
        <ul className="space-y-3" aria-label="Communication reports">
          {items.map((r) => (
            <li key={r.id} className="break-words rounded-xl border p-3 [overflow-wrap:anywhere]">
              <p>
                {r.category} · {r.state}
              </p>
              <button
                className="min-h-12 underline"
                disabled={busy}
                onClick={() => {
                  setSelected(r.id);
                  setEvidence(null);
                  setReason('');
                }}
              >
                Select report {r.id.slice(0, 8)}
              </button>
            </li>
          ))}
        </ul>
        {items.length === 0 && <p>No reports available.</p>}
        <div className="flex flex-wrap gap-3">
          <button
            className="min-h-12 rounded-xl border px-4"
            disabled={busy || offset === 0}
            onClick={() => setOffset(Math.max(0, offset - 25))}
          >
            Previous reports
          </button>
          <button
            className="min-h-12 rounded-xl border px-4"
            disabled={busy || next === null}
            onClick={() => setOffset(next ?? offset)}
          >
            Next reports
          </button>
        </div>
        {selected && (
          <section className="space-y-3" aria-label="Selected communication report">
            <label htmlFor="review-reason" className="block">
              Administrative operational reason
            </label>
            <textarea
              id="review-reason"
              className="min-h-24 w-full rounded-xl border p-3"
              value={reason}
              minLength={10}
              maxLength={200}
              onChange={(e) => setReason(e.target.value)}
            />
            <button
              className="min-h-12 rounded-xl border px-4"
              disabled={busy || reason.trim().length < 10}
              onClick={() => void act()}
            >
              Access reported evidence
            </button>
            {evidence && (
              <div className="space-y-2 break-words [overflow-wrap:anywhere]">
                <p>Report: {evidence.note ?? 'Report text expired'}</p>
                <p>
                  Reported message: {evidence.reported_message?.body ?? 'No message text available'}
                </p>
                <p>Case state: {evidence.state}</p>
                <div className="flex flex-wrap gap-3">
                  <button
                    className="min-h-12 rounded-xl border px-4"
                    disabled={busy || reason.trim().length < 10}
                    onClick={() => void act('restricted')}
                  >
                    Keep contact restricted
                  </button>
                  <button
                    className="min-h-12 rounded-xl border px-4"
                    disabled={busy || reason.trim().length < 10}
                    onClick={() => void act('resolved')}
                  >
                    Resolve and release report restriction
                  </button>
                </div>
              </div>
            )}
          </section>
        )}
      </section>
    </AdminShell>
  );
}
