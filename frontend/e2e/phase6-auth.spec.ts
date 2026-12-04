import { expect, test } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { readFileSync } from 'node:fs';

const routes = [
  ['/login', 'Sign in to FixNear'],
  ['/signup', 'Create your account'],
  ['/signup/technician', 'Join as a technician'],
  ['/verify-email', 'Verify your email'],
  ['/forgot-password', 'Reset your password'],
  ['/reset-password', 'Choose a new password'],
] as const;
for (const width of [320, 360, 390, 430, 768, 1024, 1440]) {
  test(`authentication pages fit ${width}px with accessible controls`, async ({ page }) => {
    test.setTimeout(60000);
    await page.setViewportSize({ width, height: 900 });
    await page.emulateMedia({ reducedMotion: 'reduce' });
    const errors: string[] = [];
    page.on('pageerror', (e) => errors.push(e.message));
    for (const [path] of routes) {
      await page.goto(path);
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(
        true,
      );
      expect(
        (await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa']).analyze())
          .violations,
      ).toEqual([]);
      await page.screenshot({
        path: `../docs/phase6-evidence/auth-${path.slice(1).replaceAll('/', '-')}-${width}.png`,
        fullPage: true,
      });
    }
    expect(errors).toEqual([]);
  });
}
test('technician application requires an explicit language and never stores passwords', async ({
  page,
}) => {
  await page.goto('/signup/technician');
  const language = page.getByRole('combobox', { name: /^Preferred language/ });
  await expect(language).toHaveValue('');
  await expect(language).toHaveAttribute('required', '');
  await language.selectOption('mr');
  await expect(language).toHaveValue('mr');
  await expect(language.locator('option')).toHaveText([
    'Choose a language',
    'English',
    'Hindi',
    'Marathi',
  ]);
  const storage = await page.evaluate(() => ({
    local: { ...localStorage },
    session: { ...sessionStorage },
  }));
  expect(JSON.stringify(storage)).not.toMatch(/password|access_token|refresh_token/i);
});

test('unconfigured provider never reports login or recovery success', async ({ browser }) => {
  test.skip(
    process.env.FIXNEAR_E2E_REAL_AUTH !== '1',
    'Requires explicit provider-unconfigured local TLS environment',
  );
  const context = await browser.newContext({
    baseURL: 'https://localhost:3443',
    ignoreHTTPSErrors: false,
  });
  const page = await context.newPage();
  try {
    await page.goto('/login');
    await page.getByLabel('Email address').fill('isolated-nonexistent@example.test');
    await page.getByLabel('Password', { exact: true }).fill('isolated-test-password');
    const login = page.waitForResponse((r) => r.url().endsWith('/api/auth/login'));
    await page.getByRole('button', { name: 'Sign in', exact: true }).click();
    expect((await login).status()).toBe(503);
    await expect(page.getByRole('alert').filter({ hasText: /unavailable/ })).toBeVisible();
    await expect(page).toHaveURL(/\/login$/);
    await page.goto('/forgot-password');
    await page.getByLabel('Email address').fill('isolated-nonexistent@example.test');
    const recovery = page.waitForResponse((r) => r.url().endsWith('/api/auth/recover'));
    await page.getByRole('button', { name: /Send/ }).click();
    expect((await recovery).status()).toBe(503);
    await expect(page.getByRole('alert').filter({ hasText: /unavailable/ })).toBeVisible();
    await expect(page.getByRole('status')).toHaveCount(0);
  } finally {
    await context.close();
  }
});

for (const role of ['customer', 'technician']) {
  test(`real TLS ${role} logout clears cookies and blocks bearer replay despite absent provider`, async ({
    browser,
  }) => {
    test.skip(
      process.env.FIXNEAR_E2E_REAL_AUTH !== '1',
      'Requires local TLS proxy and real isolated auth database',
    );
    const tokens = JSON.parse(
      readFileSync(process.env.FIXNEAR_PHASE6_TOKEN_FILE!, 'utf8'),
    ) as Record<string, string>;
    // Local certificate is trusted by the disposable environment; TLS validation stays enabled.
    const context = await browser.newContext({
      baseURL: 'https://localhost:3443',
      ignoreHTTPSErrors: false,
    });
    const token = tokens[`logout_${role}`];
    await context.addCookies([
      {
        name: '__Host-fixnear-access',
        value: token,
        url: 'https://localhost:3443/',
        secure: true,
        httpOnly: true,
        sameSite: 'Strict',
      },
    ]);
    const page = await context.newPage();
    try {
      const before = await context.request.get('/api/backend/v1/auth/me');
      expect(before.status()).toBe(200);
      await page.goto(role === 'customer' ? '/dashboard' : '/technician');
      await expect(page.getByRole('heading', { level: 1 })).toContainText('Welcome');
      await page.getByRole('button', { name: 'Sign out', exact: true }).click();
      await expect(page).toHaveURL(/\/login\?logout=incomplete$/);
      await expect(page.getByRole('status')).toContainText('Browser cookies were cleared');
      expect(
        (await context.cookies()).filter(
          (c) => c.name === '__Host-fixnear-access' || c.name === '__Host-fixnear-refresh',
        ),
      ).toHaveLength(0);
      expect((await context.request.get('/api/backend/v1/auth/me')).status()).toBe(401);
      // Reinstalling the captured signed access token cannot recover protected access.
      await context.addCookies([
        {
          name: '__Host-fixnear-access',
          value: token,
          url: 'https://localhost:3443/',
          secure: true,
          httpOnly: true,
          sameSite: 'Strict',
        },
      ]);
      expect((await context.request.get('/api/backend/v1/auth/me')).status()).toBe(401);
      await page.goto(role === 'customer' ? '/dashboard' : '/technician');
      await expect(page).toHaveURL(/\/login\?next=/);
    } finally {
      await context.close();
    }
  });
}

test('isolated registration form preserves selected onboarding language without secrets', async ({
  page,
}) => {
  await page.route('**/api/auth/session', (route) =>
    route.fulfill({ json: { csrfToken: 'isolated-csrf' } }),
  );
  await page.route('**/api/auth/signup', (route) =>
    route.fulfill({ json: { message: 'Isolated provider contract fixture only' } }),
  );
  await page.goto('/signup/technician');
  await page.getByLabel('Preferred language').selectOption('hi');
  await page.getByLabel('Full name').fill('Isolated Applicant');
  await page.getByLabel('Email address').fill('isolated-applicant@example.test');
  await page.getByLabel('Password', { exact: true }).fill('isolated-test-password');
  await page.getByLabel('Confirm password', { exact: true }).fill('isolated-test-password');
  await page.getByLabel(/Phone/).fill('+919876543210');
  await page
    .getByLabel('Professional experience', { exact: true })
    .fill('Isolated professional description for an automated onboarding test.');
  await page.getByLabel(/Years of experience/).fill('3');
  await page.getByRole('checkbox').filter({ visible: true }).first().check();
  await page.getByLabel('Service area', { exact: true }).fill('Isolated Zone');
  await page.getByLabel('City', { exact: true }).fill('Pune');
  await page.getByLabel(/State/).fill('Maharashtra');
  await page.getByLabel(/PIN/).fill('411001');
  await page.getByRole('checkbox', { name: /I accept/ }).check();
  await page.getByRole('button', { name: 'Create account', exact: true }).click();
  await expect(page.getByRole('status')).toContainText('If registration can proceed');
  const saved = await page.evaluate(() => sessionStorage.getItem('fixnear-signup'));
  expect(JSON.parse(saved!).application.preferred_language).toBe('hi');
  expect(saved).not.toMatch(/password|access_token|refresh_token/);
});
