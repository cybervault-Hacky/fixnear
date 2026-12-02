import { expect, test } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { publicCatalog } from './fixtures/public-catalog';

for (const width of [320, 360, 390, 430, 768, 1024, 1440]) {
  test(`Phase 2 responsive layout at ${width}px`, async ({ page }) => {
    await page.route('**/api/backend/v1/services', (route) =>
      route.fulfill({ json: publicCatalog }),
    );
    await page.setViewportSize({ width, height: 900 });
    const errors: string[] = [];
    page.on('pageerror', (error) => errors.push(error.message));
    await page.goto('/');
    await expect(page.locator('#services .home-service-card')).toHaveCount(6);
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(
      'Home repairs.Without the guesswork.',
    );
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(
      true,
    );
    const images = await page
      .locator('img')
      .evaluateAll((elements) =>
        elements.every(
          (image) => image instanceof HTMLImageElement && image.complete && image.naturalWidth > 0,
        ),
      );
    expect(images).toBe(true);
    expect(errors).toEqual([]);
  });
}

test('loading, empty catalog and retryable errors never show fallback services', async ({
  page,
}) => {
  let release: () => void = () => {};
  const gate = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route('**/api/backend/v1/services', async (route) => {
    await gate;
    await route.fulfill({ json: [] });
  });
  await page.goto('/');
  await expect(page.getByText('Loading active service categories…')).toBeVisible();
  release();
  await expect(page.getByText('No active services are published yet')).toBeVisible();
  await expect(page.locator('#services .home-service-card')).toHaveCount(0);
  await page.unroute('**/api/backend/v1/services');
  await page.route('**/api/backend/v1/services', (route) =>
    route.fulfill({ status: 503, json: { detail: 'Unavailable' } }),
  );
  await page.reload();
  await expect(page.getByText('The service catalog is unavailable.')).toBeVisible();
  await expect(page.locator('#services .home-service-card')).toHaveCount(0);
  await page.unroute('**/api/backend/v1/services');
  await page.route('**/api/backend/v1/services', (route) => route.fulfill({ json: publicCatalog }));
  await page.getByRole('button', { name: 'Retry catalog' }).click();
  await expect(page.locator('#services .home-service-card')).toHaveCount(6);
});

test('query URL, keyboard submission, no results and clear use catalog requests', async ({
  page,
}) => {
  const queries: string[] = [];
  await page.route('**/api/backend/v1/services?*', (route) => {
    const q = new URL(route.request().url()).searchParams.get('q') ?? '';
    queries.push(q);
    return route.fulfill({ json: q === 'cooling' ? [publicCatalog[0]] : [] });
  });
  await page.route('**/api/backend/v1/services', (route) => route.fulfill({ json: publicCatalog }));
  await page.goto('/?q=cooling');
  await expect(page.locator('#services .home-service-card')).toHaveCount(1);
  await expect(page.getByLabel('What needs fixing?')).toHaveValue('cooling');
  await page.getByLabel('What needs fixing?').fill('not-a-service & repair');
  await page.getByLabel('What needs fixing?').press('Enter');
  await expect(page.getByText('No matching services', { exact: true })).toBeVisible();
  expect(queries).toEqual(['cooling', 'not-a-service & repair']);
  await expect(page).toHaveURL(/q=not-a-service\+%26\+repair/);
  await page.getByRole('button', { name: 'Show all services' }).click();
  await expect(page.locator('#services .home-service-card')).toHaveCount(6);
});

test('catalog and resource links follow actual API slugs', async ({ page }) => {
  await page.route('**/api/backend/v1/services', (route) => route.fulfill({ json: publicCatalog }));
  await page.goto('/');
  for (const service of publicCatalog) {
    await expect(
      page.locator('#services .home-service-card').filter({ hasText: service.title }),
    ).toHaveAttribute('href', `/services/${service.slug}`);
    await expect(
      page.locator('#resources .home-guide').filter({ hasText: service.title }),
    ).toHaveAttribute('href', `/services/${service.slug}`);
  }
  for (const link of await page.locator('a[href^="#"]').all()) {
    const href = await link.getAttribute('href');
    expect(await page.locator(href!).count()).toBeGreaterThan(0);
  }
  await expect(page.locator('main')).not.toContainText('₹');
  await expect(page.getByRole('link', { name: /coming soon/i })).toHaveCount(0);
});

test('authenticated navigation uses the existing session, not a demo account', async ({ page }) => {
  await page.route('**/api/auth/session', (route) =>
    route.fulfill({ json: { user: { id: 'test-only-session' }, csrfToken: 'test-only' } }),
  );
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  await expect(page.getByRole('navigation', { name: 'Primary navigation' })).toBeVisible();
  await expect(page.locator('header').getByRole('link', { name: 'My requests' })).toHaveAttribute(
    'href',
    '/bookings',
  );
  await expect(
    page.locator('header').getByRole('link', { name: 'Book a Service' }),
  ).toHaveAttribute('href', '/bookings/new');
});

test('homepage contrast, landmarks and labels pass axe with reduced motion', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.route('**/api/backend/v1/services', (route) => route.fulfill({ json: publicCatalog }));
  await page.goto('/');
  await expect(page.locator('#services .home-service-card')).toHaveCount(6);
  const result = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21aa'])
    .analyze();
  expect(result.violations).toEqual([]);
  expect(
    await page.locator('.hero-copy').evaluate((element) => getComputedStyle(element).animationName),
  ).toBe('none');
});

test('actual local BFF reaches FastAPI catalog and search without interception', async ({
  page,
}) => {
  test.skip(
    process.env.FIXNEAR_E2E_REAL_CATALOG !== '1',
    'Requires an explicitly configured disposable local catalog backend',
  );
  // No route interception: browser -> actual BFF -> actual FastAPI -> disposable DB.
  const response = await page.request.get('/api/backend/v1/services');
  expect(response.status()).toBe(200);
  const services = (await response.json()) as { slug: string }[];
  expect(services).toHaveLength(6);
  await page.goto('/');
  await expect(page.locator('#services .home-service-card')).toHaveCount(6);
  await page.getByLabel('What needs fixing?').fill('refrigerator');
  await page.getByLabel('What needs fixing?').press('Enter');
  await expect(page.locator('#services .home-service-card')).toHaveCount(1);
  await page.locator('#services .home-service-card').click();
  await expect(page).toHaveURL(/\/services\/refrigerator-repair$/);
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Refrigerator');
});
