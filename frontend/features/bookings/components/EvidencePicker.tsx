'use client';

import { useCallback, useEffect, useState } from 'react';
import { apiRequest } from '@/lib/api/client';

type Attachment = { id: string; original_filename: string; size_bytes: number; status: string };

/**
 * Selects already-uploaded, available booking attachments to attach as evidence.
 * The server re-validates ownership, booking and availability on every submission;
 * this picker only narrows the choices.
 */
export function EvidencePicker({
  bookingId,
  selected,
  onChange,
  idPrefix,
  legend = 'Attach uploaded evidence · optional',
}: {
  bookingId: string;
  selected: string[];
  onChange: (ids: string[]) => void;
  idPrefix: string;
  legend?: string;
}) {
  const [items, setItems] = useState<Attachment[] | null>(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const result = await apiRequest<{ items: Attachment[]; upload_available: boolean }>(
        `media/bookings/${encodeURIComponent(bookingId)}/attachments`,
      );
      setItems(result.items.filter((item) => item.status === 'available'));
    } catch {
      setError('Uploaded evidence could not be loaded. Refresh to retry.');
      setItems([]);
    }
  }, [bookingId]);

  useEffect(() => {
    void load();
  }, [load]);

  const toggle = (id: string) => {
    if (selected.includes(id)) {
      onChange(selected.filter((value) => value !== id));
      return;
    }
    if (selected.length >= 10) return;
    onChange([...selected, id]);
  };

  return (
    <fieldset className="grid gap-2">
      <legend className="text-xs font-semibold text-midnight/75">{legend}</legend>
      {error ? (
        <p role="alert" className="text-xs leading-5 text-[#8d3028]">
          {error}{' '}
          <button
            type="button"
            onClick={() => void load()}
            className="font-semibold underline underline-offset-2"
          >
            Retry
          </button>
        </p>
      ) : items === null ? (
        <p role="status" className="text-xs leading-5 text-muted">
          Loading uploaded evidence…
        </p>
      ) : items.length === 0 ? (
        <p className="text-xs leading-5 text-muted">
          No available evidence uploaded yet. Use Private booking attachments above to upload one.
        </p>
      ) : (
        <ul className="grid max-h-48 gap-2 overflow-y-auto">
          {items.map((item) => {
            const checked = selected.includes(item.id);
            const inputId = `${idPrefix}-evidence-${item.id}`;
            return (
              <li key={item.id}>
                <label
                  htmlFor={inputId}
                  className="flex min-h-11 cursor-pointer items-start gap-3 rounded-xl border border-midnight/10 bg-white p-3 text-sm leading-6 text-midnight/80"
                >
                  <input
                    id={inputId}
                    type="checkbox"
                    checked={checked}
                    disabled={!checked && selected.length >= 10}
                    onChange={() => toggle(item.id)}
                    className="mt-1 size-4 shrink-0"
                  />
                  <span className="min-w-0 break-words">{item.original_filename}</span>
                </label>
              </li>
            );
          })}
        </ul>
      )}
    </fieldset>
  );
}
