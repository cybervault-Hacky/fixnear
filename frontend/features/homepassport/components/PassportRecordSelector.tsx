'use client';

import { useEffect, useState } from 'react';
import { apiRequest } from '@/lib/api/client';
import { inputClass, selectClass } from './passport-ui';

type RecordChoice = { id: string; name?: string; provider?: string };
/** Bounded native select with server search; selection survives page/search changes. */
export function PassportRecordSelector({
  id,
  kind = 'appliances',
  value,
  onChange,
  required = false,
}: {
  id: string;
  kind?: 'appliances' | 'warranties';
  value: string;
  onChange: (value: string) => void;
  required?: boolean;
}) {
  const [query, setQuery] = useState('');
  const [offset, setOffset] = useState(0);
  const [items, setItems] = useState<RecordChoice[]>([]);
  const [total, setTotal] = useState(0);
  const [selected, setSelected] = useState<RecordChoice | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError('');
    const timer = setTimeout(() => {
      const params = new URLSearchParams({ limit: '25', offset: String(offset), q: query });
      apiRequest<{ items: RecordChoice[]; total: number }>(
        `customer/homepassport/${kind}?${params}`,
        { signal: controller.signal },
      )
        .then((result) => {
          if (!controller.signal.aborted) {
            setItems(result.items);
            setTotal(result.total);
          }
        })
        .catch(() => {
          if (!controller.signal.aborted) {
            setError(`Could not load ${kind}. Retry; no sample records are substituted.`);
            setItems([]);
          }
        })
        .finally(() => {
          if (!controller.signal.aborted) setLoading(false);
        });
    }, 200);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [kind, offset, query, retry]);
  const label = (item: RecordChoice) => item.name ?? item.provider ?? 'Selected private record';
  return (
    <div className="grid min-w-0 gap-2">
      <label className="text-sm" htmlFor={`${id}-search`}>
        Search {kind}
      </label>
      <input
        id={`${id}-search`}
        maxLength={120}
        type="search"
        value={query}
        onChange={(event) => {
          setQuery(event.currentTarget.value);
          setOffset(0);
        }}
        className={inputClass}
      />
      <select
        id={id}
        required={required}
        value={value}
        disabled={loading}
        aria-describedby={`${id}-state`}
        className={selectClass}
        onChange={(event) => {
          const next = event.currentTarget.value;
          setSelected(items.find((item) => item.id === next) ?? null);
          onChange(next);
        }}
      >
        <option value="">{required ? 'Select an appliance…' : 'No record linked'}</option>
        {value && !items.some((item) => item.id === value) ? (
          <option value={value}>
            {selected?.id === value ? label(selected) : 'Selected private record'}
          </option>
        ) : null}
        {items.map((item) => (
          <option value={item.id} key={item.id}>
            {label(item)}
          </option>
        ))}
      </select>
      <p id={`${id}-state`} role="status" className="text-xs">
        {loading
          ? `Loading ${kind}…`
          : error ||
            (total
              ? `Showing ${offset + 1}–${Math.min(offset + 25, total)} of ${total} ${kind}.`
              : `No matching ${kind}.`)}
      </p>
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          disabled={loading || offset === 0}
          onClick={() => setOffset(Math.max(0, offset - 25))}
          className="min-h-11 rounded-lg border px-3 text-sm disabled:opacity-50"
        >
          Previous {kind}
        </button>
        <button
          type="button"
          disabled={loading || offset + 25 >= total}
          onClick={() => setOffset(offset + 25)}
          className="min-h-11 rounded-lg border px-3 text-sm disabled:opacity-50"
        >
          Next {kind}
        </button>
        {error ? (
          <button
            type="button"
            onClick={() => setRetry((value) => value + 1)}
            className="min-h-11 rounded-lg border px-3 text-sm"
          >
            Retry {kind}
          </button>
        ) : null}
      </div>
    </div>
  );
}
