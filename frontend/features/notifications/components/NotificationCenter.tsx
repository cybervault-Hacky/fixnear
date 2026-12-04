'use client';

import Link from 'next/link';
import { useRealtimeRefresh } from '../useRealtimeRefresh';
import { EmptyState, ErrorState, LoadingState } from '@/components/ui/Feedback';
import { Toast } from '@/components/ui/Toast';
import { Badge } from '@/components/ui/Badge';
import { Tooltip } from '@/components/ui/Tooltip';
import { buttonBase, buttonSizes, buttonVariants } from '@/components/ui/styles';
import { useCallback, useEffect, useState } from 'react';

import { apiRequest, jsonRequest } from '@/lib/api/client';

type Category = 'booking' | 'quote' | 'warranty' | 'maintenance' | 'support' | 'security';
type Item = {
  id: string;
  category: Category;
  title: string;
  message: string;
  action_path: string;
  state: 'unread' | 'read' | 'archived';
  created_at: string;
};
type Page = { items: Item[]; total: number; unread_count: number; offset: number; limit: number };
type Preferences = Record<Category, boolean>;
const categories: Category[] = [
  'booking',
  'quote',
  'warranty',
  'maintenance',
  'support',
  'security',
];

export function NotificationCenter() {
  const [page, setPage] = useState<Page | null>(null);
  const [prefs, setPrefs] = useState<Preferences | null>(null);
  const [category, setCategory] = useState<Category | 'all'>('all');
  const [offset, setOffset] = useState(0);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [confirmation, setConfirmation] = useState('');
  const load = useCallback(
    async (background = false) => {
      if (!background) setLoading(true);
      setError('');
      try {
        const query = new URLSearchParams({ limit: '25', offset: String(offset) });
        if (category !== 'all') query.set('category', category);
        const [list, preferences] = await Promise.all([
          apiRequest<Page>(`notifications?${query}`),
          apiRequest<Preferences>('notifications/preferences'),
        ]);
        setPage(list);
        setPrefs(preferences);
      } catch {
        setError('Notifications could not be loaded. Please retry.');
      } finally {
        setLoading(false);
      }
    },
    [category, offset],
  );
  useEffect(() => {
    void load();
  }, [load]);
  const connection = useRealtimeRefresh(() => load(true), !busy);
  const run = async (operation: () => Promise<unknown>) => {
    setBusy(true);
    setError('');
    setConfirmation('');
    try {
      await operation();
      setConfirmation(
        'Update confirmed. Your notification settings or reading state have been saved.',
      );
      await load();
    } catch {
      setError('The update could not be confirmed. Please retry.');
    } finally {
      setBusy(false);
    }
  };
  return (
    <section className="workspace space-y-5" aria-labelledby="notification-title">
      <header>
        <p className="text-xs uppercase tracking-wide text-midnight/60">In-app updates</p>
        <h1 id="notification-title" className="mt-3 text-page font-semibold tracking-tight">
          Notifications
        </h1>
        <p className="text-sm text-midnight/65">
          Updates from supported booking, quote and operational events. Email, SMS and push are not
          enabled.
        </p>
      </header>
      <p className="text-sm text-midnight/65">{connection}</p>
      <Toast message={confirmation} onDismiss={() => setConfirmation('')} />
      {error && <ErrorState message={error} onRetry={() => void load()} />}
      {loading && <LoadingState label="Loading notifications…" />}
      {page && (
        <>
          <div className="flex flex-wrap items-center gap-3">
            <Badge tone={page.unread_count ? 'attention' : 'neutral'}>
              {page.unread_count} unread
            </Badge>
            <button
              type="button"
              disabled={busy}
              onClick={() =>
                void run(() => apiRequest('notifications/read-all', jsonRequest('POST', {})))
              }
              className={`${buttonBase} ${buttonSizes.small} ${buttonVariants.secondary}`}
            >
              Mark all read
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => void load()}
              className={`${buttonBase} ${buttonSizes.small} ${buttonVariants.secondary}`}
            >
              Refresh
            </button>
          </div>
          <label className="block text-sm">
            Category{' '}
            <select
              value={category}
              onChange={(event) => {
                setCategory(event.target.value as Category | 'all');
                setOffset(0);
              }}
              className="ui-field mt-2 max-w-xs"
            >
              <option value="all">All</option>
              {categories.map((value) => (
                <option key={value} value={value}>
                  {value}
                </option>
              ))}
            </select>
          </label>
          {!loading && page.items.length === 0 && (
            <EmptyState
              title="No notifications in this view."
              description="Updates appear here when supported events are recorded. Try another category or refresh later."
            />
          )}
          <ul className="grid gap-3">
            {page.items.map((item) => (
              <li key={item.id} className="ui-card p-5 leading-6">
                <p className="text-xs uppercase text-muted">
                  {item.category} · {item.state}
                </p>
                <h2 className="mt-2 font-semibold">{item.title}</h2>
                <p className="text-sm">{item.message}</p>
                <p className="text-xs text-muted">{new Date(item.created_at).toLocaleString()}</p>
                <div className="mt-2 flex flex-wrap gap-2">
                  {(/^\/(?:bookings|technician\/bookings|admin\/bookings)\/[0-9a-f-]{36}$/i.test(
                    item.action_path,
                  ) ||
                    [
                      '/technician/bookings',
                      '/dashboard/support',
                      '/dashboard/claims',
                      '/dashboard/warranties',
                    ].includes(item.action_path)) && (
                    <Link
                      className={`${buttonBase} ${buttonSizes.small} ${buttonVariants.secondary}`}
                      href={item.action_path}
                    >
                      {item.action_path.includes('/bookings/') ? 'View booking' : 'View record'}
                    </Link>
                  )}
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() =>
                      void run(() =>
                        apiRequest(
                          `notifications/${item.id}`,
                          jsonRequest('PATCH', {
                            state: item.state === 'unread' ? 'read' : 'unread',
                          }),
                        ),
                      )
                    }
                    className={`${buttonBase} ${buttonSizes.small} ${buttonVariants.secondary}`}
                  >
                    {item.state === 'unread' ? 'Mark read' : 'Mark unread'}
                  </button>
                  <button
                    type="button"
                    disabled={busy || item.state === 'archived'}
                    onClick={() =>
                      void run(() =>
                        apiRequest(
                          `notifications/${item.id}`,
                          jsonRequest('PATCH', { state: 'archived' }),
                        ),
                      )
                    }
                    className={`${buttonBase} ${buttonSizes.small} ${buttonVariants.secondary}`}
                  >
                    Archive
                  </button>
                </div>
              </li>
            ))}
          </ul>
          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              disabled={offset === 0 || busy}
              onClick={() => setOffset(Math.max(0, offset - 25))}
              className={`${buttonBase} ${buttonSizes.small} ${buttonVariants.secondary}`}
            >
              Previous
            </button>
            <span>
              {' '}
              {page.total
                ? `${offset + 1}–${Math.min(offset + page.limit, page.total)} of ${page.total}`
                : '0 results'}{' '}
            </span>
            <button
              type="button"
              disabled={offset + page.limit >= page.total || busy}
              onClick={() => setOffset(offset + 25)}
              className={`${buttonBase} ${buttonSizes.small} ${buttonVariants.secondary}`}
            >
              Next
            </button>
          </div>
        </>
      )}
      {prefs && (
        <fieldset className="ui-card p-5 leading-6">
          <legend className="font-semibold">In-app preferences</legend>
          <p className="text-sm text-midnight/65">
            Security alerts are mandatory. Categories without implemented events will not generate
            alerts yet.
          </p>
          {categories.map((value) => (
            <label key={value} className="mt-2 flex min-h-11 items-center gap-3 text-sm capitalize">
              <input
                type="checkbox"
                className="size-5 accent-midnight"
                checked={prefs[value]}
                disabled={busy || value === 'security'}
                onChange={(event) => {
                  const enabled = event.target.checked;
                  void run(() =>
                    apiRequest(
                      `notifications/preferences/${value}`,
                      jsonRequest('PUT', { enabled }),
                    ),
                  );
                }}
              />
              {value}
              {value === 'security' ? (
                <>
                  {' '}
                  (required)
                  <Tooltip label="Why are security alerts required?">
                    Security alerts cannot be disabled. This does not enable external email, SMS or
                    push delivery.
                  </Tooltip>
                </>
              ) : null}
            </label>
          ))}
        </fieldset>
      )}
    </section>
  );
}
