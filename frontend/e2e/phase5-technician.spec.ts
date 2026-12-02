import { expect, test, type BrowserContext } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { readFileSync } from 'node:fs';
import { randomBytes } from 'node:crypto';

async function session(context: BrowserContext, role = 'technician') {
  const tokens = JSON.parse(readFileSync(process.env.FIXNEAR_PHASE5_TOKEN_FILE!, 'utf8')) as Record<
    string,
    string
  >;
  await context.addCookies([
    {
      name: '__Host-fixnear-access',
      value: tokens[role],
      url: 'https://127.0.0.1:3000/',
      httpOnly: true,
      secure: true,
      sameSite: 'Lax',
    },
  ]);
}
test.beforeEach(() => {
  test.skip(
    process.env.FIXNEAR_E2E_REAL_TECHNICIAN !== '1',
    'Requires isolated JWT and disposable PostgreSQL integration server',
  );
});
for (const width of [320, 360, 390, 430, 768, 1024, 1440]) {
  test(`real professional workspace at ${width}px`, async ({ page, context }) => {
    await session(context);
    await page.setViewportSize({ width, height: 900 });
    await page.emulateMedia({ reducedMotion: 'reduce' });
    const errors: string[] = [];
    page.on('pageerror', (error) => errors.push(error.message));
    await page.goto('/technician');
    await expect(
      page.getByRole('heading', { name: 'Welcome, Isolated Professional A.' }),
    ).toBeVisible();
    await expect(page.getByRole('region', { name: 'My skills' })).toContainText('Active service');
    await expect(page.getByRole('region', { name: 'Service areas' })).toContainText(
      'Isolated Pune Zone',
    );
    await expect(page.getByRole('region', { name: 'Availability preferences' })).toContainText(
      '09:00–17:00',
    );
    await expect(page.locator('main')).not.toContainText(
      /Rohan|₹|rating|Professional B|demonstration only/,
    );
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(
      true,
    );
    expect(
      (await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa']).analyze())
        .violations,
    ).toEqual([]);
    if (width < 1024) {
      await page.getByRole('button', { name: 'Open Pro navigation' }).click();
      const drawer = page.getByRole('dialog', { name: 'Pro navigation menu' });
      await expect(drawer).toBeVisible();
      const close = drawer.getByRole('button', { name: 'Close Pro navigation' });
      await expect(close).toBeFocused();
      await page.keyboard.press('Shift+Tab');
      expect(await drawer.evaluate((element) => element.contains(document.activeElement))).toBe(
        true,
      );
      await page.keyboard.press('Escape');
      await expect(drawer).toHaveCount(0);
      await expect(page.getByRole('button', { name: 'Open Pro navigation' })).toBeFocused();
      await page.getByRole('button', { name: 'Open Pro navigation' }).click();
      await drawer.getByRole('link', { name: 'My skills', exact: true }).click();
      await expect(drawer).toHaveCount(0);
      await expect(page).toHaveURL(/#skills$/);
    }
    expect(errors).toEqual([]);
    await page.screenshot({
      path: `../docs/phase5-evidence/technician-${width}.png`,
      fullPage: true,
    });
  });
}
test('anonymous access safely redirects to login', async ({ page }) => {
  await page.goto('/technician');
  await expect(page).toHaveURL(/\/login\?next=%2Ftechnician$/);
});
for (const role of ['customer', 'admin', 'mixed', 'technician_inactive', 'invalid', 'expired']) {
  test(`${role} cannot read professional records`, async ({ page, context }) => {
    await session(context, role);
    const response = await page.request.get('/api/backend/v1/technician/dashboard');
    expect([401, 403]).toContain(response.status());
    await page.goto('/technician');
    if (['invalid', 'expired'].includes(role)) await expect(page).toHaveURL(/\/login\?next=/);
    else
      await expect(page.getByRole('heading', { name: 'Technician access required' })).toBeVisible();
    await expect(page.locator('body')).not.toContainText('Isolated Professional A');
  });
}
test('explicit mixed technician grant follows authoritative membership policy', async ({
  page,
  context,
}) => {
  await session(context, 'technician_mixed');
  await page.goto('/technician');
  await expect(
    page.getByRole('heading', { name: 'Welcome, Isolated Mixed Professional.' }),
  ).toBeVisible();
  await expect(page.getByRole('link', { name: 'Open assigned bookings' })).toHaveCount(0);
});
test('second professional sees only own incomplete and empty profile', async ({
  page,
  context,
}) => {
  await session(context, 'technician_other');
  await page.goto('/technician');
  await expect(
    page.getByRole('heading', { name: 'Welcome, Isolated Professional B.' }),
  ).toBeVisible();
  await expect(page.getByText('No service skills selected.')).toBeVisible();
  await expect(page.getByText('No service areas saved.')).toBeVisible();
  await expect(page.getByText('No weekly schedule saved.')).toBeVisible();
  await expect(page.locator('body')).not.toContainText('Isolated Pune Zone');
  const response = await page.request.get(
    '/api/backend/v1/technician/dashboard?technician_user_id=arbitrary',
  );
  expect(response.status()).toBe(200);
  const data = (await response.json()) as Record<string, unknown>;
  expect(data.display_name).toBe('Isolated Professional B');
  expect(response.headers()['cache-control']).toContain('no-store');
  for (const forbidden of [
    'user_id',
    'email',
    'auth_subject',
    'latest_review_note',
    'customer_address',
  ])
    expect(data).not.toHaveProperty(forbidden);
});
test('retry after server failure never substitutes samples', async ({ page, context }) => {
  await session(context);
  let fail = true;
  await page.route('**/api/backend/v1/technician/dashboard', (route) =>
    fail ? route.fulfill({ status: 503, json: { detail: 'unavailable' } }) : route.continue(),
  );
  await page.goto('/technician');
  await expect(
    page.getByRole('heading', { name: 'Your workspace could not be loaded' }),
  ).toBeVisible();
  await expect(page.locator('body')).not.toContainText('Isolated Professional A');
  fail = false;
  await page.getByRole('button', { name: 'Retry workspace' }).click();
  await expect(
    page.getByRole('heading', { name: 'Welcome, Isolated Professional A.' }),
  ).toBeVisible();
});
test('malformed response is rejected at the API boundary', async ({ page, context }) => {
  await session(context);
  await page.route('**/api/backend/v1/technician/dashboard', (route) =>
    route.fulfill({ json: { display_name: 'Untrusted partial profile' } }),
  );
  await page.goto('/technician');
  await expect(
    page.getByRole('heading', { name: 'Your workspace could not be loaded' }),
  ).toBeVisible();
  await expect(page.locator('body')).not.toContainText('Untrusted partial profile');
});
test('loading state waits for real records', async ({ page, context }) => {
  await session(context);
  let release!: () => void;
  const wait = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route('**/api/backend/v1/technician/dashboard', async (route) => {
    await wait;
    await route.continue();
  });
  await page.goto('/technician');
  await expect(page.getByRole('status')).toContainText('Checking your account');
  release();
  await expect(
    page.getByRole('heading', { name: 'Welcome, Isolated Professional A.' }),
  ).toBeVisible();
});
test('real management mutations persist and refresh the professional home', async ({
  page,
  context,
}) => {
  await session(context, 'technician_editor');
  // Auth-fixture setup only; the real BFF still checks cookie/header/Origin.
  const csrf = randomBytes(32).toString('base64url');
  await context.addCookies([
    {
      name: '__Host-fixnear-csrf',
      value: csrf,
      url: 'https://127.0.0.1:3000/',
      httpOnly: true,
      secure: true,
      sameSite: 'Strict',
    },
  ]);
  await page.route('**/api/auth/session', (route) =>
    route.fulfill({ json: { csrfToken: csrf, user: null } }),
  );

  await page.goto('/technician');
  await page.getByRole('link', { name: 'Manage professional account', exact: true }).click();
  await expect(
    page.getByRole('heading', { name: 'Manage your technician profile.' }),
  ).toBeVisible();
  const region = page.getByRole('region', { name: 'Profile details', exact: true });
  await region.getByLabel('Display name').fill('Isolated Editor');
  await region
    .getByLabel(/Professional description/)
    .fill('Isolated professional updated description saved through the real authorized API.');
  await region.getByRole('button', { name: /Save/ }).click();
  await expect(page.getByRole('status')).toContainText('Private profile changes saved');
  const skills = page.getByRole('region', { name: 'Service skills', exact: true });
  await skills.getByRole('checkbox').first().check();
  await skills.getByRole('button', { name: 'Save service skills' }).click();
  await expect(page.getByRole('status')).toContainText('Selected service skills saved');
  const coverage = page.getByRole('region', { name: 'Service coverage areas', exact: true });
  if ((await coverage.getByLabel('Area or locality').count()) === 0)
    await coverage.getByRole('button', { name: 'Add a service area' }).click();
  await coverage.getByLabel('Area or locality').fill('Isolated Edited Zone');
  await coverage.getByLabel('City', { exact: true }).fill('Pune');
  await coverage.getByLabel('State or region').fill('Maharashtra');
  await coverage.getByRole('button', { name: 'Save service areas' }).click();
  await expect(page.getByRole('status')).toContainText('Service-area preferences saved');
  const availability = page.getByRole('region', {
    name: 'Weekly availability preferences',
    exact: true,
  });
  await availability.getByRole('checkbox', { name: /Monday/ }).check();
  await page.locator('#availability-monday-start').fill('10:00');
  await page.locator('#availability-monday-end').fill('16:00');
  await availability.getByRole('button', { name: 'Save preferences' }).click();
  await expect(page.getByRole('status')).toContainText('Weekly availability preferences saved');

  await page
    .getByRole('navigation', { name: 'FixNear Pro', exact: true })
    .getByRole('link', { name: 'Overview', exact: true })
    .click();
  await expect(page.getByRole('region', { name: 'My profile' })).toContainText(
    'Isolated professional updated description',
  );
});
