'use client';
import { Dialog } from '@/components/ui/Dialog';

import { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { ClipboardList } from 'lucide-react';
import { apiRequest } from '@/lib/api/client';
import { createIdempotentRequest, newIdempotencyKey } from '@/lib/api/bookings';
import { listPublicServices } from '@/lib/api/service-catalog';
import { DashboardCard } from '@/features/dashboard/components/DashboardCard';
import { DashboardPageHeader } from '@/features/dashboard/components/DashboardPageHeader';
import { adminErrorMessage } from './admin-errors';

const field = 'ui-field';
const button =
  'min-h-11 rounded-xl border border-midnight/20 px-4 text-sm font-semibold disabled:opacity-40';
const PAGE = 20;
type Booking = {
  id: string;
  service: string;
  status: string;
  locality: string;
  preferred_date: string;
  technician_id: string | null;
};
type Activity = { id: string; action: string; path: string; created_at: string };
type Overview = {
  metrics: Record<string, number>;
  quality: { average_rating: number | null; published_review_count: number };
  activity: Activity[];
  activity_total: number;
  scope_note: string;
};
type Area = {
  id: string;
  technician_id: string;
  area_name: string;
  city: string;
  state: string;
  is_active: boolean;
  center_latitude: number | null;
  center_longitude: number | null;
  service_ids: string[];
};
type Quality = {
  technician_id: string;
  name: string;
  completed: number;
  cancelled: number;
  review_count: number;
  average_rating: number | null;
  support_ticket_count: number;
};
type Tab = 'overview' | 'bookings' | 'coverage' | 'quality';

export function MarketplaceOperationsPage() {
  const [tab, setTab] = useState<Tab>('overview');
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');
  const [category, setCategory] = useState('');
  const [categories, setCategories] = useState<{ id: string; title: string }[]>([]);
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const [technician, setTechnician] = useState('');
  const [unassigned, setUnassigned] = useState(false);
  const [query, setQuery] = useState('');
  const [page, setPage] = useState(0);
  const [overview, setOverview] = useState<Overview | null>(null);
  const [bookings, setBookings] = useState<Booking[]>([]);
  const [areas, setAreas] = useState<Area[]>([]);
  const [quality, setQuality] = useState<Quality[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reason, setReason] = useState('');
  const [changing, setChanging] = useState<Area | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    void listPublicServices()
      .then((services) => {
        setCategories(
          Array.from(new Map(services.map((s) => [s.category.id, s.category])).values()),
        );
      })
      .catch(() => {});
  }, []);
  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    const params = new URLSearchParams(query);
    params.set('limit', String(PAGE));
    params.set('offset', String(page * PAGE));
    try {
      if (tab === 'overview') {
        const result = await apiRequest<Overview>(`admin/marketplace/overview?${params}`);
        setOverview(result);
        setTotal(result.activity_total);
      }
      if (tab === 'bookings') {
        const result = await apiRequest<{ items: Booking[]; total: number }>(
          `admin/marketplace/bookings?${params}`,
        );
        setBookings(result.items);
        setTotal(result.total);
      }
      if (tab === 'coverage') {
        const result = await apiRequest<{ items: Area[]; total: number }>(
          `admin/marketplace/coverage?${params}`,
        );
        setAreas(result.items);
        setTotal(result.total);
      }
      if (tab === 'quality') {
        const result = await apiRequest<{ items: Quality[]; total: number }>(
          `admin/marketplace/quality?${params}`,
        );
        setQuality(result.items);
        setTotal(result.total);
      }
    } catch (caught) {
      setError(adminErrorMessage(caught));
    } finally {
      setLoading(false);
    }
  }, [tab, page, query]);
  useEffect(() => {
    void load();
  }, [load]);
  function apply() {
    const params = new URLSearchParams();
    if (tab === 'overview' || tab === 'bookings') {
      if (from) params.set('date_from', from);
      if (to) params.set('date_to', to);
      if (category) params.set('category_id', category);
    }
    if (tab === 'bookings') {
      if (search.trim()) params.set('search', search.trim());
      if (status) params.set('status', status);
      if (technician.trim()) params.set('technician_id', technician.trim());
      if (unassigned) params.set('unassigned', 'true');
    }
    if (tab === 'coverage' && technician.trim()) params.set('technician_id', technician.trim());
    setPage(0);
    setQuery(params.toString());
  }
  async function toggle() {
    if (!changing || reason.trim().length < 10) return;
    setBusy(true);
    setError('');
    try {
      await apiRequest(
        `admin/marketplace/coverage/${changing.id}/status`,
        createIdempotentRequest(
          'POST',
          { is_active: !changing.is_active, reason },
          newIdempotencyKey(),
        ),
      );
      setChanging(null);
      setReason('');
      await load();
    } catch (caught) {
      setError(adminErrorMessage(caught));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="grid gap-5">
      <DashboardPageHeader
        eyebrow="Marketplace operations"
        title="Run the marketplace."
        description="Persisted operational records, not demo statistics. No revenue estimates, live availability or automatic technician scoring."
      />
      <nav aria-label="Operations views" className="flex flex-wrap gap-2">
        {(['overview', 'bookings', 'coverage', 'quality'] as Tab[]).map((value) => (
          <button
            key={value}
            type="button"
            className={button}
            aria-pressed={tab === value}
            onClick={() => {
              setTab(value);
              setQuery('');
              setPage(0);
              setChanging(null);
            }}
          >
            {value[0].toUpperCase() + value.slice(1)}
          </button>
        ))}
      </nav>
      <form
        className="grid gap-3 rounded-2xl border border-midnight/10 bg-white p-4 sm:grid-cols-2 lg:grid-cols-3"
        onSubmit={(e) => {
          e.preventDefault();
          apply();
        }}
      >
        {tab === 'overview' || tab === 'bookings' ? (
          <>
            <label className="grid gap-1 text-sm">
              From date (Asia/Kolkata)
              <input
                className={field}
                type="date"
                value={from}
                onChange={(e) => setFrom(e.target.value)}
              />
            </label>
            <label className="grid gap-1 text-sm">
              Through date (inclusive)
              <input
                className={field}
                type="date"
                value={to}
                onChange={(e) => setTo(e.target.value)}
              />
            </label>
            <label className="grid gap-1 text-sm">
              Service category
              <select
                className={field}
                value={category}
                onChange={(e) => setCategory(e.target.value)}
              >
                <option value="">All categories</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.title}
                  </option>
                ))}
              </select>
            </label>
          </>
        ) : null}
        {tab === 'bookings' ? (
          <>
            <label className="grid gap-1 text-sm">
              Search ID, service or locality
              <input
                className={field}
                value={search}
                maxLength={200}
                onChange={(e) => setSearch(e.target.value)}
              />
            </label>
            <label className="grid gap-1 text-sm">
              Booking status
              <select className={field} value={status} onChange={(e) => setStatus(e.target.value)}>
                <option value="">All statuses</option>
                {[
                  'requested',
                  'assigned',
                  'accepted',
                  'preparing',
                  'inspection_pending',
                  'quote_pending',
                  'quote_rejected',
                  'approved',
                  'in_progress',
                  'completed',
                  'cancelled',
                ].map((s) => (
                  <option key={s} value={s}>
                    {s.replace(/_/g, ' ')}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex min-h-11 items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={unassigned}
                onChange={(e) => setUnassigned(e.target.checked)}
              />
              Unassigned only
            </label>
          </>
        ) : null}
        {tab === 'bookings' || tab === 'coverage' ? (
          <label className="grid gap-1 text-sm">
            Technician user ID (optional)
            <input
              className={field}
              value={technician}
              placeholder="UUID from technician dossier"
              onChange={(e) => setTechnician(e.target.value)}
            />
          </label>
        ) : null}
        <button type="submit" className={button}>
          Apply filters / refresh
        </button>
        {tab === 'quality' ? (
          <p className="text-sm">
            Quality indicators are all-time raw counts; no date/category filter is applied.
          </p>
        ) : null}
      </form>
      {loading ? <p role="status">Loading persisted operations…</p> : null}
      {error ? (
        <p role="alert" className="rounded-xl bg-red-50 p-4 text-sm">
          {error}
        </p>
      ) : null}
      {!loading && !error ? (
        <>
          {tab === 'overview' && overview ? (
            <>
              <p className="text-sm leading-6 text-midnight/65">{overview.scope_note}</p>
              <dl className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                {Object.entries(overview.metrics).map(([key, value]) => (
                  <div key={key} className="rounded-2xl border border-midnight/10 bg-white p-4">
                    <dt className="text-sm capitalize">
                      {key.replace(/_/g, ' ').replace(/^./, (letter) => letter.toUpperCase())}
                    </dt>
                    <dd className="mt-2 text-3xl font-bold">{value}</dd>
                  </div>
                ))}
              </dl>
              <p className="text-sm">
                Published reviews: {overview.quality.published_review_count}. Average (minimum 3
                reviews): {overview.quality.average_rating ?? 'Insufficient data'}.{' '}
                <Link href="/admin/reviews" className="underline">
                  Inspect reviews
                </Link>
              </p>
              <DashboardCard
                title="Recent operational activity"
                description="Event creation times shown in Asia/Kolkata."
                icon={ClipboardList}
              >
                {!overview.activity.length ? (
                  <p>No operational activity in this range.</p>
                ) : (
                  <ul className="grid gap-3">
                    {overview.activity.map((event) => (
                      <li key={event.id} className="flex flex-wrap justify-between gap-2 text-sm">
                        <Link className="underline" href={event.path}>
                          {event.action}
                        </Link>
                        <time>
                          {new Date(
                            event.created_at.endsWith('Z') ||
                              /[+-]\d\d:\d\d$/.test(event.created_at)
                              ? event.created_at
                              : `${event.created_at}Z`,
                          ).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })}{' '}
                          IST
                        </time>
                      </li>
                    ))}
                  </ul>
                )}
              </DashboardCard>
              <div className="flex flex-wrap gap-4 text-sm underline">
                <Link href="/admin/technicians">Review technician applications</Link>
                <Link href="/admin/support">Open support desk</Link>
                <Link href="/admin/homepassport">Warranty claims</Link>
              </div>
            </>
          ) : null}
          {tab === 'bookings' ? (
            <ul className="grid gap-3">
              {bookings.map((b) => (
                <li key={b.id} className="rounded-2xl border bg-white p-4">
                  <Link className="font-semibold underline" href={`/admin/bookings/${b.id}`}>
                    {b.service}
                  </Link>
                  <p className="mt-2 break-all text-sm">
                    {b.id} · {b.status.replace(/_/g, ' ')} · {b.locality} · {b.preferred_date}
                  </p>
                  <p className="text-xs">
                    Technician: {b.technician_id ?? 'Unassigned — no availability promised'}
                  </p>
                </li>
              ))}
              {!bookings.length ? <li>No matching persisted bookings.</li> : null}
            </ul>
          ) : null}
          {tab === 'coverage' ? (
            <>
              <p className="text-sm">
                Declared approximate service-area centers, not exact boundaries or live locations.
                Active saved coverage and service skills are used in discovery. Profile edits may
                require re-review.
              </p>
              <ul className="grid gap-3">
                {areas.map((a) => (
                  <li key={a.id} className="rounded-2xl border bg-white p-4 text-sm">
                    <p className="font-semibold">
                      {a.area_name}, {a.city}, {a.state} · {a.is_active ? 'Active' : 'Inactive'}
                    </p>
                    <Link className="break-all underline" href="/admin/technicians">
                      Technician {a.technician_id}
                    </Link>
                    <p>
                      Approximate center: {a.center_latitude ?? 'Not configured'},{' '}
                      {a.center_longitude ?? 'Not configured'}. Configured service skills:{' '}
                      {a.service_ids.length}.
                    </p>
                    <button
                      type="button"
                      className={`${button} mt-3`}
                      onClick={() => {
                        setChanging(a);
                        setReason('');
                      }}
                    >
                      {a.is_active ? 'Deactivate' : 'Activate'} coverage
                    </button>
                  </li>
                ))}
                {!areas.length ? <li>No configured coverage found.</li> : null}
              </ul>
            </>
          ) : null}
          {tab === 'quality' ? (
            <>
              <p className="text-sm">
                Counts are explainable records, not findings or a performance score. Ratings require
                3 published samples. Attribution uses current booking technician; complaints never
                trigger automatic punishment.
              </p>
              <ul className="grid gap-3">
                {quality.map((q) => (
                  <li key={q.technician_id} className="rounded-2xl border bg-white p-4">
                    <h2 className="font-semibold">{q.name}</h2>
                    <p className="text-sm">
                      Completed {q.completed} · Cancelled {q.cancelled} · Published reviews{' '}
                      {q.review_count} · Average {q.average_rating ?? 'Insufficient data'} · Support
                      tickets {q.support_ticket_count}
                    </p>
                    <div className="mt-3 flex flex-wrap gap-3 text-sm underline">
                      <Link href="/admin/technicians">Technician dossier</Link>
                      <Link href="/admin/reviews">Inspect reviews</Link>
                      <Link href="/admin/support">Inspect complaints</Link>
                      <button
                        type="button"
                        onClick={() => {
                          setTab('bookings');
                          setTechnician(q.technician_id);
                          setPage(0);
                          setQuery(`technician_id=${q.technician_id}`);
                        }}
                      >
                        Inspect booking sample
                      </button>
                    </div>
                  </li>
                ))}
                {!quality.length ? <li>No technician records.</li> : null}
              </ul>
            </>
          ) : null}
          <div className="flex flex-wrap items-center justify-between gap-3">
            <button
              type="button"
              className={button}
              disabled={!page}
              onClick={() => setPage(page - 1)}
            >
              Previous
            </button>
            <p className="text-sm">
              {total} records · Page {page + 1}
            </p>
            <button
              type="button"
              className={button}
              disabled={(page + 1) * PAGE >= total}
              onClick={() => setPage(page + 1)}
            >
              Next
            </button>
          </div>
        </>
      ) : null}
      {changing ? (
        <Dialog
          open
          title={`Confirm ${changing.is_active ? 'deactivation' : 'activation'} of ${changing.area_name}`}
          description="This updates coverage eligibility. Existing booking history is retained."
          onClose={() => setChanging(null)}
          busy={busy}
        >
          <label className="grid gap-2 text-sm">
            Operational reason (required)
            <textarea
              className={field}
              minLength={10}
              maxLength={1000}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
          </label>
          <div className="flex gap-3">
            <button
              type="button"
              className={button}
              disabled={busy || reason.trim().length < 10}
              onClick={() => void toggle()}
            >
              Confirm coverage change
            </button>
            <button
              type="button"
              className={button}
              disabled={busy}
              onClick={() => setChanging(null)}
            >
              Keep unchanged
            </button>
          </div>
        </Dialog>
      ) : null}
    </div>
  );
}
