import { authorizeTestWorkspace } from './fixtures/customer-dashboard';
import { expect, test } from '@playwright/test';
test.beforeEach(async ({ page }) => {
  await authorizeTestWorkspace(page);
});
import AxeBuilder from '@axe-core/playwright';

const routes = [
  '/',
  '/login',
  '/dashboard/profile',
  '/technician/manage',
  '/admin/operations',
  '/admin/notification-deliveries',
];
const viewports = [
  { width: 320, height: 740 },
  { width: 390, height: 844 },
  { width: 430, height: 932 },
  { width: 768, height: 1024 },
  { width: 1280, height: 800 },
  { width: 1920, height: 1080 },
];

for (const viewport of viewports) {
  test(`shared workspaces fit ${viewport.width}px with readable controls`, async ({ page }) => {
    test.setTimeout(60000);
    await page.setViewportSize(viewport);
    await page.emulateMedia({ reducedMotion: 'reduce' });
    for (const route of [
      ...routes,
      '/bookings/new',
      '/dashboard/documents',
      '/dashboard/support',
    ]) {
      await page.goto(route);
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1),
        route,
      ).toBe(true);
      const undersized = await page
        .locator(
          'input:not([type="checkbox"]):not([type="radio"]):not([type="hidden"]), select, textarea',
        )
        .evaluateAll(
          (elements) =>
            elements.filter(
              (element) =>
                element.getClientRects().length &&
                Number.parseFloat(getComputedStyle(element).fontSize) < 16,
            ).length,
        );
      expect(undersized, `16px fields on ${route}`).toBe(0);
    }
  });
}

for (const width of [390, 1440]) {
  for (const route of routes) {
    test(`WCAG automated scan ${route} at ${width}px`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.emulateMedia({ reducedMotion: 'reduce' });
      await page.goto(route);
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
      // Wait for deterministic disconnected/loaded API state, not transient skeletons.
      await expect(page.getByRole('status').filter({ hasText: /Loading|Checking/ })).toHaveCount(0);
      // Next may finish streamed metadata after the visible body. Assert that
      // the document title is present before scanning the settled page.
      await expect(page).toHaveTitle(/\S+/);
      const results = await new AxeBuilder({ page })
        .withTags(['wcag2a', 'wcag2aa', 'wcag21aa'])
        .analyze();
      expect(
        results.violations,
        JSON.stringify(
          results.violations.map((item) => ({
            id: item.id,
            targets: item.nodes.map((node) => node.target),
          })),
        ),
      ).toEqual([]);
    });
  }
}

test('FAQ uses keyboard disclosures and states approval limits honestly', async ({ page }) => {
  await page.goto('/');
  const question = page
    .locator('summary')
    .filter({ hasText: 'Can repair work start without my approval?' });
  await question.focus();
  await page.keyboard.press('Enter');
  await expect(
    page.getByText(/Paid repair work requires approval of the current PriceLock quote/),
  ).toBeVisible();
  await page.keyboard.press('Enter');
  await expect(
    page.getByText(/Paid repair work requires approval of the current PriceLock quote/),
  ).toBeHidden();
});

for (const role of ['dashboard', 'technician']) {
  test(`${role} drawer contains keyboard focus and restores it on Escape`, async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 740 });
    await page.goto(role === 'technician' ? '/technician/preview' : `/${role}`);
    const trigger = page.getByRole('button', { name: `Open ${role} navigation` });
    await trigger.click();
    const dialog = page.getByRole('dialog');
    await expect(dialog).toBeVisible();
    await expect(dialog.getByRole('button', { name: `Close ${role} navigation` })).toBeFocused();
    await page.keyboard.press('Shift+Tab');
    expect(await dialog.evaluate((element) => element.contains(document.activeElement))).toBe(true);
    await page.keyboard.press('Tab');
    await expect(dialog.getByRole('button', { name: `Close ${role} navigation` })).toBeFocused();
    await page.keyboard.press('Escape');
    await expect(dialog).toHaveCount(0);
    await expect(trigger).toBeFocused();
  });
}

test('admin disclosure closes on Escape and restores focus', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 740 });
  await page.goto('/admin/operations');
  const trigger = page.getByRole('button', { name: 'Toggle admin navigation' });
  await trigger.click();
  await expect(page.locator('#admin-mobile-nav')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.locator('#admin-mobile-nav')).toHaveCount(0);
  await expect(trigger).toBeFocused();
});

