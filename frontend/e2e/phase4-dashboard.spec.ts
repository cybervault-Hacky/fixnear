import { expect, test, type BrowserContext } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { readFileSync } from 'node:fs';
import { emptyCustomerDashboard } from './fixtures/customer-dashboard';

async function customerSession(context: BrowserContext, name = 'customer') {
  const tokens = JSON.parse(readFileSync(process.env.FIXNEAR_PHASE4_TOKEN_FILE!, 'utf8')) as Record<
    string,
    string
  >;
  await context.addCookies([
    {
      name: '__Host-fixnear-access',
      value: tokens[name],
      url: 'https://127.0.0.1:3000/',
      httpOnly: true,
      secure: true,
      sameSite: 'Lax',
    },
  ]);
}
const live = () =>
  test.skip(
    process.env.FIXNEAR_E2E_REAL_DASHBOARD !== '1',
    'Requires explicitly enabled disposable local JWT/PostgreSQL fixture server',
  );

for (const width of [320, 360, 390, 430, 768, 1024, 1440]) {
  test(`real isolated customer dashboard at ${width}px`, async ({ page, context }) => {
    live();
    await customerSession(context);
    await page.setViewportSize({ width, height: 900 });
    await page.emulateMedia({ reducedMotion: 'reduce' });
    const errors: string[] = [];
    page.on('pageerror', (error) => errors.push(error.message));
    await page.goto('/dashboard');
    await expect(
      page.getByRole('heading', { name: 'Welcome, Isolated Customer A.' }),
    ).toBeVisible();
    await expect(page.getByRole('region', { name: 'Upcoming requests' })).toContainText(
      'Requested',
    );
    await expect(page.getByRole('region', { name: 'Active requests' })).toContainText(
      'Quote pending',
    );
    await expect(page.getByRole('region', { name: 'Recently completed' })).toContainText(
      'Completion recorded:',
    );
    await expect(page.getByRole('region', { name: 'My Home / HomePassport' })).toContainText(
      'Isolated Customer A appliance',
    );
    await expect(page.getByRole('region', { name: 'Warranty overview' })).toContainText('active');
    await expect(page.locator('body')).not.toContainText('Customer B');
    await expect(page.locator('body')).not.toContainText('Demonstration workspace');
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(
      true,
    );
    const result = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa', 'wcag21aa'])
      .analyze();
    expect(result.violations).toEqual([]);
    expect(errors).toEqual([]);
    if (process.env.FIXNEAR_PHASE4_SCREENSHOTS === '1')
      await page.screenshot({
        path: `../docs/phase4-evidence/dashboard-${width}.png`,
        fullPage: true,
      });
  });
}

test('real anonymous, invalid and expired sessions cannot read dashboard data', async ({
  page,
  context,
}) => {
  live();
  for (const session of [null, 'invalid', 'expired']) {
    await context.clearCookies();
    if (session) await customerSession(context, session);
    const response = await page.request.get('/api/backend/v1/customer/dashboard');
    expect(response.status()).toBe(401);
    await page.goto('/dashboard');
    await expect(page).toHaveURL(/\/login\?next=%2Fdashboard$/);
    await expect(page.locator('body')).not.toContainText('Isolated Customer A');
  }
});

for (const role of ['technician', 'admin', 'mixed']) {
  test(`real ${role} session cannot read customer workspace`, async ({ page, context }) => {
    live();
    await customerSession(context, role);
    const response = await page.request.get('/api/backend/v1/customer/dashboard');
    expect(response.status()).toBe(403);
    await page.goto('/dashboard');
    await expect(page.getByRole('heading', { name: 'Customer access required' })).toBeVisible();
    await expect(page.locator('body')).not.toContainText('Isolated Customer A');
  });
}

