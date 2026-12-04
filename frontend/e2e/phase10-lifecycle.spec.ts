import { test, expect, type Browser, type Page } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { readFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import path from 'node:path';
import { randomInt, randomUUID } from 'node:crypto';

// Opt-in real-local acceptance. No route interception, no mocked booking data,
// no TLS bypass. Requires the guarded phase8_server and a disposable migrated DB.
const origin = 'https://localhost:3443';
// A fresh date range prevents failed exploratory runs from occupying this run’s windows.
const runOffset = Number(process.env.FIXNEAR_PHASE10_DAY_OFFSET ?? randomInt(180, 3000));
test.use({ baseURL: origin, ignoreHTTPSErrors: false });
test.describe.configure({ mode: 'serial' });
test.beforeEach(() =>
  test.skip(
    process.env.FIXNEAR_E2E_PHASE10 !== '1',
    'Requires disposable real-local Phase 10 harness',
  ),
);

async function actor(browser: Browser, role: string, width: number) {
  const context = await browser.newContext({
    baseURL: origin,
    ignoreHTTPSErrors: false,
    viewport: { width, height: 900 },
    reducedMotion: 'reduce',
  });
  const tokens = JSON.parse(readFileSync(process.env.FIXNEAR_PHASE10_TOKEN_FILE!, 'utf8'));
  await context.addCookies([
    {
      name: '__Host-fixnear-access',
      value: tokens[role],
      url: origin,
      secure: true,
      httpOnly: true,
      sameSite: 'Strict',
    },
  ]);
  const page = await context.newPage();
  await page.goto('/');
  return { page, context };
}
async function api(page: Page, endpoint: string, body?: unknown, key: string = randomUUID()) {
  return page.evaluate(
    async ({ endpoint, body, key }) => {
      const session = await fetch('/api/auth/session');
      if (!session.ok) throw new Error(`Session bootstrap failed: ${session.status}`);
      const { csrfToken } = await session.json();
      const response = await fetch(
        `/api/backend/v1/${endpoint}`,
        body === undefined
          ? {}
          : {
              method: 'POST',
              headers: {
                'Content-Type': 'application/json',
                'X-CSRF-Token': csrfToken,
                'Idempotency-Key': key,
              },
              body: JSON.stringify(body),
            },
      );
      return { status: response.status, body: await response.json() };
    },
    { endpoint, body, key },
  );
}
async function accessible(page: Page, label: string) {
  await expect(page).toHaveTitle(/FixNear/);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), label).toBe(
    true,
  );
  expect((await new AxeBuilder({ page }).analyze()).violations, label).toEqual([]);
}
function future(days: number) {
  return new Date(Date.now() + days * 86400000).toISOString().slice(0, 10);
}
function payload(days: number, applianceId?: string) {
  return {
    service_slug: 'ac-repair',
    problem_description: 'Dedicated local Phase10 acceptance: cooling stops unexpectedly.',
    appliance_id: applianceId,
    preferred_date: future(days),
    preferred_start: '09:00',
    preferred_end: '12:00',
    timezone_name: 'Asia/Kolkata',
    new_address: {
      label: 'Home',
      recipient_name: 'Isolated Phase10 Customer',
      address_line1: '10 Disposable Acceptance Road',
      locality: 'Kothrud',
      city: 'Pune',
      state: 'Maharashtra',
      postal_code: '411038',
    },
  };
}
function snapshot(id: string) {
  return JSON.parse(
    execFileSync(
      path.resolve('../.venv/bin/python'),
      ['-m', 'tests.support.phase10_snapshot', id],
      { cwd: path.resolve('../backend'), encoding: 'utf8' },
    ),
  );
}
async function matched(owner: Page, tech: Page, id: string) {
  expect((await api(owner, `customer/bookings/${id}/matching`, {})).status).toBe(200);
  const inbox = await api(tech, 'technician/job-requests');
  const offer = inbox.body.find(
    (item: { preferred_date: string }) => item.preferred_date === snapshot(id).preferred_date,
  );
  expect(offer).toBeTruthy();
  expect(
    (await api(tech, `technician/job-requests/${offer.id}/decision`, { decision: 'accept' }))
      .status,
  ).toBe(200);
}
async function work(owner: Page, tech: Page, id: string) {
  for (const action of ['start_preparation', 'start_inspection'])
    expect((await api(tech, `technician/bookings/${id}/transitions`, { action })).status).toBe(200);
  const quote = await api(tech, `technician/bookings/${id}/quotes`, {
    items: [
      {
        line_type: 'labour',
        description: 'Dedicated isolated repair',
        quantity: 1,
        unit_amount_paise: 10000,
      },
    ],
    expires_at: new Date(Date.now() + 86400000).toISOString(),
  });
  expect(quote.status).toBe(200);
  const qid = quote.body.quotes.at(-1).id;
  expect(
    (await api(owner, `customer/bookings/${id}/quotes/${qid}/decision`, { decision: 'approved' }))
      .status,
  ).toBe(200);
  expect(
    (await api(tech, `technician/bookings/${id}/transitions`, { action: 'start_work' })).status,
  ).toBe(200);
}

