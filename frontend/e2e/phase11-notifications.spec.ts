import { test, expect, type Browser, type Page } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { readFileSync } from 'node:fs';
import { randomUUID } from 'node:crypto';

// Real-local acceptance only. No interception, fabricated notifications or TLS bypass.
const origin = 'https://localhost:3443';
test.use({ baseURL: origin, ignoreHTTPSErrors: false });
test.describe.configure({ mode: 'serial' });
test.beforeEach(() =>
  test.skip(
    process.env.FIXNEAR_E2E_PHASE11 !== '1',
    'Requires disposable real-local Phase 11 harness',
  ),
);

async function actor(browser: Browser, role: string, width: number) {
  const context = await browser.newContext({
    baseURL: origin,
    ignoreHTTPSErrors: false,
    viewport: { width, height: 900 },
    reducedMotion: 'reduce',
  });
  const tokens = JSON.parse(readFileSync(process.env.FIXNEAR_PHASE11_TOKEN_FILE!, 'utf8'));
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
  return { context, page: await context.newPage() };
}
async function api(page: Page, endpoint: string, body?: unknown) {
  return page.evaluate(
    async ({ endpoint, body, key }) => {
      const { csrfToken } = await (await fetch('/api/auth/session')).json();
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
    { endpoint, body, key: randomUUID() },
  );
}
function payload(offset: number) {
  return {
    service_slug: 'ac-repair',
    problem_description: 'Dedicated Phase11 local live notification acceptance.',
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
  test(`real persisted live notifications, read state, reconnect and all-role accessibility at ${width}`, async ({
    browser,
  }) => {
    test.setTimeout(120000);
    const owner = await actor(browser, 'phase8_customer', width);
    const admin = await actor(browser, 'admin', width);
    const tech = await actor(browser, 'phase8_tech_a', width);
    try {
      await owner.page.goto('/dashboard/notifications');
      await expect(
        owner.page.getByRole('heading', { name: 'Notifications', exact: true }),
      ).toBeVisible();
      await expect(owner.page.getByText('Live updates connected', { exact: true })).toBeVisible({
        timeout: 20000,
      });
      // Streaming bytes arrive before the six-second bounded connection closes.
      const firstFrame = await owner.page.evaluate(async () => {
        const started = Date.now();
        const controller = new AbortController();
        const response = await fetch('/api/backend/v1/notifications/stream', {
          signal: controller.signal,
        });
        const reader = response.body!.getReader();
        let text = '';
        while (!text.includes('event: sync')) {
          const part = await reader.read();
          if (part.done) break;
          text += new TextDecoder().decode(part.value);
        }
        controller.abort();
        return { status: response.status, text, elapsed: Date.now() - started };
      });
      expect(firstFrame.status).toBe(200);
      expect(firstFrame.text).toContain('event: sync');
      expect(firstFrame.elapsed).toBeLessThan(5000);
      expect(firstFrame.text).not.toContain('Disposable Acceptance Road');
      const created = await api(owner.page, 'customer/bookings', payload(3300 + width));
      expect(created.status).toBe(201);
      const id = created.body.id;
      // No click on Refresh: durable state must reach the already-open inbox.
      await expect(owner.page.locator(`a[href="/bookings/${id}"]`)).toBeVisible({ timeout: 20000 });
      await owner.page.getByRole('button', { name: 'Mark all read', exact: true }).click();
      await expect(owner.page.getByText('0 unread', { exact: true })).toBeVisible({
        timeout: 10000,
      });
      await owner.page.reload();
      await expect(owner.page.getByText('0 unread', { exact: true })).toBeVisible();
      await accessible(owner.page);
      await admin.page.goto('/admin/notifications');
      await expect(admin.page.locator(`a[href="/admin/bookings/${id}"]`)).toBeVisible({
        timeout: 20000,
      });
      await accessible(admin.page);
      await tech.page.goto('/technician/notifications');
      await expect(
        tech.page.getByRole('heading', { name: 'Notifications', exact: true }),
      ).toBeVisible();
      expect(
        (await api(tech.page, 'notifications')).body.items.some(
          (item: { action_path: string }) => item.action_path === `/bookings/${id}`,
        ),
      ).toBe(false);
      await accessible(tech.page);
      const matching = await api(owner.page, `customer/bookings/${id}/matching`, {});
      expect(matching.status).toBe(200);
      await expect(
        tech.page.getByRole('heading', { name: 'New booking invitation', exact: true }).first(),
      ).toBeVisible({ timeout: 20000 });
      await expect(tech.page.locator('a[href="/technician/bookings"]').last()).toBeVisible();
      await owner.page.goto(`/bookings/${id}`);
      await expect(
        owner.page.getByRole('heading', { name: 'Request history', exact: true }),
      ).toBeVisible();
      // Automatic refetch must not discard a typed cancellation reason.
      const draft = owner.page.locator('#cancel-reason');
      {
        await draft.fill('Keep this unsent local cancellation draft.');
        await owner.page.waitForTimeout(9000);
        await expect(draft).toHaveValue('Keep this unsent local cancellation draft.');
      }
      await accessible(owner.page);
    } finally {
      await owner.context.close();
      await admin.context.close();
      await tech.context.close();
    }
  });
}

test('periodic refresh recovers committed updates when EventSource is unavailable', async ({
  browser,
}) => {
  test.setTimeout(60000);
  const inbox = await actor(browser, 'phase8_customer', 390);
  const writer = await actor(browser, 'phase8_customer', 390);
  try {
    // Exercise a missing browser capability, not a replacement API response.
    await inbox.context.addInitScript(() => {
      Object.defineProperty(window, 'EventSource', { value: undefined });
    });
    await inbox.page.goto('/dashboard/notifications');
    await expect(
      inbox.page.getByText('Live transport unavailable · periodic refresh active', { exact: true }),
    ).toBeVisible();
    await writer.page.goto('/dashboard/notifications');
    const created = await api(writer.page, 'customer/bookings', payload(5200));
    expect(created.status).toBe(201);
    await expect(inbox.page.locator(`a[href="/bookings/${created.body.id}"]`)).toBeVisible({
      timeout: 22000,
    });
    await accessible(inbox.page);
  } finally {
    await inbox.context.close();
    await writer.context.close();
  }
});
