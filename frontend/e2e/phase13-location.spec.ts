import { test, expect, type Browser, type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { randomUUID } from 'node:crypto';
import AxeBuilder from '@axe-core/playwright';

// Strict-TLS real BFF/API/PostgreSQL acceptance. Certificate validation is never
// bypassed. Test coordinates exercise validation, not real GPS.
test.beforeEach(() =>
  test.skip(
    process.env.FIXNEAR_E2E_PHASE13 !== '1',
    'Requires explicitly isolated real-local Phase13 harness',
  ),
);
const origin = 'https://localhost:3443';
async function actor(browser: Browser, role: string) {
  const context = await browser.newContext({
    baseURL: origin,
    ignoreHTTPSErrors: false,
    viewport: { width: 390, height: 900 },
  });
  const tokens = JSON.parse(readFileSync(process.env.FIXNEAR_PHASE13_TOKEN_FILE!, 'utf8'));
  await context.addCookies([
    {
      name: '__Host-fixnear-access',
      value: tokens[role],
      url: origin,
      httpOnly: true,
      secure: true,
      sameSite: 'Strict',
    },
  ]);
  const page = await context.newPage();
  await page.goto('/');
  return { context, page };
}
async function api(page: Page, path: string, body?: unknown, method = 'POST') {
  return page.evaluate(
    async ({ path, body, method, key }) => {
      const session = await (await fetch('/api/auth/session')).json();
      const response = await fetch(
        `/api/backend/v1/${path}`,
        body === undefined
          ? {}
          : {
              method,
              headers: {
                'Content-Type': 'application/json',
                'X-CSRF-Token': session.csrfToken,
                'Idempotency-Key': key,
              },
              body: JSON.stringify(body),
            },
      );
      return { status: response.status, body: await response.json() };
    },
    { path, body, method, key: randomUUID() },
  );
}

test('Phase13 real scoped consent stale fixes privacy health stop and terminal cleanup', async ({
  browser,
}) => {
  test.setTimeout(120000);
  const owner = await actor(browser, 'phase8_customer');
  const tech = await actor(browser, 'phase8_tech_a');
  const stranger = await actor(browser, 'phase8_other');
  const admin = await actor(browser, 'admin');
  try {
    const response = await api(owner.page, 'customer/bookings', {
      service_slug: 'ac-repair',
      problem_description: 'Phase13 isolated location acceptance.',
      preferred_date: new Date(Date.now() + 9900 * 86400000).toISOString().slice(0, 10),
      preferred_start: '09:00',
      preferred_end: '11:00',
      new_address: {
        label: 'Home',
        recipient_name: 'Acceptance owner',
        address_line1: '13 Disposable Location Road',
        locality: 'Kothrud',
        city: 'Pune',
        state: 'Maharashtra',
        postal_code: '411038',
      },
    });
    expect(response.status).toBe(201);
    const bid = response.body.id;
    const eligible = await api(admin.page, `admin/bookings/${bid}/eligible-technicians`);
    expect(eligible.status).toBe(200);
    const a = eligible.body.find(
      (row: { display_name: string }) => row.display_name === 'phase8_tech_a',
    );
    expect(a).toBeTruthy();
    expect(
      (
        await api(admin.page, `admin/bookings/${bid}/assign`, {
          technician_user_id: a.user_id,
          note: 'Phase13 authorized location test assignment.',
        })
      ).status,
    ).toBe(200);
    expect((await api(tech.page, `technician/bookings/${bid}`)).body.address).toBeNull();
    const path = `technician/bookings/${bid}/location-sharing`;
    expect((await api(tech.page, path, { state: 'enabled' }, 'PUT')).status).toBe(404);
    expect(
      (
        await api(tech.page, `technician/bookings/${bid}/assignment-decision`, {
          decision: 'accept',
        })
      ).status,
    ).toBe(200);
    expect((await api(tech.page, path, { state: 'enabled' }, 'PUT')).status).toBe(200);
    const point = {
      latitude: 18.5123456,
      longitude: 73.8512345,
      accuracy_meters: 20,
      captured_at: new Date().toISOString(),
    };
    expect(
      (
        await api(tech.page, `${path}/location`, {
          ...point,
          captured_at: new Date(Date.now() - 120000).toISOString(),
        })
      ).status,
    ).toBe(422);
    const fresh = await api(tech.page, `${path}/location`, {
      ...point,
      captured_at: new Date().toISOString(),
    });
    expect(fresh.status).toBe(200);
    expect(fresh.body.latitude).toBe(18.5123);
    expect((await api(stranger.page, `customer/bookings/${bid}/technician-location`)).status).toBe(
      404,
    );
    expect((await api(tech.page, 'admin/location-health')).status).toBe(403);
    expect(
      (await api(owner.page, `customer/bookings/${bid}/technician-location`)).body.freshness,
    ).toBe('fresh');
    await admin.page.goto(`/admin/bookings/${bid}`);
    const controls = admin.page.getByRole('region', { name: 'Location service operations' });
    await controls.getByRole('button', { name: 'Check location service health' }).click();
    await expect(controls.getByText(/Stale enabled records:/)).toBeVisible();
    for (const width of [320, 390, 768, 1440]) {
      await admin.page.setViewportSize({ width, height: 900 });
      expect(
        await admin.page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
      ).toBe(true);
      expect(
        (
          await new AxeBuilder({ page: admin.page })
            .include('[aria-label="Location service operations"]')
            .analyze()
        ).violations,
      ).toEqual([]);
    }
    await controls
      .getByLabel('Reason for stopping location sharing')
      .fill('Customer requested immediate privacy revocation.');
    await controls
      .getByRole('button', { name: 'Stop booking sharing and clear coordinates' })
      .click();
    await expect(controls.getByRole('status')).toContainText('Sharing stopped');
    const cleared = await api(owner.page, `customer/bookings/${bid}/technician-location`);
    expect(cleared.body.state).toBe('stopped');
    expect(cleared.body.latitude).toBeNull();
    expect((await api(tech.page, `${path}/location`, point)).status).toBe(409);
    expect(
      (
        await api(owner.page, `customer/bookings/${bid}/cancel`, {
          reason: 'Phase13 isolated acceptance cleanup cancellation.',
        })
      ).status,
    ).toBe(200);
    expect((await api(tech.page, path, { state: 'enabled' }, 'PUT')).status).toBe(404);
  } finally {
    await Promise.all([owner, tech, stranger, admin].map((x) => x.context.close()));
  }
});

for (const width of [320, 390, 768, 1440]) {
  test(`Phase13 account presence consent offline and axe at ${width}`, async ({ browser }) => {
    const tech = await actor(browser, 'phase8_tech_a');
    try {
      await tech.page.setViewportSize({ width, height: 900 });
      await tech.page.goto('/technician/presence');
      await expect(tech.page.getByRole('heading', { name: 'Account availability' })).toBeVisible();
      await tech.page.getByRole('button', { name: 'Go offline', exact: true }).click();
      await expect(tech.page.getByRole('status')).toContainText('Account: offline');
      await tech.page.getByRole('button', { name: 'Go online for 10 minutes' }).click();
      await expect(tech.page.getByRole('status')).toContainText('Account: online');
      await expect(tech.page.getByRole('status')).toContainText('expires');
      await tech.page.reload();
      await expect(tech.page.getByRole('status')).toContainText('Account: online');
      await tech.page.getByRole('button', { name: 'Go offline', exact: true }).click();
      await expect(tech.page.getByRole('status')).toContainText('Account: offline');
      expect(
        await tech.page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
      ).toBe(true);
      expect(
        (
          await new AxeBuilder({ page: tech.page })
            .withTags(['wcag2a', 'wcag2aa', 'wcag21aa'])
            .analyze()
        ).violations,
      ).toEqual([]);
    } finally {
      await tech.context.close();
    }
  });
}
