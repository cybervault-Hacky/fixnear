import { expect, test } from '@playwright/test';
import type { Page } from '@playwright/test';

const TECH = 'b7000000-0000-4000-8000-000000000001';
const BOOKING = 'b7000000-0000-4000-8000-000000000002';
const AREA = 'b7000000-0000-4000-8000-000000000003';

async function fixture(page: Page) {
  const writes: { body: unknown; headers: Record<string, string> }[] = [];
  const queries: URLSearchParams[] = [];
  let active = true;
  await page.route('**/api/auth/session', (route) =>
    route.fulfill({ json: { csrfToken: 'c'.repeat(43) } }),
  );
  await page.route('**/api/backend/v1/**', async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const path = url.pathname;
    if (path.endsWith('/services')) return route.fulfill({ json: [] });
    if (path.endsWith('/marketplace/overview'))
      return route.fulfill({
        json: {
          metrics: {
            total_bookings: 7,
            pending_bookings: 2,
            active_bookings: 3,
            completed_bookings: 1,
            cancelled_bookings: 1,
            unassigned_bookings: 2,
            technicians_awaiting_approval: 1,
            approved_active_technicians: 3,
            open_support_tickets: 1,
            pending_warranty_claims: 0,
          },
          quality: { average_rating: null, published_review_count: 0 },
          activity: [],
          activity_total: 0,
          scope_note: 'Persisted fixture booking counts; queue metrics are global current values.',
        },
      });
    if (path.endsWith('/marketplace/bookings')) {
      queries.push(url.searchParams);
      return route.fulfill({
        json: {
          items: [
            {
              id: BOOKING,
              service: 'AC service fixture',
              status: 'requested',
              locality: 'Kothrud',
              preferred_date: '2026-12-01',
              technician_id: null,
            },
          ],
          total: 1,
        },
      });
    }
    if (path.endsWith('/marketplace/coverage'))
      return route.fulfill({
        json: {
          items: [
            {
              id: AREA,
              technician_id: TECH,
              area_name: 'Kothrud',
              city: 'Pune',
              state: 'Maharashtra',
              is_active: active,
              center_latitude: null,
              center_longitude: null,
              service_ids: [],
            },
          ],
          total: 1,
        },
      });
    if (path.endsWith(`/coverage/${AREA}/status`)) {
      writes.push({ body: req.postDataJSON(), headers: req.headers() });
      active = false;
      return route.fulfill({ json: { id: AREA } });
    }
    if (path.endsWith('/marketplace/quality'))
      return route.fulfill({
        json: {
          items: [
            {
              technician_id: TECH,
              name: 'Persisted technician fixture',
              completed: 1,
              cancelled: 0,
              review_count: 1,
              average_rating: null,
              support_ticket_count: 1,
            },
          ],
          total: 1,
        },
      });
    return route.fulfill({ status: 404, json: { detail: 'Unknown test fixture route' } });
  });
  return { writes, queries };
}

for (const width of [390, 1440]) {
  test(`operations dashboard renders actual API counts and fits ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    await fixture(page);
    await page.goto('/admin/operations');
    await expect(
      page.getByRole('heading', { level: 1, name: 'Run the marketplace.' }),
    ).toBeVisible();
    await expect(page.getByText('Total bookings', { exact: true })).toBeVisible();
    await expect(page.locator('dd').filter({ hasText: /^7$/ })).toHaveCount(1);
    await expect(page.getByText('No operational activity in this range.')).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(
      true,
    );
    await page.getByRole('button', { name: 'Quality', exact: true }).click();
    await expect(page.getByRole('heading', { name: 'Persisted technician fixture' })).toBeVisible();
    await expect(page.getByText(/Average Insufficient data/)).toBeVisible();
  });
}

test('booking filters are submitted and link to the existing detail workspace', async ({
  page,
}) => {
  const state = await fixture(page);
  await page.goto('/admin/operations');
  await page.getByRole('button', { name: 'Bookings', exact: true }).click();
  await page.getByLabel('Search ID, service or locality').fill('Kothrud');
  await page.getByLabel('From date (Asia/Kolkata)').fill('2026-11-01');
  await page.getByLabel('Through date (inclusive)').fill('2026-11-28');
  await page.getByLabel('Booking status').selectOption('requested');
  await page.getByLabel('Unassigned only').check();
  await page.getByRole('button', { name: 'Apply filters / refresh' }).click();
  await expect.poll(() => state.queries.at(-1)?.get('search')).toBe('Kothrud');
  expect(state.queries.at(-1)?.get('status')).toBe('requested');
  expect(state.queries.at(-1)?.get('date_from')).toBe('2026-11-01');
  expect(state.queries.at(-1)?.get('unassigned')).toBe('true');
  await expect(page.getByRole('link', { name: 'AC service fixture' })).toHaveAttribute(
    'href',
    `/admin/bookings/${BOOKING}`,
  );
});

test('coverage changes require a reason and explicit confirmation through secure BFF helper', async ({
  page,
}) => {
  const state = await fixture(page);
  await page.goto('/admin/operations');
  await page.getByRole('button', { name: 'Coverage', exact: true }).click();
  await page.getByRole('button', { name: 'Deactivate coverage' }).click();
  await expect(page.getByRole('button', { name: 'Confirm coverage change' })).toBeDisabled();
  await page
    .getByLabel('Operational reason (required)')
    .fill('Pause coverage during service capacity review.');
  expect(state.writes).toHaveLength(0);
  await page.getByRole('button', { name: 'Confirm coverage change' }).click();
  await expect(page.getByRole('button', { name: 'Activate coverage', exact: true })).toBeVisible();
  expect(state.writes).toHaveLength(1);
  expect(state.writes[0].body).toEqual({
    is_active: false,
    reason: 'Pause coverage during service capacity review.',
  });
  expect(state.writes[0].headers['x-csrf-token']).toBe('c'.repeat(43));
  expect(state.writes[0].headers['idempotency-key']).toMatch(/^[a-f0-9-]{36}$/);
});

test('forbidden operations response never renders fabricated metrics', async ({ page }) => {
  await page.route('**/api/backend/v1/**', (route) =>
    route.fulfill({
      status: 403,
      json: { detail: { code: 'forbidden', message: 'Admin role required.' } },
    }),
  );
  await page.goto('/admin/operations');
  await expect(page.locator('#admin-main').getByRole('alert')).toBeVisible();
  await expect(page.locator('dd')).toHaveCount(0);
});
