'use client';

import { useState } from 'react';

/** Logout clears credentials and reports incomplete revocation rather than hiding it. */
export function LogoutButton() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  async function logout() {
    if (busy) return;
    setBusy(true);
    setError('');
    try {
      // Session errors still carry a CSRF token; provider downtime must not
      // prevent an authenticated browser from attempting durable local logout.
      const session = await fetch('/api/auth/session', { cache: 'no-store' });
      const payload: unknown = await session.json();
      if (
        !payload ||
        typeof payload !== 'object' ||
        !('csrfToken' in payload) ||
        typeof payload.csrfToken !== 'string'
      )
        throw new Error('csrf_unavailable');
      const csrf = payload.csrfToken;
      const response = await fetch('/api/auth/logout', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'X-CSRF-Token': csrf },
      });
      if (response.status === 204) {
        window.location.replace('/login?loggedOut=1');
        return;
      }
      if (response.status === 503) {
        window.location.replace('/login?logout=incomplete');
        return;
      }
      setError('Sign out could not be verified. Refresh this page and try again.');
    } catch {
      setError('Sign out could not be completed. Check your connection and try again.');
    } finally {
      setBusy(false);
    }
  }
  return (
    <div>
      <button
        disabled={busy}
        onClick={() => void logout()}
        className="inline-flex min-h-12 items-center rounded-xl border border-midnight/20 px-4 text-sm font-semibold text-midnight disabled:opacity-60"
      >
        {busy ? 'Signing out…' : 'Sign out'}
      </button>
      {error && (
        <p role="alert" className="mt-3 text-sm leading-6 text-red-700">
          {error}
        </p>
      )}
    </div>
  );
}
