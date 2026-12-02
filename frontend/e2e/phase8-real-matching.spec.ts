import { test, expect, type Browser, type BrowserContext, type Page } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { readFileSync, writeFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import path from 'node:path';

// No route interception. Only the guarded offline identity/eligibility harness
// is seeded. Every booking, matching round and decision uses the actual BFF/API.
test.use({ baseURL: 'https://localhost:3443', ignoreHTTPSErrors: false });
test.beforeEach(() => {
  test.skip(process.env.FIXNEAR_E2E_PHASE8 !== '1', 'Requires disposable migrated Phase8 harness');
});

type Offer = { id: string; city: string; [key: string]: unknown };
type DBRecord = {
  booking_id: string;
  status: string;
  assigned_technician_user_id: string | null;
  matching_state: string;
  address_persisted: boolean;
  offers: { id: string; technician_user_id: string; state: string; responded: boolean }[];
  events: string[];
};
const origin = 'https://localhost:3443';
const address = '88 Isolated Phase8 Acceptance Lane';
function future(days: number) {
  return new Date(Date.now() + days * 86400000).toISOString().slice(0, 10);
}
async function actor(browser: Browser, name: string, width: number) {
  const context = await browser.newContext({
    baseURL: origin,
    ignoreHTTPSErrors: false,
    viewport: { width, height: 900 },
    reducedMotion: 'reduce',
  });
  const tokens = JSON.parse(readFileSync(process.env.FIXNEAR_PHASE8_TOKEN_FILE!, 'utf8')) as Record<
    string,
    string
  >;
  await context.addCookies([
    {
      name: '__Host-fixnear-access',
      value: tokens[name],
      url: origin,
      secure: true,
      httpOnly: true,
      sameSite: 'Strict',
    },
  ]);
  const page = await context.newPage();
  await page.goto('/');
  return { context, page };
}
async function api(page: Page, endpoint: string, body?: unknown, key = randomUUID()) {
  return page.evaluate(
    async ({ endpoint, body, key }) => {
      const session = await fetch('/api/auth/session');
      if (!session.ok) throw new Error(`Real session bootstrap failed: ${session.status}`);
      const { csrfToken } = (await session.json()) as { csrfToken: string };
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
function db(ids: string[]): DBRecord[] {
  return JSON.parse(
    execFileSync(
      path.resolve('../.venv/bin/python'),
      ['-m', 'tests.support.phase8_snapshot', ...ids],
      { cwd: path.resolve('../backend'), encoding: 'utf8' },
    ),
  ) as DBRecord[];
}
async function accessible(page: Page, label: string) {
  await expect(page).toHaveTitle(/FixNear/);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), label).toBe(
    true,
  );
  // Full default axe rule set: no rules/tags excluded or disabled.
  expect((await new AxeBuilder({ page }).analyze()).violations, label).toEqual([]);
}
function payload(day: number) {
  return {
    service_slug: 'ac-repair',
    problem_description: 'Isolated acceptance request: cooling is not working reliably.',
    preferred_date: future(day),
    preferred_start: '09:00:00',
    preferred_end: '12:00:00',
    timezone_name: 'Asia/Kolkata',
    new_address: {
      label: 'Isolated acceptance',
      recipient_name: 'Isolated Customer',
      address_line1: address,
      locality: 'Kothrud',
      city: 'Pune',
      state: 'Maharashtra',
      postal_code: '411038',
      contact_phone: '+919876543210',
    },
  };
}
async function create(page: Page, day: number) {
  const response = await api(page, 'customer/bookings', payload(day));
  expect(response.status, JSON.stringify(response.body)).toBe(201);
  return response.body.id as string;
}
async function offers(page: Page): Promise<Offer[]> {
  const response = await api(page, 'technician/job-requests');
  expect(response.status).toBe(200);
  return response.body as Offer[];
}

for (const [index, width] of [320, 390, 768, 1440].entries()) {
  test(`@phase8 real booking review matching decline accept privacy and axe at ${width}px`, async ({
    browser,
  }) => {
    const customer = await actor(browser, 'phase8_customer', width);
    const a = await actor(browser, 'phase8_tech_a', width);
    const b = await actor(browser, 'phase8_tech_b', width);
    const other = await actor(browser, 'phase8_other', width);
    const contexts: BrowserContext[] = [customer.context, a.context, b.context, other.context];
    try {
      const page = customer.page;
      let createRequests = 0;
      page.on('request', (request) => {
        if (
          new URL(request.url()).pathname === '/api/backend/v1/customer/bookings' &&
          request.method() === 'POST'
        )
          createRequests += 1;
      });
      await page.goto('/bookings/new?service=ac-repair');
      await expect(page.getByLabel('Active service guide')).toHaveValue('ac-repair');
      await page.getByLabel('What is happening?').fill(payload(14 + index).problem_description);
      await page.getByLabel('Recipient name').fill('Isolated Customer');
      await page.getByLabel('Address line 1', { exact: true }).fill(address);
      await page.getByLabel('Locality / area').fill('Kothrud');
      await page.getByLabel('Postal code').fill('411038');
      await page.locator('#preferred-date').fill(future(14 + index));
      await accessible(page, `manual booking ${width}`);
      await page.getByRole('button', { name: 'Review booking request', exact: true }).click();
      await expect(
        page.getByRole('heading', { name: 'Review your booking request.' }),
      ).toBeVisible();
      expect(createRequests).toBe(0);
      await accessible(page, `review ${width}`);
      await page.getByRole('button', { name: 'Confirm booking request', exact: true }).click();
      await expect(page).toHaveURL(/\/bookings\/[0-9a-f-]{36}$/);
      const id = new URL(page.url()).pathname.split('/').at(-1)!;
      expect(createRequests).toBe(1);
      const created = db([id])[0];
      expect(created.status).toBe('requested');
      expect(created.address_persisted).toBe(true);
      expect(created.offers).toHaveLength(0);
      expect(created.assigned_technician_user_id).toBeNull();
      expect((await api(a.page, `technician/bookings/${id}`)).status).toBe(404);
      expect((await api(other.page, `customer/bookings/${id}`)).status).toBe(404);
      await expect(
        page.getByRole('button', { name: 'Find Technician', exact: true }),
      ).toBeVisible();
      await page.getByRole('button', { name: 'Find Technician', exact: true }).click();
      await expect(page.getByText('2 pending invitation(s).', { exact: false })).toBeVisible();
      const pending = db([id])[0];
      expect(pending.matching_state).toBe('offers_pending');
      expect(pending.offers).toHaveLength(2);
      expect(pending.offers.every((o) => o.state === 'pending')).toBe(true);
      const ownA = await offers(a.page);
      const ownB = await offers(b.page);
      for (const response of [ownA, ownB]) {
        expect(response).toHaveLength(1);
        for (const field of [
          'booking_id',
          'address',
          'address_line1',
          'contact_phone',
          'latitude',
          'longitude',
          'problem_description',
          'customer_user_id',
          'recipient_name',
          'postal_code',
        ])
          expect(response[0]).not.toHaveProperty(field);
        expect(JSON.stringify(response)).not.toContain(address);
      }
      await accessible(page, `pending matching ${width}`);
      await page.screenshot({
        path: `../docs/phase8-evidence/real-matching-${width}.png`,
        fullPage: true,
      });
      await a.page.goto('/technician/bookings');
      await expect(
        a.page.getByRole('button', { name: 'Decline request', exact: true }),
      ).toBeVisible();
      await accessible(a.page, `invitation ${width}`);
      await a.page.screenshot({
        path: `../docs/phase8-evidence/real-invitation-${width}.png`,
        fullPage: true,
      });
      await expect(a.page.getByText(address, { exact: false })).toHaveCount(0);
      await a.page.getByRole('button', { name: 'Decline request', exact: true }).click();
      await expect(a.page.getByText('Invitation declined.', { exact: false })).toBeVisible();
      const declined = db([id])[0];
      expect(declined.offers.find((o) => o.id === ownA[0].id)).toMatchObject({
        state: 'declined',
        responded: true,
      });
      await b.page.goto('/technician/bookings');
      await expect(
        b.page.getByRole('button', { name: 'Accept request', exact: true }),
      ).toBeVisible();
      await accessible(b.page, `acceptance controls ${width}`);
      await b.page.getByRole('button', { name: 'Accept request', exact: true }).click();
      await expect(b.page.getByRole('link', { name: 'Open accepted booking' })).toBeVisible();
      await b.page.getByRole('link', { name: 'Open accepted booking' }).click();
      await expect(b.page.getByText(address, { exact: false })).toBeVisible();
      await accessible(b.page, `authorized detail ${width}`);
      const accepted = db([id])[0];
      expect(accepted.status).toBe('accepted');
      expect(accepted.matching_state).toBe('accepted');
      const offerB = accepted.offers.find((o) => o.id === ownB[0].id)!;
      expect(offerB).toMatchObject({ state: 'accepted', responded: true });
      expect(accepted.assigned_technician_user_id).toBe(offerB.technician_user_id);
      expect(accepted.events).toContain('booking.assignment.accepted');
      expect((await api(a.page, `technician/bookings/${id}`)).status).toBe(404);
      expect((await api(other.page, `customer/bookings/${id}`)).status).toBe(404);
      const authorized = await api(b.page, `technician/bookings/${id}`);
      expect(authorized.status).toBe(200);
      expect(authorized.body.address.address_line1).toBe(address);
      await page.getByRole('button', { name: 'Refresh matching status' }).click();
      await expect(page.getByText('Technician accepted', { exact: true })).toBeVisible();
      writeFileSync(
        `../docs/phase8-evidence/real-flow-${width}.json`,
        JSON.stringify(
          {
            width,
            stages: { created, pending, declined, accepted },
            checks: {
              real_session_csrf: true,
              no_api_interception: true,
              strict_tls: true,
              full_axe_rules: true,
              preassignment_privacy: true,
              rejected_technician_privacy: true,
              foreign_customer_privacy: true,
              accepted_technician_detail: true,
            },
          },
          null,
          2,
        ),
      );
    } finally {
      await Promise.all(contexts.map((context) => context.close()));
    }
  });
}

for (const sameTechnician of [false, true]) {
  test(`@phase8 real concurrent BFF accepts ${sameTechnician ? 'overlapping bookings' : 'same booking'}`, async ({
    browser,
  }) => {
    const customer = await actor(browser, 'phase8_customer', 390);
    const a = await actor(browser, 'phase8_tech_a', 390);
    const b = await actor(browser, sameTechnician ? 'phase8_tech_a' : 'phase8_tech_b', 390);
    try {
      const day = sameTechnician ? 31 : 30;
      const first = await create(customer.page, day);
      const second = sameTechnician ? await create(customer.page, day) : first;
      for (const id of [...new Set([first, second])])
        expect((await api(customer.page, `customer/bookings/${id}/matching`, {})).status).toBe(200);
      const before = db([...new Set([first, second])]);
      const forActor = async (page: Page, id: string) => {
        const available = await offers(page);
        const offer = available.find((o) =>
          before.find((r) => r.booking_id === id)!.offers.some((row) => row.id === o.id),
        );
        expect(offer).toBeTruthy();
        return offer!.id;
      };
      const firstOffer = await forActor(a.page, first);
      const secondOffer = await forActor(b.page, second);
      const decisions = await Promise.all([
        api(a.page, `technician/job-requests/${firstOffer}/decision`, { decision: 'accept' }),
        api(b.page, `technician/job-requests/${secondOffer}/decision`, { decision: 'accept' }),
      ]);
      expect(decisions.map((r) => r.status).sort()).toEqual([200, 409]);
      const after = db([...new Set([first, second])]);
      expect(after.filter((r) => r.status === 'accepted')).toHaveLength(1);
      expect(after.flatMap((r) => r.offers).filter((o) => o.state === 'accepted')).toHaveLength(1);
      writeFileSync(
        `../docs/phase8-evidence/real-race-${sameTechnician ? 'overlap' : 'booking'}.json`,
        JSON.stringify({ statuses: decisions.map((r) => r.status), before, after }, null, 2),
      );
    } finally {
      await Promise.all([customer.context.close(), a.context.close(), b.context.close()]);
    }
  });
}
