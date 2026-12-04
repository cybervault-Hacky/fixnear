import { expect, test, type BrowserContext } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { readFileSync } from 'node:fs';
import { randomBytes } from 'node:crypto';

// These tests are a separate isolated acceptance run after the full regression run.
// No provider endpoint is intercepted to pretend that live authentication succeeded.
test.beforeEach(() => {
  test.skip(
    process.env.FIXNEAR_E2E_PHASE7 !== '1',
    'Requires guarded disposable Phase 7 API/JWT harness',
  );
});
test.use({ baseURL: 'https://localhost:3443', ignoreHTTPSErrors: false });

async function identity(context: BrowserContext, role = 'admin') {
  const tokens = JSON.parse(readFileSync(process.env.FIXNEAR_PHASE7_TOKEN_FILE!, 'utf8')) as Record<
    string,
    string
  >;
  const csrf = randomBytes(32).toString('base64url');
  await context.addCookies([
    {
      name: '__Host-fixnear-access',
      value: tokens[role],
      url: 'https://localhost:3443/',
      httpOnly: true,
      secure: true,
      sameSite: 'Strict',
    },
    {
      name: '__Host-fixnear-csrf',
      value: csrf,
      url: 'https://localhost:3443/',
      httpOnly: true,
      secure: true,
      sameSite: 'Strict',
    },
  ]);
  // Isolated CSRF preparation only. Catalog/technician reads and writes go through
  // the real BFF's Origin/CSRF checks and real FastAPI authorization/database.
  await context.route('**/api/auth/session', (route) =>
    route.fulfill({ json: { csrfToken: csrf } }),
  );
  return csrf;
}

