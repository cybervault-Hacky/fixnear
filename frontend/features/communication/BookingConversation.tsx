'use client';

import Link from 'next/link';
import { useCallback, useEffect, useRef, useState } from 'react';
import { apiRequest, jsonRequest } from '@/lib/api/client';

type Message = {
  id: string;
  direction: 'sent' | 'received';
  body: string | null;
  state: 'stored' | 'read' | 'expired';
  created_at: string;
  expires_at: string;
  read_at: string | null;
};
type Thread = {
  epoch: number;
  can_send: boolean;
  calling: { state: string; reason: string };
  items: Message[];
  next_offset: number | null;
  reports: { id: string; category: string; state: string }[];
};
export function BookingConversation({
  bookingId,
  technician = false,
}: {
  bookingId: string;
  technician?: boolean;
}) {
  const endpoint = `bookings/${encodeURIComponent(bookingId)}/communication`;
  const [thread, setThread] = useState<Thread | null>(null);
  const [offset, setOffset] = useState(0);
  const [body, setBody] = useState('');
  const [note, setNote] = useState('');
  const [category, setCategory] = useState('harassment');
  const [messageId, setMessageId] = useState('');
  const [error, setError] = useState('');
  const [status, setStatus] = useState('');
  const [busy, setBusy] = useState(false);
  const generation = useRef(0);
  const previousEpoch = useRef<number | null>(null);
  const mutating = useRef(false);
  const pending = useRef(new Map<string, string>());
  const load = useCallback(async () => {
    if (mutating.current) return;
    const version = ++generation.current;
    try {
      const value = await apiRequest<Thread>(`${endpoint}?limit=25&offset=${offset}`);
      if (version === generation.current) {
        if (previousEpoch.current !== null && previousEpoch.current !== value.epoch) {
          setBody('');
          setNote('');
          setMessageId('');
          pending.current.clear();
          setStatus(
            'Assignment changed. Previous thread access was revoked; review the booking before contacting its new participant.',
          );
        }
        previousEpoch.current = value.epoch;
        setThread(value);
        setError('');
      }
    } catch {
      if (version === generation.current) {
        setThread(null);
        setError(
          'Conversation unavailable. Your session or booking permissions may have changed. Refresh to retry.',
        );
      }
    }
  }, [endpoint, offset]);
  useEffect(() => {
    void load();
    const timer = setInterval(() => {
      if (document.visibilityState === 'visible') void load();
    }, 15000);
    return () => {
      clearInterval(timer);
      generation.current++;
    };
  }, [load]);
  async function mutate(kind: 'messages' | 'reports' | 'read') {
    if (mutating.current) return;
    mutating.current = true;
    generation.current++;
    setBusy(true);
    setError('');
    setStatus('');
    const payload =
      kind === 'messages'
        ? { body, epoch: thread?.epoch }
        : kind === 'reports'
          ? {
              category,
              note,
              epoch: thread?.epoch,
              ...(messageId ? { message_id: messageId } : {}),
            }
          : {
              message_ids:
                thread?.items
                  .filter((m) => m.direction === 'received' && m.state === 'stored')
                  .map((m) => m.id) ?? [],
            };
    const fingerprint = JSON.stringify({ kind, ...payload });
    if (!pending.current.has(fingerprint)) pending.current.set(fingerprint, crypto.randomUUID());
    let confirmed = false;
    try {
      const result = await apiRequest<{ contact?: string }>(`${endpoint}/${kind}`, {
        ...jsonRequest('POST', payload),
        headers: {
          'Content-Type': 'application/json',
          ...(kind !== 'read' ? { 'Idempotency-Key': pending.current.get(fingerprint)! } : {}),
        },
      });
      pending.current.delete(fingerprint);
      confirmed = true;
      if (kind === 'messages') {
        setBody('');
        setStatus(
          'Message stored on FixNear. This does not confirm recipient delivery or reading.',
        );
      }
      if (kind === 'reports') {
        setNote('');
        setStatus(
          result.contact === 'available'
            ? 'Report recorded. Administrative review has released the restriction.'
            : 'Report recorded. Contact is paused or read-only; check the current status below.',
        );
      }
      if (kind === 'read') setStatus('Your acknowledgement was recorded.');
    } catch {
      setThread(null);
      setError(
        'Change was not confirmed. Refresh before relying on its status; retrying unchanged content uses the same request key.',
      );
    } finally {
      mutating.current = false;
      setBusy(false);
      if (confirmed) void load();
    }
  }
  const Container = technician ? 'section' : 'main';
  return (
    <Container className="mx-auto max-w-3xl space-y-5 p-4 sm:p-6">
      <Link
        className="underline"
        href={technician ? `/technician/bookings/${bookingId}` : `/bookings/${bookingId}`}
      >
        Back to booking
      </Link>
      <h1 className="text-2xl font-semibold">Booking communication</h1>
      <p>
        Private to this customer and the current assigned technician. Authorized administrators can
        review reported evidence only, with audited access. Reassignment revokes the previous
        thread. Terminated bookings are read-only. Messages expire after 30 days. Do not share phone
        numbers, precise location, passwords or payment details.
      </p>
      <p>
        Calling integration: blocked. No verified privacy-preserving calling provider is configured.
        Personal phone numbers are not revealed.
      </p>
      <p>
        Stored means saved on FixNear, not delivered to a device. Read means the recipient
        explicitly acknowledged the message in this conversation. No calls, SMS or external delivery
        are implied.
      </p>
      {error && <p role="alert">{error}</p>}
      {status && <p role="status">{status}</p>}
      <button
        disabled={busy}
        className="min-h-12 rounded-xl border px-4"
        onClick={() => void load()}
      >
        Refresh conversation
      </button>
      {!thread && !error && <p role="status">Loading private conversation…</p>}
      {thread && (
        <>
          <p>
            {thread.can_send
              ? 'Messaging available for this accepted booking.'
              : 'Messaging is read-only, not yet available or paused for review.'}
          </p>
          <ol aria-label="Booking messages" className="space-y-3">
            {thread.items.map((m) => (
              <li key={m.id} className="break-words rounded-xl border p-3 [overflow-wrap:anywhere]">
                <p className="font-semibold">
                  {m.direction === 'sent' ? 'You' : 'Other participant'} ·{' '}
                  {m.state === 'read'
                    ? 'Recipient acknowledged'
                    : m.state === 'stored'
                      ? 'Stored'
                      : 'Expired'}
                </p>
                <p className="whitespace-pre-wrap">
                  {m.body ?? 'Message content expired and is no longer available.'}
                </p>
                <time dateTime={m.created_at}>{new Date(m.created_at).toLocaleString()}</time>
              </li>
            ))}
          </ol>
          {thread.items.length === 0 && <p>No messages in this assignment.</p>}
          <div className="flex flex-wrap gap-3">
            <button
              className="min-h-12 rounded-xl border px-4 disabled:opacity-50"
              disabled={busy || offset === 0}
              onClick={() => setOffset(Math.max(0, offset - 25))}
            >
              Previous messages
            </button>
            <button
              className="min-h-12 rounded-xl border px-4 disabled:opacity-50"
              disabled={busy || thread.next_offset === null}
              onClick={() => setOffset(thread.next_offset ?? offset)}
            >
              Next messages
            </button>
            <button
              className="min-h-12 rounded-xl border px-4 disabled:opacity-50"
              disabled={
                busy ||
                !thread.items.some((m) => m.direction === 'received' && m.state === 'stored')
              }
              onClick={() => void mutate('read')}
            >
              Mark received messages read
            </button>
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void mutate('messages');
            }}
            className="space-y-3"
          >
            <label className="block" htmlFor="booking-message">
              Message to booking participant
            </label>
            <textarea
              id="booking-message"
              className="min-h-28 w-full rounded-xl border p-3"
              maxLength={2000}
              required
              value={body}
              disabled={busy || !thread.can_send}
              onChange={(e) => setBody(e.target.value)}
            />
            <button
              className="min-h-12 rounded-xl border px-4 disabled:opacity-50"
              disabled={busy || !thread.can_send || !body.trim()}
            >
              Send booking message
            </button>
          </form>
          <section className="space-y-3" aria-labelledby="report-contact">
            <h2 id="report-contact" className="text-xl font-semibold">
              Report unwanted contact or a communication problem
            </h2>
            <p>
              Submitting a report pauses both participants’ messaging for this assignment until
              reviewed. For emergencies, contact local emergency services. Report details are
              retained for 90 days; expired message text cannot be recovered.
            </p>
            <form
              className="space-y-3"
              onSubmit={(e) => {
                e.preventDefault();
                void mutate('reports');
              }}
            >
              <label className="block" htmlFor="report-category">
                Problem category
              </label>
              <select
                id="report-category"
                className="min-h-12 w-full rounded-xl border p-2"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
              >
                {['harassment', 'privacy', 'spam', 'operational', 'other'].map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
              <label className="block" htmlFor="report-message">
                Reported message (optional)
              </label>
              <select
                id="report-message"
                className="min-h-12 w-full rounded-xl border p-2"
                value={messageId}
                onChange={(e) => setMessageId(e.target.value)}
              >
                <option value="">General communication problem</option>
                {thread.items
                  .filter((m) => m.direction === 'received')
                  .map((m, i) => (
                    <option key={m.id} value={m.id}>
                      Received message {i + 1} · {new Date(m.created_at).toLocaleString()}
                    </option>
                  ))}
              </select>
              <label className="block" htmlFor="report-note">
                Describe the communication problem
              </label>
              <textarea
                id="report-note"
                className="min-h-24 w-full rounded-xl border p-3"
                minLength={5}
                maxLength={500}
                required
                value={note}
                onChange={(e) => setNote(e.target.value)}
              />
              <button
                className="min-h-12 rounded-xl border px-4 disabled:opacity-50"
                disabled={busy || note.trim().length < 5}
              >
                Report and pause contact
              </button>
            </form>
            <ul aria-label="Your communication reports">
              {thread.reports.map((r) => (
                <li key={r.id}>
                  {r.category} · {r.state}
                </li>
              ))}
            </ul>
          </section>
        </>
      )}
    </Container>
  );
}
