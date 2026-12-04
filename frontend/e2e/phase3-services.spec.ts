import { authorizeTestWorkspace } from './fixtures/customer-dashboard';
import { expect, test } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { publicCatalog } from './fixtures/public-catalog';

for (const width of [320, 360, 390, 430, 768, 1024, 1440]) {
  test(`all published guides and directory fit ${width}px`, async ({ page }) => {
    const errors: string[] = [];
    page.on('pageerror', (error) => errors.push(error.message));
    await page.setViewportSize({ width, height: 900 });
    await page.emulateMedia({ reducedMotion: 'reduce' });
    for (const route of [
      '/services',
      ...publicCatalog.map((service) => `/services/${service.slug}`),
    ]) {
      await page.goto(route);
      await expect(page.locator('h1')).toBeVisible();
      if (route === '/services')
        await expect(page.getByRole('status')).toHaveText('Showing 6 of 6 service guides.');
      else {
        await expect(page.getByRole('link', { name: 'Request this service' })).toHaveAttribute(
          'href',
          `/bookings/new?service=${route.split('/').pop()}`,
        );
        await expect(page.locator('#professional-title')).toBeVisible();
      }
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(
        true,
      );
    }
    expect(errors).toEqual([]);
  });
}

test('backend query, URL preservation and restoration', async ({ page }) => {
  await page.goto('/services?ref=guide&q=refrigerator');
  await expect(page.getByRole('searchbox')).toHaveValue('refrigerator');
  await expect(page.locator('main a[href="/services/refrigerator-repair"]')).toBeVisible();
  await expect(page.locator('main a[href="/services/plumbing"]')).toHaveCount(0);
  const request = page.waitForRequest((req) =>
    req.url().includes('/api/backend/v1/services?q=plumbing'),
  );
  await page.getByRole('searchbox').fill('plumbing');
  await request;
  await expect(page.locator('main a[href="/services/plumbing"]')).toBeVisible();
  await expect(page).toHaveURL(/ref=guide&q=plumbing/);
  await page.reload();
  await expect(page.getByRole('searchbox')).toHaveValue('plumbing');
});

test('directory loading, error, retry and empty do not substitute static guides', async ({
  page,
}) => {
  await page.route('**/api/backend/v1/services', async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 800));
    await route.fulfill({ status: 503, json: { detail: 'Unavailable' } });
  });
  await page.goto('/services');
  await expect(
    page.getByText('Checking the active service catalog…', { exact: true }),
  ).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Service catalog unavailable' })).toBeVisible();
  await expect(page.locator('main a[href="/services/ac-repair"]')).toHaveCount(0);
  await page.unroute('**/api/backend/v1/services');
  await page.route('**/api/backend/v1/services', (route) => route.fulfill({ json: [] }));
  await page.getByRole('button', { name: 'Retry catalog' }).click();
  await expect(
    page.getByRole('heading', { name: 'No service guides are published yet' }),
  ).toBeVisible();
});

test('inactive guide has no booking CTA and transport failure is retryable', async ({ page }) => {
  await page.route('**/api/backend/v1/services/ac-repair', (route) =>
    route.fulfill({ status: 404, json: { detail: 'Not found' } }),
  );
  await page.goto('/services/ac-repair');
  await expect(page.getByRole('heading', { name: 'Service guide not found' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Request this service' })).toHaveCount(0);
  await page.unroute('**/api/backend/v1/services/ac-repair');
  await page.route('**/api/backend/v1/services/ac-repair', (route) =>
    route.fulfill({ status: 503, json: { detail: 'Unavailable' } }),
  );
  await page.reload();
  await expect(page.getByRole('button', { name: 'Retry guide' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Request this service' })).toHaveCount(0);
  await page.unroute('**/api/backend/v1/services/ac-repair');
  await page.getByRole('button', { name: 'Retry guide' }).click();
  await expect(page.getByRole('link', { name: 'Request this service' })).toBeVisible();
});

test('anonymous booking handoff retains selected guide', async ({ page }) => {
  await page.goto('/services/plumbing');
  await page.getByRole('link', { name: 'Request this service' }).click();
  await expect(page).toHaveURL(/\/login\?next=%2Fbookings%2Fnew%3Fservice%3Dplumbing/);
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
});

for (const route of ['/services', '/services/electrical']) {
  test(`accessible published content ${route}`, async ({ page }) => {
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await page.goto(route);
    if (route === '/services')
      await expect(page.getByRole('status')).toHaveText('Showing 6 of 6 service guides.');
    else await expect(page.locator('#professional-title')).toBeVisible();
    const result = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa', 'wcag21aa'])
      .analyze();
    expect(result.violations).toEqual([]);
  });
}

for (const scenario of [
  {
    next: '/bookings/new?service=plumbing',
    roles: ['customer'],
    target: '/bookings/new?service=plumbing',
  },
  { next: '//example.invalid/', roles: ['customer'], target: '/dashboard' },
  { next: '/dashboard/history', roles: ['customer'], target: '/dashboard/history' },
  { next: '/dashboard/../admin', roles: ['customer'], target: '/dashboard' },
  { next: '/bookings/new?service=plumbing', roles: ['technician'], target: '/technician' },
  { next: '/technician/manage', roles: ['technician'], target: '/technician/manage' },
  { next: '/technician/../admin', roles: ['technician'], target: '/technician' },
  { next: '/technician/manage', roles: ['admin'], target: '/admin' },
]) {
  test(`isolated login return policy ${scenario.roles[0]} ${scenario.next}`, async ({ page }) => {
    await authorizeTestWorkspace(page);
    await page.route('**/api/auth/session', (route) =>
      route.fulfill({ json: { user: null, csrfToken: 'isolated-csrf' } }),
    );
    await page.route('**/api/auth/login', (route) => route.fulfill({ json: { ok: true } }));
    await page.route('**/api/backend/v1/auth/me', (route) =>
      route.fulfill({ json: { role_codes: scenario.roles } }),
    );
    await page.route('**/api/backend/v1/customer/addresses', (route) =>
      route.fulfill({ json: [] }),
    );
    await page.goto(`/login?next=${encodeURIComponent(scenario.next)}`);
    await page.getByLabel('Email address').fill('isolated-test@example.invalid');
    await page.getByLabel('Password', { exact: true }).fill('isolated-test-password');
    await page.getByRole('button', { name: 'Sign in', exact: true }).click();
    await expect(page).toHaveURL(new URL(scenario.target, test.info().project.use.baseURL).toString());
    if (scenario.target.startsWith('/bookings/new'))
      await expect(page.locator('#booking-service')).toHaveValue('plumbing');
  });
}

test('inactive selection is not silently changed to the first published service', async ({
  page,
}) => {
  await page.route('**/api/backend/v1/customer/addresses', (route) => route.fulfill({ json: [] }));
  await page.goto('/bookings/new?service=unpublished-service');
  await expect(
    page.getByText(
      'The selected service is not currently available. Please choose an active service.',
    ),
  ).toBeVisible();
  await expect(page.locator('#booking-service')).toHaveValue('');
});
