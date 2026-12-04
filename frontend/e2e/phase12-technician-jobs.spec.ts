import { test, expect, type Browser, type Page } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { readFileSync } from 'node:fs';
import { randomUUID } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import path from 'node:path';

// Real-local acceptance only. No interception, fabricated notifications or TLS bypass.
const origin = 'https://localhost:3443';
test.use({ baseURL: origin, ignoreHTTPSErrors: false });
test.describe.configure({ mode: 'serial' });
test.beforeEach(() =>
  test.skip(
    process.env.FIXNEAR_E2E_PHASE12 !== '1',
    'Requires disposable real-local Phase 12 harness',
  ),
);

// Keep default production rate budgets enabled: isolate each multi-role scenario
// in a new limiter window instead of raising limits or retrying assertions.
test.beforeEach(async () => {
  test.setTimeout(180000);
  await new Promise((resolve) => setTimeout(resolve, 61000));
});

async function actor(browser: Browser, role: string, width: number) {
  const context = await browser.newContext({
    baseURL: origin,
    ignoreHTTPSErrors: false,
    viewport: { width, height: 900 },
    reducedMotion: 'reduce',
  });
  const tokens = JSON.parse(readFileSync(process.env.FIXNEAR_PHASE12_TOKEN_FILE!, 'utf8'));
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
  return { context, page };
}
async function api(
  page: Page,
  endpoint: string,
  body?: unknown,
  key = randomUUID(),
  method = 'POST',
) {
  return page.evaluate(
    async ({ endpoint, body, key, method }) => {
      const { csrfToken } = await (await fetch('/api/auth/session')).json();
      const response = await fetch(
        `/api/backend/v1/${endpoint}`,
        body === undefined
          ? {}
          : {
              method,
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
    { endpoint, body, key, method },
  );
}
function payload(offset: number) {
  return {
    service_slug: 'ac-repair',
    problem_description: 'Dedicated Phase12 local live notification acceptance.',
    preferred_date: new Date(Date.now() + offset * 86400000).toISOString().slice(0, 10),
    preferred_start: '09:00',
    preferred_end: '11:00',
    new_address: {
      label: 'Home',
      recipient_name: 'Local acceptance owner',
      address_line1: '11 Disposable Acceptance Road',
      locality: 'Kothrud',
      city: 'Pune',
      state: 'Maharashtra',
      postal_code: '411038',
    },
  };
}
async function accessible(page: Page) {
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
}
for (const width of [320, 390, 768, 1440]) {
  test(`Phase12 real operational requests review reschedule reassignment privacy and axe ${width}`, async ({
    browser,
  }) => {
    test.setTimeout(180000);
    const customer = await actor(browser, 'phase8_customer', width);
    const tech = await actor(browser, 'phase8_tech_a', width);
    const replacement = await actor(browser, 'phase8_tech_b', width);
    const admin = await actor(browser, 'admin', width);
    const other = await actor(browser, 'phase8_other', width);
    try {
      const created = await api(customer.page, 'customer/bookings', payload(10000 + width));
      expect(created.status).toBe(201);
      const bid = created.body.id;
      const eligible = await api(admin.page, `admin/bookings/${bid}/eligible-technicians`);
      expect(eligible.status).toBe(200);
      const a = eligible.body.find(
        (row: { display_name: string }) => row.display_name === 'phase8_tech_a',
      );
      const b = eligible.body.find(
        (row: { display_name: string }) => row.display_name === 'phase8_tech_b',
      );
      expect(a).toBeTruthy();
      expect(b).toBeTruthy();
      expect(
        (
          await api(admin.page, `admin/bookings/${bid}/assign`, {
            technician_user_id: a.user_id,
            note: 'Phase12 authorized initial assignment.',
          })
        ).status,
      ).toBe(200);
      const hidden = await api(tech.page, `technician/bookings/${bid}`);
      expect(hidden.body.address).toBeNull();
      expect(JSON.stringify(hidden.body)).not.toContain('Disposable Acceptance Road');
      await tech.page.goto(`/technician/bookings/${bid}`);
      await tech.page.getByRole('button', { name: 'Accept assignment', exact: true }).click();
      await expect(tech.page.getByLabel('Request type')).toBeVisible();
      const inability = width === 390 || width === 1440 ? 'cannot_complete' : 'cannot_attend';
      const inabilityLabel = inability.replaceAll('_', ' ');
      await tech.page.getByLabel('Request type').selectOption(inability);
      await tech.page.getByRole('combobox', { name: /^Reason/ }).selectOption('equipment');
      await tech.page.getByLabel('Optional explanation').fill('PRIVATE_PHASE12_EQUIPMENT');
      await tech.page.getByRole('button', { name: 'Send request for admin review' }).click();
      await expect(
        tech.page.getByRole('heading', { name: `${inabilityLabel} · pending` }),
      ).toBeVisible();
      await accessible(tech.page);
      const reports = await api(tech.page, `technician/bookings/${bid}/job-reports`);
      expect(reports.body).toHaveLength(1);
      const duplicate = {
        kind: inability,
        reason_code: 'equipment',
        note: 'PRIVATE_PHASE12_EQUIPMENT',
      };
      const [r1, r2] = await Promise.all([
        api(tech.page, `technician/bookings/${bid}/job-reports`, duplicate),
        api(tech.page, `technician/bookings/${bid}/job-reports`, duplicate),
      ]);
      expect(r1.body.id).toBe(reports.body[0].id);
      expect(r2.body.id).toBe(r1.body.id);
      expect((await api(customer.page, `admin/bookings/${bid}/job-reports`)).status).toBe(403);
      expect((await api(replacement.page, `technician/bookings/${bid}/job-reports`)).status).toBe(
        404,
      );
      expect((await api(other.page, `customer/bookings/${bid}`)).status).toBe(404);
      const publicDetail = await api(customer.page, `customer/bookings/${bid}`);
      expect(JSON.stringify(publicDetail.body)).not.toContain('PRIVATE_PHASE12');
      const notifications = await api(customer.page, 'notifications');
      expect(JSON.stringify(notifications.body)).not.toContain('PRIVATE_PHASE12');
      await admin.page.goto(`/admin/bookings/${bid}`);
      const report = admin.page
        .locator('li')
        .filter({ has: admin.page.getByRole('heading', { name: `${inabilityLabel} · pending` }) });
      await report.getByLabel('Admin reason').fill('Reviewed equipment issue with technician.');
      await report.getByRole('button', { name: 'Record resolution' }).click();
      await expect(
        admin.page.getByRole('heading', { name: `${inabilityLabel} · resolved` }),
      ).toBeVisible();
      await tech.page.getByLabel('Request type').selectOption('reschedule');
      const date = new Date(Date.now() + (11000 + width) * 86400000).toISOString().slice(0, 10);
      await tech.page.getByLabel('Date', { exact: true }).fill(date);
      await tech.page.getByLabel('From', { exact: true }).fill('12:00');
      await tech.page.getByLabel('Until', { exact: true }).fill('14:00');
      await tech.page.getByRole('button', { name: 'Send request for admin review' }).click();
      await expect(tech.page.getByRole('heading', { name: 'reschedule · pending' })).toBeVisible();
      expect((await api(customer.page, `customer/bookings/${bid}`)).body.preferred_date).toBe(
        created.body.preferred_date,
      );
      await admin.page.reload();
      const proposed = admin.page
        .locator('li')
        .filter({ has: admin.page.getByRole('heading', { name: 'reschedule · pending' }) });
      await proposed
        .getByLabel('Admin reason')
        .fill('Customer and technician requested this window.');
      await proposed.getByRole('button', { name: 'Approve proposed window' }).click();
      await expect(
        admin.page.getByRole('heading', { name: 'reschedule · resolved' }),
      ).toBeVisible();
      expect((await api(customer.page, `customer/bookings/${bid}`)).body.preferred_date).toBe(date);
      await accessible(admin.page);
      expect(
        (
          await api(
            tech.page,
            `technician/bookings/${bid}/location-sharing`,
            { state: 'enabled' },
            randomUUID(),
            'PUT',
          )
        ).status,
      ).toBe(200);
      expect(
        (
          await api(tech.page, `technician/bookings/${bid}/location-sharing/location`, {
            latitude: 18.5,
            longitude: 73.8,
            accuracy_meters: 20,
            captured_at: new Date().toISOString(),
          })
        ).status,
      ).toBe(200);
      await admin.page.getByLabel('Eligible technician', { exact: true }).selectOption(b.user_id);
      await admin.page
        .getByLabel('Admin assignment reason')
        .fill('Reassign after reviewed equipment problem.');
      await admin.page
        .getByRole('button', { name: /Assign selected technician|Assign technician/, exact: true })
        .click();
      await expect
        .poll(async () => (await api(tech.page, `technician/bookings/${bid}`)).status)
        .toBe(404);
      const beforeAccept = await api(replacement.page, `technician/bookings/${bid}`);
      expect(beforeAccept.body.address).toBeNull();
      expect((await api(tech.page, `technician/bookings/${bid}/location-sharing`)).status).toBe(
        404,
      );
      await replacement.page.goto(`/technician/bookings/${bid}`);
      await replacement.page
        .getByRole('button', { name: 'Accept assignment', exact: true })
        .click();
      await expect(replacement.page.getByLabel('Request type')).toBeVisible();
      expect((await api(replacement.page, `technician/bookings/${bid}/job-reports`)).body).toEqual(
        [],
      );
      const location = await api(customer.page, `customer/bookings/${bid}/technician-location`);
      expect(location.status).toBe(200);
      expect(location.body.freshness).toBe('unavailable');
      expect(location.body.latitude).toBeNull();
      await accessible(replacement.page);
      await admin.page.goto('/admin/technician-job-management');
      await expect(
        admin.page.getByRole('heading', { name: 'Pending technician requests' }),
      ).toBeVisible();
      await accessible(admin.page);
      await customer.page.goto(`/bookings/${bid}`);
      await expect(customer.page.getByRole('heading', { name: /booking/i }).first()).toBeVisible();
      await accessible(customer.page);
    } finally {
      await Promise.all([customer, tech, replacement, admin, other].map((x) => x.context.close()));
    }
  });
}

test('Phase12 structured invitation rejection history idempotency and notification privacy', async ({
  browser,
}) => {
  test.setTimeout(180000);
  const owner = await actor(browser, 'phase8_customer', 390);
  const tech = await actor(browser, 'phase8_tech_a', 390);
  const other = await actor(browser, 'phase8_tech_b', 390);
  try {
    const created = await api(owner.page, 'customer/bookings', payload(9991));
    expect(created.status).toBe(201);
    const bid = created.body.id;
    expect((await api(owner.page, `customer/bookings/${bid}/matching`, {})).status).toBe(200);
    const offers = await api(tech.page, 'technician/job-requests');
    expect(offers.status).toBe(200);
    const offer = offers.body.find(
      (row: { preferred_date: string }) => row.preferred_date === created.body.preferred_date,
    );
    expect(offer).toBeTruthy();
    expect(JSON.stringify(offer)).not.toContain('Disposable Acceptance Road');
    await tech.page.goto('/technician/bookings');
    const card = tech.page
      .locator('li')
      .filter({ has: tech.page.locator(`#decline-reason-${offer.id}`) });
    await card.getByLabel('Reason if declining').selectOption('equipment');
    const privateNote = `PRIVATE_INVITATION_EXPLANATION_${offer.id}`;
    await card.getByLabel('Optional private explanation').fill(privateNote);
    await card.getByRole('button', { name: 'Decline request', exact: true }).click();
    await tech.page.getByRole('checkbox', { name: 'Show invitation history' }).check();
    const historicalCard = tech.page
      .locator('li')
      .filter({ hasText: `Your explanation: ${privateNote}` });
    await expect(historicalCard).toHaveCount(1);
    await expect(historicalCard.getByText('Declined: equipment', { exact: true })).toBeVisible();
    await expect(
      historicalCard.getByText(`Your explanation: ${privateNote}`, { exact: true }),
    ).toBeVisible();
    await accessible(tech.page);
    const history = await api(tech.page, 'technician/job-requests/history');
    expect(history.body.find((row: { id: string }) => row.id === offer.id).state).toBe('declined');
    const foreignHistory = await api(other.page, 'technician/job-requests/history');
    expect(JSON.stringify(foreignHistory.body)).not.toContain('PRIVATE_INVITATION_EXPLANATION');
    const detail = await api(owner.page, `customer/bookings/${bid}`);
    expect(JSON.stringify(detail.body)).not.toContain('PRIVATE_INVITATION_EXPLANATION');
    const inbox = await api(owner.page, 'notifications');
    expect(inbox.status).toBe(200);
    expect(JSON.stringify(inbox.body)).not.toContain('PRIVATE_INVITATION_EXPLANATION');
    expect(
      inbox.body.items.some((row: { title: string }) => row.title === 'Invitation declined'),
    ).toBe(true);
  } finally {
    await Promise.all([owner, tech, other].map((x) => x.context.close()));
  }
});

test('Phase12 expired invitation cannot be accepted through BFF and history stays private', async ({
  browser,
}) => {
  test.setTimeout(180000);
  const owner = await actor(browser, 'phase8_customer', 390);
  const tech = await actor(browser, 'phase8_tech_a', 390);
  try {
    const created = await api(owner.page, 'customer/bookings', payload(9992));
    expect(created.status).toBe(201);
    const bid = created.body.id;
    expect((await api(owner.page, `customer/bookings/${bid}/matching`, {})).status).toBe(200);
    const offers = await api(tech.page, 'technician/job-requests');
    expect(offers.status).toBe(200);
    const offer = offers.body.find(
      (row: { preferred_date: string }) => row.preferred_date === created.body.preferred_date,
    );
    expect(offer).toBeTruthy();
    execFileSync(
      path.resolve('../.venv/bin/python'),
      ['-m', 'tests.support.phase12_expire_offer', bid],
      { cwd: path.resolve('../backend') },
    );
    const rejected = await api(tech.page, `technician/job-requests/${offer.id}/decision`, {
      decision: 'accept',
    });
    expect(rejected.status).toBe(409);
    expect((await api(tech.page, `technician/bookings/${bid}`)).status).toBe(404);
    const history = await api(tech.page, 'technician/job-requests/history');
    expect(history.body.find((row: { id: string }) => row.id === offer.id).state).toBe('expired');
    expect(JSON.stringify(history.body)).not.toContain('Disposable Acceptance Road');
    await tech.page.goto('/technician/bookings');
    await tech.page.getByRole('checkbox', { name: 'Show invitation history' }).check();
    const card = tech.page.locator('li').filter({ hasText: created.body.preferred_date });
    await expect(card.getByText('Status: expired', { exact: true })).toBeVisible();
    await expect(card.getByRole('button', { name: 'Accept request', exact: true })).toHaveCount(0);
    expect((await api(owner.page, `customer/bookings/${bid}/matching`)).body.state).toBe('expired');
  } finally {
    await Promise.all([owner, tech].map((x) => x.context.close()));
  }
});
