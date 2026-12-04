import { apiRequest } from '@/lib/api/client';
import type { BookingStatus } from '@/lib/api/bookings';

export type DashboardBooking = {
  id: string;
  service_title: string;
  status: BookingStatus;
  preferred_date: string;
  preferred_start: string;
  preferred_end: string;
  timezone_name: string;
  technician_assigned: boolean;
  completed_at: string | null;
};
export type CustomerDashboard = {
  as_of: string;
  profile: { display_name: string | null; verified_email: string | null };
  counts: {
    upcoming: number;
    active: number;
    completed: number;
    appliances: number;
    warranties: number;
  };
  upcoming: DashboardBooking[];
  active: DashboardBooking[];
  completed: DashboardBooking[];
  appliances: { id: string; name: string; category: string }[];
  warranties: {
    id: string;
    appliance_name: string | null;
    provider: string;
    status: string;
    end_date: string;
  }[];
  history: {
    id: string;
    appliance_id: string;
    service_category: string;
    service_date: string;
    source: string;
  }[];
};
const statuses = new Set([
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
]);
function record(value: unknown): value is Record<string, unknown> {
  return !!value && typeof value === 'object' && !Array.isArray(value);
}
const text = (value: unknown): value is string => typeof value === 'string';
const nullable = (value: unknown) => value === null || text(value);
const id = (value: unknown) =>
  text(value) && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value);
const date = (value: unknown) =>
  text(value) && /^\d{4}-\d{2}-\d{2}$/.test(value) && Number.isFinite(Date.parse(value));
function rows(
  value: unknown,
  limit: number,
  check: (row: Record<string, unknown>) => boolean,
): boolean {
  return (
    Array.isArray(value) &&
    value.length <= limit &&
    value.every((item: unknown) => record(item) && check(item))
  );
}
export function parseCustomerDashboard(value: unknown): CustomerDashboard {
  if (
    !record(value) ||
    !date(value.as_of) ||
    !record(value.profile) ||
    !nullable(value.profile.display_name) ||
    !nullable(value.profile.verified_email) ||
    !record(value.counts)
  )
    throw new Error('The dashboard response was incomplete. Please retry.');
  for (const key of ['upcoming', 'active', 'completed', 'appliances', 'warranties']) {
    const count = value.counts[key];
    if (typeof count !== 'number' || !Number.isSafeInteger(count) || count < 0)
      throw new Error('The dashboard counts could not be read. Please retry.');
  }
  const booking = (row: Record<string, unknown>) =>
    id(row.id) &&
    text(row.service_title) &&
    text(row.status) &&
    statuses.has(row.status) &&
    date(row.preferred_date) &&
    text(row.preferred_start) &&
    text(row.preferred_end) &&
    text(row.timezone_name) &&
    typeof row.technician_assigned === 'boolean' &&
    (row.completed_at === null ||
      (text(row.completed_at) && Number.isFinite(Date.parse(row.completed_at))));
  if (
    ![value.upcoming, value.active, value.completed].every((list) => rows(list, 3, booking)) ||
    !rows(value.appliances, 3, (row) => id(row.id) && text(row.name) && text(row.category)) ||
    !rows(
      value.warranties,
      3,
      (row) =>
        id(row.id) &&
        nullable(row.appliance_name) &&
        text(row.provider) &&
        text(row.status) &&
        date(row.end_date),
    ) ||
    !rows(
      value.history,
      5,
      (row) =>
        id(row.id) &&
        id(row.appliance_id) &&
        text(row.service_category) &&
        date(row.service_date) &&
        ['fixnear_verified', 'customer_reported'].includes(String(row.source)),
    )
  )
    throw new Error('Some dashboard records could not be read. Please retry.');
  return value as CustomerDashboard;
}
export async function getCustomerDashboard(signal?: AbortSignal) {
  return parseCustomerDashboard(await apiRequest<unknown>('customer/dashboard', { signal }));
}