test('real cross-customer isolation ignores browser customer IDs and hides sensitive fields', async ({
  browser,
}) => {
  live();
  const contexts = await Promise.all([browser.newContext(), browser.newContext()]);
  try {
    const data: Record<string, unknown>[] = [];
    for (const [index, context] of contexts.entries()) {
      await customerSession(context, index ? 'other' : 'customer');
      const response = await context.request.get(
        'https://127.0.0.1:3000/api/backend/v1/customer/dashboard?customer_id=other',
      );
      expect(response.status()).toBe(200);
      expect(response.headers()['cache-control']).toContain('no-store');
      data.push(await response.json());
    }
    expect(JSON.stringify(data[0])).not.toContain('Customer B');
    expect(JSON.stringify(data[1])).not.toContain('Customer A');
    for (const item of data)
      expect(JSON.stringify(item)).not.toMatch(
        /auth_subject|auth_issuer|user_id|address_line|postal_code|serial_number|access_token|phone_e164/,
      );
  } finally {
    await Promise.all(contexts.map((context) => context.close()));
  }
});

test('real empty customer has honest zeroes and registration navigation', async ({
  page,
  context,
}) => {
  live();
  await customerSession(context, 'empty');
  await page.goto('/dashboard');
  await expect(
    page.getByRole('heading', { name: 'Welcome, Isolated Empty Account.' }),
  ).toBeVisible();
  await expect(page.getByText('No bookings in this section yet.', { exact: false })).toHaveCount(3);
  await page.getByRole('link', { name: 'Register an appliance' }).click();
  await expect(page).toHaveURL(/\/dashboard\/homepassport$/);
  await expect(
    page.getByRole('heading', {
      level: 1,
      name: 'Your appliances, service history and warranties in one place.',
    }),
  ).toBeVisible();
  await expect(page.getByRole('button', { name: /Add appliance/ }).first()).toBeVisible();
});

test('real customer navigation reaches existing bookings, records, account and catalog', async ({
  page,
  context,
}) => {
  live();
  await customerSession(context);
  for (const [name, path] of [
    ['My Bookings', '/bookings'],
    ['Service History', '/dashboard/history'],
    ['Warranties', '/dashboard/warranties'],
    ['Account Settings', '/dashboard/account'],
    ['Help & Support', '/dashboard/support'],
    ['Book a Service', '/services'],
  ]) {
    await page.goto('/dashboard');
    await page
      .getByRole('link', { name: new RegExp(`^${name}`, 'i') })
      .first()
      .click();
    await expect(page).toHaveURL(`https://127.0.0.1:3000${path}`);
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  }
  await page.goto('/dashboard');
  await page.getByRole('link', { name: 'Warranty details' }).click();
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  await expect(page).toHaveURL(/\/dashboard\/warranties\/[0-9a-f-]{36}$/);
});

test('loading, malformed response, retry and forbidden states never substitute samples', async ({
  page,
}) => {
  await page.route('**/api/backend/v1/customer/dashboard', async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 500));
    await route.fulfill({ status: 503, json: { detail: 'Unavailable' } });
  });
  await page.goto('/dashboard');
  await expect(page.getByRole('status')).toContainText('Checking your account');
  await expect(
    page.getByRole('heading', { name: 'Your dashboard could not be loaded' }),
  ).toBeVisible();
  await expect(page.locator('body')).not.toContainText('Welcome, Demo.');
  await page.unroute('**/api/backend/v1/customer/dashboard');
  await page.route('**/api/backend/v1/customer/dashboard', (route) =>
    route.fulfill({ json: { ...emptyCustomerDashboard, counts: { upcoming: -1 } } }),
  );
  await page.getByRole('button', { name: 'Retry dashboard' }).click();
  await expect(
    page.getByRole('heading', { name: 'Your dashboard could not be loaded' }),
  ).toBeVisible();
  await page.unroute('**/api/backend/v1/customer/dashboard');
  await page.route('**/api/backend/v1/customer/dashboard', (route) =>
    route.fulfill({ json: emptyCustomerDashboard }),
  );
  await page.getByRole('button', { name: 'Retry dashboard' }).click();
  await expect(page.getByRole('heading', { name: 'Welcome, Test Customer.' })).toBeVisible();
});
