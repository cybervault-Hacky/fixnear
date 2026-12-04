'use client';
import { useState } from 'react';
import { apiRequest, jsonRequest } from '@/lib/api/client';

export function AdminLocationControls({ bookingId }: { bookingId: string }) {
  const [reason, setReason] = useState('');
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [health, setHealth] = useState<{
    recorded_states: Record<string, number>;
    stale_enabled_records: number;
    note: string;
  } | null>(null);
  async function run(stop: boolean) {
    setBusy(true);
    setMessage('');
    try {
      if (stop) {
        await apiRequest(
          `admin/bookings/${encodeURIComponent(bookingId)}/location-sharing/stop`,
          jsonRequest('POST', { reason }),
        );
        setMessage(
          'Sharing stopped and coordinates cleared. Technician consent is required to restart.',
        );
        setReason('');
      } else setHealth(await apiRequest('admin/location-health'));
    } catch {
      setMessage('Location operation unavailable. Refresh and check your authorization.');
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="ui-card space-y-3 p-5" aria-label="Location service operations">
      <h2 className="text-lg font-semibold">Location service operations</h2>
      <p className="text-sm">
        Health counts do not expose coordinates or establish online availability. Administrative
        location reads and stop actions are audited. Arrival routing is not configured.
      </p>
      <button
        type="button"
        disabled={busy}
        className="min-h-11 rounded-xl border px-3"
        onClick={() => void run(false)}
      >
        Check location service health
      </button>
      {health && (
        <div className="text-sm">
          <p>Stale enabled records: {health.stale_enabled_records}</p>
          <p>{health.note}</p>
        </div>
      )}
      <label className="grid gap-2 text-sm">
        Reason for stopping location sharing
        <textarea
          className="ui-field"
          minLength={10}
          maxLength={500}
          value={reason}
          disabled={busy}
          onChange={(e) => setReason(e.target.value)}
        />
      </label>
      <button
        type="button"
        disabled={busy || reason.trim().length < 10}
        className="min-h-11 rounded-xl border px-3 disabled:opacity-50"
        onClick={() => void run(true)}
      >
        Stop booking sharing and clear coordinates
      </button>
      {message && <p role="status">{message}</p>}
    </section>
  );
}
