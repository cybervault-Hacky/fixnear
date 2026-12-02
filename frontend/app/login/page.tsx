'use client';

import Link from 'next/link';
import { useEffect, useState, type FormEvent } from 'react';

export default function LoginPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [visible, setVisible] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [logoutNotice, setLogoutNotice] = useState('');
  useEffect(() => {
    const query = new URLSearchParams(window.location.search);
    if (query.get('logout') === 'incomplete')
      setLogoutNotice(
        'Browser cookies were cleared, but full session revocation could not be confirmed. Do not reuse the old session. Contact your account administrator if you suspect unauthorized access.',
      );
    else if (query.get('loggedOut') === '1') setLogoutNotice('You have signed out.');
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    setError('');
    setBusy(true);
    try {
      const session = await fetch('/api/auth/session', { cache: 'no-store' });
      if (!session.ok) throw new Error('unavailable');
      const data: unknown = await session.json();
      if (
        !data ||
        typeof data !== 'object' ||
        !('csrfToken' in data) ||
        typeof data.csrfToken !== 'string'
      )
        throw new Error('unavailable');
      const result = await fetch('/api/auth/login', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'content-type': 'application/json', 'x-csrf-token': data.csrfToken },
        body: JSON.stringify({ email, password }),
      });
      if (!result.ok) {
        setError(
          result.status === 401
            ? 'Check your credentials and verify your email, then try again.'
            : result.status === 429
              ? 'Too many attempts. Please try again later.'
              : 'Sign in is temporarily unavailable. Please try again.',
        );
        return;
      }
      // Server-managed roles decide navigation. No role from the identity provider is trusted.
      const account = await fetch('/api/backend/v1/auth/me', {
        cache: 'no-store',
        credentials: 'same-origin',
      });
      if (!account.ok) {
        setError(
          'Signed in, but your application account is not provisioned yet. Open Verify email to retry profile setup.',
        );
        return;
      }
      const details: unknown = await account.json();
      const roles =
        details &&
        typeof details === 'object' &&
        'role_codes' in details &&
        Array.isArray(details.role_codes)
          ? details.role_codes
          : [];
      const next = new URLSearchParams(window.location.search).get('next');
      const destination =
        next &&
        (/^\/bookings\/new(?:\?service=[a-z0-9-]{1,80})?$/.test(next) ||
          /^\/dashboard(?:\/(?:account|history|homepassport|warranties|claims|documents|support|reviews|notifications)(?:\/[0-9a-f-]{36})?)?$/.test(
            next,
          )) &&
        !roles.includes('admin') &&
        !roles.includes('technician')
          ? next
          : null;
      const technicianDestination =
        next &&
        /^\/technician(?:\/manage|\/bookings(?:\/[0-9a-f-]{36})?)?$/.test(next) &&
        roles.includes('technician') &&
        !roles.includes('admin')
          ? next
          : null;
      window.location.assign(
        technicianDestination ??
          destination ??
          (roles.includes('admin')
            ? '/admin'
            : roles.includes('technician')
              ? '/technician'
              : '/dashboard'),
      );
    } catch {
      setError('Sign in is temporarily unavailable. Please try again.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#f6f8f4] px-4 py-12 text-[#101827]">
      <section className="w-full max-w-md rounded-3xl border border-slate-200 bg-white p-7 shadow-card sm:p-10">
        <Link href="/" className="text-xl font-bold tracking-tight">
          Fix<span className="text-[#588333]">Near</span>
        </Link>
        <p className="mt-10 text-xs font-semibold uppercase tracking-widest text-muted">
          Welcome back
        </p>
        <h1 className="mt-3 text-3xl font-semibold tracking-tight">Sign in to your account</h1>
        <p className="mt-3 text-sm text-muted">Your home services, securely in one place.</p>
        {logoutNotice && (
          <p
            role="status"
            className="mt-5 rounded-xl border border-midnight/20 p-4 text-sm leading-6"
          >
            {logoutNotice}
          </p>
        )}
        <form onSubmit={submit} className="mt-8 space-y-5">
          <label className="block text-sm font-semibold">
            Email address
            <input
              required
              type="email"
              autoComplete="email"
              maxLength={254}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="ui-field mt-2 font-normal"
            />
          </label>
          <div className="text-sm font-semibold">
            <label htmlFor="login-password">Password</label>
            <span className="relative mt-2 block">
              <input
                id="login-password"
                required
                type={visible ? 'text' : 'password'}
                autoComplete="current-password"
                maxLength={128}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="ui-field pr-20 font-normal"
              />
              <button
                type="button"
                onClick={() => setVisible(!visible)}
                aria-label={visible ? 'Hide password' : 'Show password'}
                className="absolute inset-y-0 right-4 text-sm font-semibold text-muted"
              >
                {visible ? 'Hide' : 'Show'}
              </button>
            </span>
          </div>
          {error && (
            <p role="alert" className="text-sm text-red-700">
              {error}
            </p>
          )}
          <button
            disabled={busy}
            className="w-full rounded-xl bg-[#101827] px-4 py-3 font-semibold text-white hover:bg-slate-700 disabled:opacity-60"
          >
            {busy ? 'Signing in…' : 'Sign in'}
          </button>
        </form>
        <Link
          href="/forgot-password"
          className="mt-5 flex min-h-11 items-center text-sm font-semibold underline"
        >
          Forgot password?
        </Link>
        <Link
          href="/verify-email"
          className="mt-2 flex min-h-11 items-center text-sm font-semibold underline"
        >
          Verify email or finish account setup
        </Link>
        <div className="mt-4 flex flex-wrap gap-4 text-sm font-semibold">
          <Link href="/signup" className="inline-flex min-h-11 items-center underline">
            Create account
          </Link>
          <Link href="/signup/technician" className="inline-flex min-h-11 items-center underline">
            Join as a technician
          </Link>
        </div>
        <p className="mt-7 text-sm text-muted">
          If account setup was interrupted, use Verify email or finish account setup to retry
          safely.
        </p>
      </section>
    </main>
  );
}
