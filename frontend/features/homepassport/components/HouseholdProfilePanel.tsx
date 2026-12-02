'use client';
import { useEffect, useRef, useState } from 'react';
import { readHousehold, saveHousehold } from '@/lib/api/homepassport';
import { inputClass, labelClass, messageForPassportError } from './passport-ui';

export function HouseholdProfilePanel() {
  const [name, setName] = useState('');
  const [notes, setNotes] = useState('');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [retry, setRetry] = useState(0);
  const pending = useRef(false);
  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');
    readHousehold()
      .then((profile) => {
        if (active) {
          setName(profile?.name ?? '');
          setNotes(profile?.notes ?? '');
        }
      })
      .catch((err) => {
        if (active) setError(messageForPassportError(err));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [retry]);
  return (
    <section
      aria-labelledby="household-title"
      className="my-5 rounded-2xl border bg-white p-4 sm:p-6"
    >
      <h2 id="household-title" className="font-semibold">
        Household profile
      </h2>
      <p className="mt-2 text-sm">
        Optional private household label and notes. This information is not shared with technicians.
      </p>
      {loading ? <p role="status">Loading household profile…</p> : null}
      {error ? <p role="alert">{error}</p> : null}
      {notice ? <p role="status">{notice}</p> : null}
      {!loading ? (
        <form
          className="mt-4 grid gap-3"
          onSubmit={async (event) => {
            event.preventDefault();
            if (pending.current) return;
            pending.current = true;
            setBusy(true);
            setError('');
            setNotice('');
            try {
              await saveHousehold({ name: name.trim(), notes: notes.trim() || null });
              setNotice('Household profile saved.');
            } catch (err) {
              setError(messageForPassportError(err));
            } finally {
              pending.current = false;
              setBusy(false);
            }
          }}
        >
          <label className={labelClass} htmlFor="household-name">
            Household name
          </label>
          <input
            className={inputClass}
            id="household-name"
            value={name}
            onChange={(event) => setName(event.currentTarget.value)}
            required
            maxLength={120}
          />
          <label className={labelClass} htmlFor="household-notes">
            Private household notes · optional
          </label>
          <textarea
            className={inputClass}
            id="household-notes"
            value={notes}
            onChange={(event) => setNotes(event.currentTarget.value)}
            maxLength={4000}
          />
          <div className="flex flex-wrap gap-3">
            <button
              disabled={busy}
              type="submit"
              className="min-h-11 rounded-xl bg-midnight px-4 text-white disabled:opacity-50"
            >
              {busy ? 'Saving household…' : 'Save household profile'}
            </button>
            <button
              disabled={busy}
              type="button"
              onClick={() => setRetry((value) => value + 1)}
              className="min-h-11 rounded-xl border px-4 disabled:opacity-50"
            >
              Reload household profile
            </button>
          </div>
        </form>
      ) : null}
    </section>
  );
}