test('delivery retry requires modal confirmation; Escape sends nothing', async ({ page }) => {
  const id = 'b8000000-0000-4000-8000-000000000001';
  let posts = 0;
  const job = {
    id,
    category: 'booking',
    channel: 'in_app',
    state: 'permanently_failed',
    simulated: false,
    event_reference: 'Event fixture',
    recipient_reference: 'Private recipient reference',
    attempt_count: 3,
    max_attempts: 3,
    created_at: '2026-11-28T12:00:00Z',
    last_attempt_at: null,
    next_attempt_at: null,
    failure_reason: 'Fixture failure',
    attempts: [],
  };
  await page.route('**/api/auth/session', (route) =>
    route.fulfill({ json: { csrfToken: 'c'.repeat(43) } }),
  );
  await page.route('**/api/backend/v1/**', (route) => {
    const request = route.request();
    if (request.method() === 'POST') {
      posts++;
      return route.fulfill({ json: job });
    }
    if (new URL(request.url()).pathname.endsWith(id)) return route.fulfill({ json: job });
    return route.fulfill({ json: { items: [job], total: 1, limit: 25, offset: 0 } });
  });
  await page.goto('/admin/notification-deliveries');
  const trigger = page.getByRole('button', { name: 'Retry (audited)', exact: true });
  await trigger.click();
  const dialog = page.getByRole('dialog', { name: 'Retry this delivery?' });
  await expect(dialog).toBeVisible();
  await expect(dialog.getByRole('button', { name: 'Close dialog' })).toBeFocused();
  expect(posts).toBe(0);
  await page.keyboard.press('Shift+Tab');
  await expect(dialog.getByRole('button', { name: 'Keep unchanged' })).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(dialog).not.toBeVisible();
  await expect(trigger).toBeFocused();
  expect(posts).toBe(0);
  await trigger.click();
  await dialog.getByRole('button', { name: 'Confirm audited retry' }).click();
  await expect.poll(() => posts).toBe(1);
  await expect(dialog).not.toBeVisible();
  await expect(page.getByRole('heading', { name: 'Attempt history' })).toBeVisible();
});

test('cursor leaves text and fields native and is disabled with reduced motion', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/login');
  const input = page.getByLabel('Email address');
  await input.hover();
  await expect(page.locator('.custom-cursor-ring')).toHaveCSS('opacity', '0');
  await input.fill('reader@example.test');
  await expect(input).toHaveValue('reader@example.test');
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await expect(page.locator('.custom-cursor-ring')).toHaveCount(0);
});

for (const fails of [false, true]) {
  test(`notification feedback follows API ${fails ? 'failure' : 'confirmation'}`, async ({
    page,
  }) => {
    let read = false;
    await page.route('**/api/auth/session', (route) =>
      route.fulfill({ json: { csrfToken: 'c'.repeat(43) } }),
    );
    await page.route('**/api/backend/v1/**', (route) => {
      const path = new URL(route.request().url()).pathname;
      if (path.endsWith('/customer/dashboard')) return route.fallback();
      if (path.endsWith('/read-all')) {
        if (fails) return route.fulfill({ status: 503, json: { detail: 'Unavailable' } });
        read = true;
        return route.fulfill({ json: { updated: 1 } });
      }
      if (path.endsWith('/preferences'))
        return route.fulfill({
          json: {
            booking: true,
            quote: true,
            warranty: true,
            maintenance: true,
            support: true,
            security: true,
          },
        });
      return route.fulfill({
        json: { items: [], total: 0, unread_count: read ? 0 : 1, offset: 0, limit: 25 },
      });
    });
    await page.goto('/dashboard/notifications');
    await page.getByRole('button', { name: 'Mark all read' }).click();
    const message = page.getByRole('status').filter({ hasText: 'Update confirmed.' });
    if (fails) {
      await expect(page.locator('#dashboard-main').getByRole('alert')).toContainText(
        'The update could not be confirmed.',
      );
      await expect(message).toHaveCount(0);
      await expect(page.getByText('1 unread', { exact: true })).toBeVisible();
    } else {
      await expect(message).toBeVisible();
      await expect(page.getByText('0 unread', { exact: true })).toBeVisible();
      await page.getByRole('button', { name: 'Dismiss confirmation' }).click();
      await expect(message).toHaveCount(0);
    }
    const help = page.getByRole('button', { name: 'Why are security alerts required?' });
    await help.focus();
    await expect(page.getByRole('tooltip')).toContainText('Security alerts cannot be disabled');
    await page.keyboard.press('Escape');
    await expect(page.getByRole('tooltip')).toHaveCount(0);
  });
}