for (const width of [320, 390, 768, 1440]) {
  test(`@phase7 admin catalog and queue fit ${width}px with accessible controls`, async ({
    page,
    context,
  }) => {
    await identity(context);
    await page.setViewportSize({ width, height: 900 });
    await page.emulateMedia({ reducedMotion: 'reduce' });
    const errors: string[] = [];
    page.on('pageerror', (error) => errors.push(error.message));
    for (const path of ['/admin/service-catalog', '/admin/technicians']) {
      await page.goto(path);
      if (path.endsWith('service-catalog'))
        await expect(page.getByRole('button', { name: 'Create service guide' })).toBeVisible();
      else await expect(page.getByRole('button', { name: 'Refresh queue' })).toBeVisible();
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(
        true,
      );
      expect(
        (await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa']).analyze())
          .violations,
      ).toEqual([]);
      await page.screenshot({
        path: `../docs/phase7-evidence/${path.split('/').at(-1)}-${width}.png`,
        fullPage: true,
      });
    }
    expect(errors).toEqual([]);
  });
}

test('@phase7 admin creates edits activates and deactivates real catalog records with audit', async ({
  page,
  context,
}) => {
  await identity(context);
  await page.goto('/admin/service-catalog');
  await page.getByLabel('Category slug', { exact: true }).fill('phase7-isolated-category');
  await page.getByLabel('Category title', { exact: true }).fill('Phase7 isolated category');
  await page.getByRole('button', { name: 'Create category', exact: true }).click();
  await expect(page.getByRole('status')).toContainText('Category created.');
  await page.getByLabel('Category', { exact: true }).selectOption('phase7-isolated-category');
  await page.getByLabel('Service slug', { exact: true }).fill('phase7-isolated-guide');
  await page.getByLabel('Service title', { exact: true }).fill('Phase7 isolated guide');
  await page.getByLabel('Home-card title', { exact: true }).fill('Phase7 isolated guide');
  await page
    .getByLabel('Guide description', { exact: true })
    .fill('An isolated automated guide, never a live customer service record.');
  await page
    .getByLabel('Listing description', { exact: true })
    .fill('An isolated test listing for Phase 7 acceptance.');
  await page.getByLabel('Publish in the public catalog').uncheck();
  await page.getByRole('button', { name: 'Create service guide', exact: true }).click();
  await expect(page.getByRole('status')).toContainText('Service guide created.');
  expect((await page.request.get('/api/backend/v1/services/phase7-isolated-guide')).status()).toBe(
    404,
  );
  await page.getByLabel('Include inactive guides').check();
  const guide = page
    .getByRole('listitem')
    .filter({ has: page.getByRole('heading', { name: 'Phase7 isolated guide', exact: true }) });
  await guide.getByRole('button', { name: 'Edit guide' }).click();
  await page.getByLabel('Service title', { exact: true }).fill('Phase7 updated guide');
  await page.getByLabel('Publish in the public catalog').check();
  await page.getByRole('button', { name: 'Save service guide' }).click();
  await expect(page.getByRole('status')).toContainText('Service guide changes saved.');
  const result = await page.request.get('/api/backend/v1/services/phase7-isolated-guide');
  expect(result.status()).toBe(200);
  const published = (await result.json()) as { title: string; id: string };
  expect(published.title).toBe('Phase7 updated guide');
  const updated = page
    .getByRole('listitem')
    .filter({ has: page.getByRole('heading', { name: 'Phase7 updated guide', exact: true }) });
  page.on('dialog', (dialog) => dialog.accept());
  await updated.getByRole('button', { name: 'Deactivate guide' }).click();
  await expect(page.getByRole('status')).toContainText('Service guide deactivated.');
  expect((await page.request.get('/api/backend/v1/services/phase7-isolated-guide')).status()).toBe(
    404,
  );
  const category = page
    .getByRole('listitem')
    .filter({ has: page.getByRole('heading', { name: 'Phase7 isolated category', exact: true }) });
  await category.getByRole('button', { name: 'Deactivate category', exact: true }).click();
  await expect(page.getByRole('status')).toContainText('Category deactivated.');
  await category.getByRole('button', { name: /Restore/ }).click();
  await expect(page.getByRole('status')).toContainText('Category restored.');
  const audit = await page.request.get('/api/backend/v1/admin/audit?entity_type=service&limit=100');
  expect(audit.status()).toBe(200);
  const events = (await audit.json()).items as { entity_id: string; action: string }[];
  expect(
    events.filter((event) => event.entity_id === published.id).map((event) => event.action),
  ).toEqual(expect.arrayContaining(['created', 'updated', 'deactivated']));
  await page.getByRole('link', { name: 'View audit history' }).click();
  await expect(page).toHaveURL(/\/admin\/audit$/);
});

test('@phase7 unavailable catalog and queue retry without substituting fixtures', async ({
  page,
  context,
}) => {
  await identity(context);
  let fail = true;
  await page.route('**/api/backend/v1/admin/service-catalog/**', (route) =>
    fail ? route.fulfill({ status: 503, json: { detail: 'Isolated outage' } }) : route.continue(),
  );
  await page.goto('/admin/service-catalog');
  await expect(page.getByRole('heading', { name: 'Catalog unavailable' })).toBeVisible();
  fail = false;
  await page.getByRole('button', { name: 'Retry catalog' }).click();
  await expect(page.getByRole('button', { name: 'Create service guide' })).toBeVisible();
  fail = true;
  await page.route('**/api/backend/v1/admin/technicians*', (route) =>
    fail ? route.fulfill({ status: 503, json: { detail: 'Isolated outage' } }) : route.continue(),
  );
  await page.goto('/admin/technicians');
  await page.getByRole('button', { name: 'Retry queue' }).waitFor();
  fail = false;
  await page.getByRole('button', { name: 'Retry queue' }).click();
  await expect(page.getByRole('button', { name: 'Refresh queue' })).toBeVisible();
});

for (const role of ['customer', 'technician', 'technician_inactive']) {
  test(`@phase7 ${role} cannot modify the catalog or read admin dossiers`, async ({
    page,
    context,
  }) => {
    const csrf = await identity(context, role);
    const read = await page.request.get('/api/backend/v1/admin/technicians');
    expect(read.status()).toBe(403);
    const write = await page.request.post('/api/backend/v1/admin/service-catalog/categories', {
      headers: { Origin: 'https://localhost:3443', 'X-CSRF-Token': csrf },
      data: { slug: 'forbidden-category', title: 'Forbidden' },
    });
    expect(write.status()).toBe(403);
    await page.goto('/admin/service-catalog');
    await expect(page.getByRole('heading', { name: 'Admin access required' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Create category' })).toHaveCount(0);
  });
}

test('@phase7 real applicant submission admin review suspension and reactivation', async ({
  browser,
}) => {
  const tech = await browser.newContext({
    baseURL: 'https://localhost:3443',
    ignoreHTTPSErrors: false,
  });
  const admin = await browser.newContext({
    baseURL: 'https://localhost:3443',
    ignoreHTTPSErrors: false,
  });
  try {
    const csrf = await identity(tech, 'phase7_applicant');
    const headers = { Origin: 'https://localhost:3443', 'X-CSRF-Token': csrf };
    const profile = await tech.request.patch('/api/backend/v1/technician/profile', {
      headers,
      data: {
        display_name: 'Phase7 Isolated Applicant',
        preferred_language: 'en',
        years_experience: 3,
        professional_description:
          'Dedicated isolated applicant profile for automated management acceptance.',
      },
    });
    expect(profile.status()).toBe(200);
    const services = (await (await tech.request.get('/api/backend/v1/services')).json()) as {
      slug: string;
    }[];
    expect(
      (
        await tech.request.put('/api/backend/v1/technician/services', {
          headers,
          data: { skills: [{ service_slug: services[0].slug, years_experience: 3 }] },
        })
      ).status(),
    ).toBe(200);
    expect(
      (
        await tech.request.put('/api/backend/v1/technician/coverage', {
          headers,
          data: {
            areas: [
              {
                area_name: 'Phase7 isolated area',
                city: 'Pune',
                state: 'Maharashtra',
                postal_code: '411001',
                is_active: true,
              },
            ],
          },
        })
      ).status(),
    ).toBe(200);
    expect(
      (
        await tech.request.post('/api/backend/v1/technician/verification/submit', {
          headers,
          data: {},
        })
      ).status(),
    ).toBe(200);
    await identity(admin);
    const page = await admin.newPage();
    await page.goto('/admin/technicians');
    await page.getByRole('button', { name: /Phase7 Isolated Applicant/ }).click();
    await page.getByLabel('Review note').fill('Isolated admin acceptance review.');
    await page.getByRole('button', { name: 'Approve', exact: true }).click();
    await expect(page.getByRole('status')).toContainText('approved');
    expect(
      (await (await tech.request.get('/api/backend/v1/technician/verification')).json())
        .verification_status,
    ).toBe('approved');
    await page.getByLabel('Account-status reason').fill('Isolated suspension acceptance test.');
    await page.getByRole('button', { name: 'Suspend account' }).click();
    await expect(page.getByRole('status')).toContainText('Account suspended.');
    expect((await tech.request.get('/api/backend/v1/technician/profile')).status()).toBe(403);
    await page.getByLabel('Account-status reason').fill('Isolated reactivation acceptance test.');
    await page.getByRole('button', { name: 'Reactivate account' }).click();
    await expect(page.getByRole('status')).toContainText('Account reactivated.');
    expect((await tech.request.get('/api/backend/v1/technician/profile')).status()).toBe(200);
  } finally {
    await tech.close();
    await admin.close();
  }
});

test('@phase7 queue pagination and review history controls request bounded pages', async ({
  page,
  context,
}) => {
  await identity(context);
  const queue = (await (
    await page.request.get('/api/backend/v1/admin/technicians?limit=1')
  ).json()) as { user_id: string; display_name: string }[];
  const dossier = (await (
    await page.request.get(`/api/backend/v1/admin/technicians/${queue[0].user_id}`)
  ).json()) as { reviews: unknown[] };
  const offsets: string[] = [];
  // Isolated UI contract fixture, separate from the real API acceptance above.
  await page.route('**/api/backend/v1/admin/technicians?*', (route) => {
    const offset = new URL(route.request().url()).searchParams.get('offset') ?? '0';
    offsets.push(offset);
    return route.fulfill({
      json:
        offset === '50'
          ? []
          : Array.from({ length: 50 }, (_, index) => ({
              ...queue[0],
              user_id: `${queue[0].user_id}-${index}`,
              display_name: `Isolated queue ${index}`,
            })),
    });
  });
  await page.route('**/api/backend/v1/admin/technicians/*', (route) =>
    route.fulfill({
      json: {
        ...dossier,
        reviews: new URL(route.request().url()).searchParams.has('review_offset')
          ? []
          : Array.from({ length: 50 }, (_, index) => ({
              id: String(index),
              decision: 'rejected',
              note: 'Isolated history fixture',
              created_at: '2026-11-30T00:00:00Z',
            })),
      },
    }),
  );
  await page.goto('/admin/technicians');
  await page.getByRole('button', { name: /Isolated queue 0 / }).click();
  await page.getByRole('button', { name: 'Older reviews' }).click();
  await expect(page.getByRole('button', { name: 'Newer reviews' })).toBeEnabled();
  await page.getByRole('button', { name: 'Newer reviews' }).click();
  await expect(page.getByText('Admin review history', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Next technicians' }).click();
  await expect(page.getByText('No technician records match this status.')).toBeVisible();
  await page.getByRole('button', { name: 'Previous technicians' }).click();
  await expect(page.getByRole('button', { name: /Isolated queue 0 / })).toBeVisible();
  expect(offsets).toEqual(expect.arrayContaining(['0', '50']));
});
