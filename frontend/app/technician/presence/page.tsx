'use client';
import { useCallback, useEffect, useRef, useState } from 'react';
import { apiRequest, jsonRequest } from '@/lib/api/client';

type Presence = { state: 'online' | 'offline'; expires_at: string | null; expired: boolean };
export default function PresencePage() {
  const [presence, setPresence] = useState<Presence | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const generation = useRef(0);
  const mutating = useRef(false);
  const load = useCallback(async () => {
    if (mutating.current) return;
    const version = ++generation.current;
    try {
      const next = await apiRequest<Presence>('technician/presence');
      if (version !== generation.current) return;
      setPresence(next);
      setError('');
    } catch {
      if (version !== generation.current) return;
      setPresence(null);
      setError(
        'Account availability is unavailable. Check your approved technician account and retry.',
      );
    }
  }, []);
  useEffect(() => {
    void load();
    const timer = setInterval(() => {
      if (document.visibilityState === 'visible') void load();
    }, 30000);
    return () => {
      clearInterval(timer);
      generation.current++;
    };
  }, [load]);
  async function choose(state: 'online' | 'offline') {
    if (mutating.current) return;
    mutating.current = true;
    generation.current++;
    setBusy(true);
    setError('');
    try {
      setPresence(await apiRequest<Presence>('technician/presence', jsonRequest('PUT', { state })));
    } catch {
      setPresence(null);
      setError('Availability change was not confirmed. Refresh before relying on its status.');
    } finally {
      mutating.current = false;
      setBusy(false);
    }
  }
  return (
    <section className="mx-auto max-w-2xl space-y-5 p-4 sm:p-6">
      <h1 className="text-2xl font-semibold">Account availability</h1>
      <p>
        Choose online only when willing to receive work. This signal expires after 10 minutes unless
        you explicitly renew it. It does not confirm capacity, an assignment or arrival time.
      </p>
      <p>
        Going online never captures or shares coordinates. Going offline changes this account signal
        only: use each booking’s separate location controls to stop location sharing. No automatic
        heartbeat renews availability.
      </p>
      {error && <p role="alert">{error}</p>}
      {presence ? (
        <p role="status">
          Account: {presence.state}
          {presence.expired ? ' · previous online choice expired' : ''}
          {presence.expires_at
            ? ` · expires ${new Date(presence.expires_at).toLocaleString()}`
            : ''}
        </p>
      ) : (
        !error && <p role="status">Loading account availability…</p>
      )}
      <div className="flex flex-wrap gap-3">
        <button
          className="min-h-12 rounded-xl border px-4 disabled:opacity-50"
          disabled={busy}
          onClick={() => void choose('online')}
        >
          Go online for 10 minutes
        </button>
        <button
          className="min-h-12 rounded-xl border px-4 disabled:opacity-50"
          disabled={busy}
          onClick={() => void choose('offline')}
        >
          Go offline
        </button>
        <button
          className="min-h-12 rounded-xl border px-4 disabled:opacity-50"
          disabled={busy}
          onClick={() => void load()}
        >
          Refresh availability
        </button>
      </div>
    </section>
  );
}