for (const [index, width] of [320, 390, 768, 1440].entries()) {
  test(`real lifecycle, security, concurrency and full axe ${width}px`, async ({ browser }) => {
    test.setTimeout(300000);
    await new Promise((resolve) => setTimeout(resolve, 61000));
    const owner = await actor(browser, 'phase8_customer', width);
    const tech = await actor(browser, 'phase8_tech_a', width);
    const other = await actor(browser, 'phase8_other', width);
    const foreignTech = await actor(browser, 'phase8_tech_b', width);
    const admin = await actor(browser, 'admin', width);
    try {
      const appliance = await api(owner.page, 'customer/homepassport/appliances', {
        name: `Phase10 dedicated AC ${width}`,
        category: 'air_conditioner',
        brand: 'Customer entered',
        model_number: 'LOCAL10',
      });
      expect(appliance.status).toBe(201);
      const applianceId = appliance.body.id;
      await owner.page.goto('/bookings/new?service=ac-repair');
      await expect(owner.page.locator('#booking-appliance')).toBeEnabled();
      await owner.page.locator('#booking-appliance').selectOption(applianceId);
      await owner.page
        .getByLabel('What is happening?')
        .fill(payload(runOffset + 60 + index).problem_description);
      await owner.page.getByLabel('Recipient name').fill('Isolated Phase10 Customer');
      await owner.page
        .getByLabel('Address line 1', { exact: true })
        .fill('10 Disposable Acceptance Road');
      await owner.page.getByLabel('Locality / area').fill('Kothrud');
      await owner.page.getByLabel('Postal code').fill('411038');
      await owner.page.locator('#preferred-date').fill(future(runOffset + 60 + index));
      await accessible(owner.page, `create ${width}`);
      await owner.page.getByRole('button', { name: 'Review booking request', exact: true }).click();
      await owner.page
        .getByRole('button', { name: 'Confirm booking request', exact: true })
        .click();
      await expect(owner.page).toHaveURL(/\/bookings\/[a-f0-9-]{36}$/);
      const id = new URL(owner.page.url()).pathname.split('/').at(-1)!;
      await owner.page.getByRole('button', { name: 'Find Technician', exact: true }).click();
      await expect(
        owner.page.getByText('2 pending invitation(s).', { exact: false }),
      ).toBeVisible();
      await accessible(owner.page, `matching ${width}`);
      await tech.page.goto('/technician/bookings');
      await expect(
        tech.page.getByRole('button', { name: 'Accept request', exact: true }),
      ).toBeVisible();
      await accessible(tech.page, `invitation ${width}`);
      await tech.page.getByRole('button', { name: 'Accept request', exact: true }).click();
      await tech.page.getByRole('link', { name: 'Open accepted booking' }).click();
      const assigned = await api(tech.page, `technician/bookings/${id}`);
      expect(assigned.status).toBe(200);
      expect(assigned.body.assigned_technician_user_id).toBe(
        snapshot(id).assigned_technician_user_id,
      );
      expect((await api(other.page, `customer/bookings/${id}`)).status).toBe(404);
      expect(
        (
          await api(foreignTech.page, `technician/bookings/${id}/transitions`, {
            action: 'start_preparation',
          })
        ).status,
      ).toBe(404);
      expect((await api(owner.page, `admin/bookings/${id}`)).status).toBe(403);
      expect(
        (await api(tech.page, `technician/bookings/${id}/transitions`, { action: 'start_work' }))
          .status,
      ).toBe(409);
      await tech.page.getByRole('button', { name: 'Start preparation', exact: true }).click();
      await expect(tech.page.locator('#technician-progress-note')).toBeVisible();
      await tech.page
        .locator('#technician-progress-note')
        .fill('Dedicated progress: inspected cooling assembly.');
      await tech.page.getByRole('button', { name: 'Record progress update', exact: true }).click();
      await expect(
        tech.page.getByText('Dedicated progress: inspected cooling assembly.', { exact: true }),
      ).toBeVisible();
      await accessible(tech.page, `preparation progress ${width}`);
      await tech.page.getByRole('button', { name: 'Start inspection', exact: true }).click();
      const quote = await api(tech.page, `technician/bookings/${id}/quotes`, {
        items: [
          {
            line_type: 'labour',
            description: 'Dedicated repair labour',
            quantity: 1,
            unit_amount_paise: 10000,
          },
        ],
        expires_at: new Date(Date.now() + 86400000).toISOString(),
      });
      expect(quote.status).toBe(200);
      await owner.page.reload();
      await owner.page.getByRole('button', { name: 'Approve this quote', exact: true }).click();
      await expect(owner.page.getByText('Quote approved', { exact: true })).toBeVisible();
      await tech.page.reload();
      await tech.page
        .getByRole('button', { name: 'Start approved repair work', exact: true })
        .click();
      await tech.page
        .locator('#completion-note')
        .fill('Dedicated repair complete and cooling verified.');
      await accessible(tech.page, `completion form ${width}`);
      await tech.page.getByRole('button', { name: 'Mark service complete', exact: true }).click();
      await expect(
        tech.page.getByText('Awaiting the customer’s review', { exact: true }),
      ).toBeVisible();
      await owner.page.reload();
      await accessible(owner.page, `review form ${width}`);
      const confirmRequest = owner.page.waitForRequest(
        (req) =>
          req.url().endsWith(`/customer/bookings/${id}/completion-review`) &&
          req.method() === 'POST',
      );
      await owner.page.getByRole('button', { name: 'Confirm completed work', exact: true }).click();
      const request = await confirmRequest;
      await expect(owner.page.getByText('Completion confirmed', { exact: true })).toBeVisible();
      expect(
        (
          await api(
            owner.page,
            `customer/bookings/${id}/completion-review`,
            request.postDataJSON(),
            request.headers()['idempotency-key'],
          )
        ).status,
      ).toBe(200);
      const persisted = snapshot(id);
      expect(persisted.completions).toBe(1);
      expect(persisted.histories).toBe(1);
      expect(
        persisted.events.filter((e: string) => e === 'booking.completion.submitted'),
      ).toHaveLength(1);
      expect(persisted.completion_state).toBe('confirmed');
      expect(
        persisted.events.filter((e: string) => e === 'booking.completion.confirmed'),
      ).toHaveLength(1);
      expect(
        (
          await api(owner.page, `customer/homepassport/appliances/${applianceId}`)
        ).body.service_history.some((h: { booking_id: string }) => h.booking_id === id),
      ).toBe(true);
      await admin.page.goto(`/admin/bookings/${id}`);
      await expect(admin.page.getByText('Completion confirmed', { exact: true })).toBeVisible();
      await expect(
        admin.page
          .getByRole('region', { name: 'Completion and progress' })
          .getByText('Dedicated progress: inspected cooling assembly.', { exact: true }),
      ).toBeVisible();
      await accessible(admin.page, `admin completion ${width}`);

      // Separate dedicated record: two simultaneous completion requests, one winner.
      const issueBooking = await api(
        owner.page,
        'customer/bookings',
        payload(runOffset + 70 + index, applianceId),
      );
      expect(issueBooking.status).toBe(201);
      const issueId = issueBooking.body.id;
      await matched(owner.page, tech.page, issueId);
      await work(owner.page, tech.page, issueId);
      const race = await Promise.all(
        [0, 1].map(() =>
          api(tech.page, `technician/bookings/${issueId}/transitions`, {
            action: 'complete',
            note: 'Concurrent dedicated completion.',
          }),
        ),
      );
      expect(race.map((r) => r.status).sort()).toEqual([200, 409]);
      expect(snapshot(issueId).completions).toBe(1);
      expect(snapshot(issueId).histories).toBe(1);
      expect(
        snapshot(issueId).events.filter((e: string) => e === 'booking.completion.submitted'),
      ).toHaveLength(1);
      await owner.page.goto(`/bookings/${issueId}`);
      await owner.page
        .locator('#completion-review-note')
        .fill('Cooling is still failing after the dedicated repair.');
      await owner.page
        .getByRole('button', { name: 'Report unresolved issue', exact: true })
        .click();
      await expect(
        owner.page.getByText('Unresolved issue reported', { exact: true }),
      ).toBeVisible();
      await accessible(owner.page, `issue ${width}`);
      expect(
        (
          await api(owner.page, `customer/bookings/${issueId}/completion-review`, {
            decision: 'confirm',
          })
        ).status,
      ).toBe(409);
      expect(
        (
          await api(admin.page, `admin/bookings/${issueId}/cancel`, {
            reason: 'Must not silently cancel disputed work.',
          })
        ).status,
      ).toBe(409);
      expect(snapshot(issueId).disputed_histories).toBe(1);
      await admin.page.goto(`/admin/bookings/${issueId}`);
      await expect(
        admin.page.getByText('Unresolved issue reported', { exact: true }),
      ).toBeVisible();
      await accessible(admin.page, `admin issue ${width}`);

      const movable = await api(owner.page, 'customer/bookings', payload(runOffset + 80 + index));
      expect(movable.status).toBe(201);
      const moveId = movable.body.id;
      const move = {
        preferred_date: future(runOffset + 90 + index),
        preferred_start: '10:00',
        preferred_end: '12:00',
        timezone_name: 'Asia/Kolkata',
        reason: 'Dedicated reschedule acceptance.',
      };
      expect((await api(other.page, `customer/bookings/${moveId}/reschedule`, move)).status).toBe(
        404,
      );
      expect((await api(tech.page, `admin/bookings/${moveId}/reschedule`, move)).status).toBe(403);
      await owner.page.goto(`/bookings/${moveId}`);
      await owner.page.locator('#reschedule-date').fill(move.preferred_date);
      await owner.page.locator('#reschedule-start').fill('10:00');
      await owner.page.locator('#reschedule-end').fill('12:00');
      await owner.page.locator('#reschedule-reason').fill(move.reason);
      await owner.page
        .getByRole('button', { name: 'Save new preferred window', exact: true })
        .click();
      await expect(owner.page.getByText(move.reason, { exact: true })).toBeVisible();
      expect(snapshot(moveId).reschedules).toBe(1);
      await accessible(owner.page, `reschedule ${width}`);
      expect(
        (
          await api(other.page, `customer/bookings/${moveId}/cancel`, {
            reason: 'Unauthorized cancellation attempt.',
          })
        ).status,
      ).toBe(404);
      expect(
        (
          await api(foreignTech.page, `admin/bookings/${moveId}/cancel`, {
            reason: 'Unauthorized cancellation attempt.',
          })
        ).status,
      ).toBe(403);
      await owner.page.locator('#cancel-reason').fill('Dedicated authorized cancellation.');
      await owner.page.getByRole('button', { name: 'Cancel service request', exact: true }).click();
      await expect.poll(() => snapshot(moveId).status).toBe('cancelled');
      expect(snapshot(moveId).cancelled_by_role).toBe('customer');
      await admin.page.goto(`/admin/bookings/${moveId}`);
      await expect(admin.page.getByText(/Cancelled by customer/)).toBeVisible();
      await accessible(admin.page, `admin cancellation ${width}`);
    } finally {
      await Promise.all([owner, tech, other, foreignTech, admin].map((a) => a.context.close()));
    }
  });
}
