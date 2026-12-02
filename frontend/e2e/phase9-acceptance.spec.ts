import { test, expect, type Browser, type Page } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { randomUUID, createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import path from 'node:path';

const origin = 'https://localhost:3443';
test.use({ baseURL: origin, ignoreHTTPSErrors: false });
test.beforeEach(() =>
  test.skip(
    process.env.FIXNEAR_E2E_PHASE9_CLOSURE !== '1',
    'Requires guarded real local DB and filesystem storage',
  ),
);
async function actor(browser: Browser, role: string, width: number) {
  const context = await browser.newContext({
    baseURL: origin,
    ignoreHTTPSErrors: false,
    viewport: { width, height: 900 },
    reducedMotion: 'reduce',
  });
  const tokens = JSON.parse(readFileSync(process.env.FIXNEAR_PHASE9_TOKEN_FILE!, 'utf8'));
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
  return { page, context };
}
async function api(page: Page, endpoint: string, body?: unknown) {
  return page.evaluate(
    async ({ endpoint, body, key }) => {
      const session = await fetch('/api/auth/session');
      if (!session.ok) throw new Error('Real session bootstrap failed');
      const { csrfToken } = await session.json();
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
async function axe(page: Page) {
  await expect(page).toHaveTitle(/FixNear/);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
}
const root = 'customer/homepassport';
for (const [index, width] of [320, 390, 768, 1440].entries()) {
  test(`@phase9 closure real booking repair private filesystem documents and selectors ${width}px`, async ({
    browser,
  }) => {
    test.setTimeout(180000);
    // Each test creates a collection via real endpoints. Respect the default
    // 300-request network window rather than disabling/raising application limits.
    await new Promise((resolve) => setTimeout(resolve, 61000));
    const owner = await actor(browser, 'phase8_customer', width);
    const other = await actor(browser, 'phase8_other', width);
    const tech = await actor(browser, 'phase8_tech_a', width);
    const page = owner.page;
    try {
      // More than one selector page, all created through real authorized APIs.
      for (let i = 0; i < 26; i++) {
        const created = await api(page, `${root}/appliances`, {
          name: `Closure ${width} equipment ${i.toString().padStart(2, '0')}`,
          category: 'air_conditioner',
          brand: 'Customer entered',
          model_number: 'Local test',
          serial_number: 'PRIVATE-CLOSURE-SERIAL',
        });
        expect(created.status).toBe(201);
      }
      const applianceResult = await api(
        page,
        `${root}/appliances?q=${encodeURIComponent(`Closure ${width} equipment 00`)}`,
      );
      expect(applianceResult.status).toBe(200);
      expect(applianceResult.body.total).toBe(1);
      const applianceId = applianceResult.body.items[0].id as string;
      // Populate a second nested-history page through the actual customer history API.
      for (let i = 0; i < 26; i++)
        expect(
          (
            await api(page, `${root}/appliances/${applianceId}/service-history`, {
              service_date: '2025-01-01',
              service_category: 'air_conditioner',
              work_performed: `Isolated older service ${i}`,
            })
          ).status,
        ).toBe(201);
      await page.goto(`/dashboard/homepassport/${applianceId}`);
      await expect(
        page.getByRole('button', { name: 'Next service history', exact: true }),
      ).toBeEnabled();
      await axe(page);
      await page.getByRole('button', { name: 'Next service history', exact: true }).click();
      await expect(page.getByText('service history · page 2', { exact: true })).toBeVisible();
      await expect(
        page.getByRole('button', { name: 'Next service history', exact: true }),
      ).toBeDisabled();
      await axe(page);
      await page.goto('/bookings/new?service=ac-repair');
      await expect(page.locator('#booking-appliance')).toBeEnabled();
      await page.getByRole('button', { name: 'Next appliances', exact: true }).click();
      await expect(page.locator('#booking-appliance-state')).toContainText('Showing 26');
      await page.locator('#booking-appliance-search').fill(`Closure ${width} equipment 00`);
      await expect(page.locator('#booking-appliance-state')).toContainText('of 1 appliances');
      await page.locator('#booking-appliance').selectOption(applianceId);
      await page
        .getByLabel('What is happening?')
        .fill('Isolated service acceptance: cooling stops unexpectedly.');
      await page.getByLabel('Recipient name').fill('Isolated local customer');
      await page.getByLabel('Address line 1', { exact: true }).fill('99 Isolated Acceptance Road');
      await page.getByLabel('Locality / area').fill('Kothrud');
      await page.getByLabel('Postal code').fill('411038');
      const date = new Date(Date.now() + (45 + index) * 86400000).toISOString().slice(0, 10);
      await page.locator('#preferred-date').fill(date);
      await axe(page);
      await page.getByRole('button', { name: 'Review booking request', exact: true }).click();
      await page.getByRole('button', { name: 'Confirm booking request', exact: true }).click();
      await expect(page).toHaveURL(/\/bookings\/[a-f0-9-]{36}$/);
      const bookingId = new URL(page.url()).pathname.split('/').at(-1)!;
      const booking = await api(page, `customer/bookings/${bookingId}`);
      expect(booking.body.appliance_id).toBe(applianceId);
      await page.getByRole('button', { name: 'Find Technician', exact: true }).click();
      await expect(page.getByText('2 pending invitation(s).', { exact: false })).toBeVisible();
      const inbox = await api(tech.page, 'technician/job-requests');
      const offer = inbox.body.find(
        (row: { preferred_date: string }) => row.preferred_date === date,
      );
      expect(offer).toBeTruthy();
      expect(
        (
          await api(tech.page, `technician/job-requests/${offer.id}/decision`, {
            decision: 'accept',
          })
        ).status,
      ).toBe(200);
      const transition = async (action: string) => {
        const response = await api(tech.page, `technician/bookings/${bookingId}/transitions`, {
          action,
          note: 'Isolated local lifecycle acceptance',
        });
        expect(response.status, JSON.stringify(response.body)).toBe(200);
      };
      await transition('start_inspection');
      const quote = await api(tech.page, `technician/bookings/${bookingId}/quotes`, {
        items: [
          {
            line_type: 'labour',
            description: 'Isolated accepted test work',
            quantity: 1,
            unit_amount_paise: 10000,
          },
        ],
        expires_at: new Date(Date.now() + 86400000).toISOString(),
      });
      expect(quote.status).toBe(200);
      const quoteId = quote.body.quotes.at(-1).id;
      expect(
        (
          await api(page, `customer/bookings/${bookingId}/quotes/${quoteId}/decision`, {
            decision: 'approved',
          })
        ).status,
      ).toBe(200);
      await transition('start_work');
      await transition('complete');
      const history = await api(page, `${root}/appliances/${applianceId}`);
      expect(
        history.body.service_history.find(
          (row: { booking_id: string }) => row.booking_id === bookingId,
        ),
      ).toMatchObject({ source: 'fixnear_verified', appliance_id: applianceId });
      expect(
        (await api(other.page, `${root}/appliances/${applianceId}?history_offset=25`)).status,
      ).toBe(404);
      const invalid = await api(other.page, 'customer/bookings', {
        ...{
          service_slug: 'ac-repair',
          problem_description: 'Isolated unauthorized appliance link attempt',
          preferred_date: date,
          preferred_start: '09:00',
          preferred_end: '12:00',
          timezone_name: 'Asia/Kolkata',
          new_address: {
            label: 'Test',
            recipient_name: 'Other',
            address_line1: '1 Isolated Road',
            locality: 'Kothrud',
            city: 'Pune',
            state: 'Maharashtra',
            postal_code: '411038',
          },
        },
        appliance_id: applianceId,
      });
      expect(invalid.status).toBe(422);
      const foreignAppliance = await api(other.page, `${root}/appliances`, {
        name: 'Other private appliance',
        category: 'other',
        brand: 'Entered',
        model_number: 'Entered',
      });
      const unrelatedWarranty = await api(other.page, `${root}/warranties`, {
        appliance_id: foreignAppliance.body.id,
        booking_id: bookingId,
        warranty_type: 'service',
        provider: 'Isolated unauthorized association',
        start_date: '2025-01-01',
        end_date: '2027-01-01',
        create_expiry_reminder: false,
      });
      expect(unrelatedWarranty.status).toBe(422);
      // Actual private upload through UI/XHR, confirmation, filesystem, then download.
      await page.goto(`/dashboard/documents?appliance=${applianceId}`);
      await expect(
        page.getByRole('button', { name: 'Upload document', exact: true }),
      ).toBeVisible();
      await expect(page.locator('#document-appliance')).toBeEnabled();
      await page.locator('#document-appliance-search').fill(`Closure ${width} equipment 00`);
      await expect(page.locator('#document-appliance-state')).toContainText('of 1 appliances');
      await page.locator('#document-appliance').selectOption(applianceId);
      const filename = `isolated-private-${width}.png`;
      const content = readFileSync('e2e/fixtures/private-record.png');
      await page
        .locator('#document-file')
        .setInputFiles({ name: filename, mimeType: 'image/png', buffer: content });
      await axe(page);
      await page.getByRole('button', { name: 'Upload document', exact: true }).click();
      await expect(
        page.getByText(`${filename} stored, validated and available.`, { exact: true }),
      ).toBeVisible();
      const listed = await api(page, `${root}/documents`);
      const document = listed.body.items.find(
        (row: { original_filename: string }) => row.original_filename === filename,
      );
      expect(document).toMatchObject({ appliance_id: applianceId, status: 'available' });
      for (const field of ['storage_key', 'upload_token', 'download_url', 'public_url'])
        expect(document).not.toHaveProperty(field);
      expect(JSON.stringify(document)).not.toMatch(/https?:\/\//);
      for (const denied of [other.page, tech.page]) {
        expect(
          (await api(denied, `media/documents/${document.id}/download-authorization`, {})).status,
        ).toBe(404);
        expect(
          (
            await api(denied, `${root}/documents/upload-intents`, {
              document_type: 'photo',
              original_filename: 'denied.png',
              content_type: 'image/png',
              size_bytes: 100,
              appliance_id: applianceId,
            })
          ).status,
        ).toBeGreaterThanOrEqual(400);
      }
      for (const invalidFile of [
        { content_type: 'text/html', size_bytes: 100 },
        { content_type: 'image/png', size_bytes: 10485761 },
      ]) {
        expect(
          (
            await api(page, `${root}/documents/upload-intents`, {
              document_type: 'photo',
              original_filename: 'invalid.png',
              appliance_id: applianceId,
              ...invalidFile,
            })
          ).status,
        ).toBe(422);
      }
      const invalidBytes = '<html>not an image</html>';
      const badIntent = await api(page, `${root}/documents/upload-intents`, {
        document_type: 'photo',
        original_filename: 'spoofed.png',
        content_type: 'image/png',
        size_bytes: invalidBytes.length,
        appliance_id: applianceId,
      });
      expect(badIntent.status).toBe(201);
      const rejected = await page.evaluate(
        async ({ intent, content }) => {
          const { csrfToken } = await (await fetch('/api/auth/session')).json();
          const response = await fetch(intent.upload_url, {
            method: 'PUT',
            headers: {
              'Content-Type': 'application/octet-stream',
              'X-CSRF-Token': csrfToken,
              'X-Upload-Token': intent.headers['X-Upload-Token'],
            },
            body: content,
          });
          return response.status;
        },
        { intent: badIntent.body, content: invalidBytes },
      );
      expect(rejected).toBe(422);
      expect(
        (
          await api(
            page,
            `media/documents/${badIntent.body.document_id}/download-authorization`,
            {},
          )
        ).status,
      ).toBe(404);
      const grant = await api(page, `media/documents/${document.id}/download-authorization`, {});
      expect(grant.status).toBe(200);
      const fetched = await page.evaluate(
        async ({ id, token }) => {
          const response = await fetch(`/api/backend/v1/media/documents/${id}/content`, {
            headers: { 'X-Download-Token': token },
          });
          const bytes = new Uint8Array(await response.arrayBuffer());
          const hash = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)))
            .map((b) => b.toString(16).padStart(2, '0'))
            .join('');
          return {
            status: response.status,
            bytes: bytes.length,
            sha256: hash,
            cache: response.headers.get('cache-control'),
          };
        },
        { id: document.id, token: grant.body.token },
      );
      expect(fetched.status).toBe(200);
      expect(fetched.bytes).toBeGreaterThan(0);
      expect(fetched.cache).toContain('no-store');
      const downloadEvent = page.waitForEvent('download');
      await page.getByRole('button', { name: `Download ${filename}`, exact: true }).click();
      const download = await downloadEvent;
      const downloaded = readFileSync((await download.path())!);
      expect(createHash('sha256').update(downloaded).digest('hex')).toBe(fetched.sha256);
      const stored = JSON.parse(
        execFileSync(
          path.resolve('../.venv/bin/python'),
          ['-m', 'tests.support.phase9_readback', bookingId, document.id],
          { cwd: path.resolve('../backend'), encoding: 'utf8' },
        ),
      );
      expect(stored.stored_sha256).toBe(fetched.sha256);
      expect(stored.private_file_mode).toBe('0o600');
      expect(stored.provider).toBe('local');
      expect(stored.history_appliance_id).toBe(applianceId);
      expect(stored.document_appliance_id).toBe(applianceId);
      await axe(page);
      await page.screenshot({
        path: `../docs/phase9-evidence/closure/private-vault-${width}.png`,
        fullPage: true,
      });
      await page.goto(`/dashboard/homepassport/${applianceId}`);
      await expect(
        page.getByText('Isolated local lifecycle acceptance', { exact: false }).first(),
      ).toBeVisible();
      await axe(page);
      await page.screenshot({
        path: `../docs/phase9-evidence/closure/repair-history-${width}.png`,
        fullPage: true,
      });
      writeFileSync(
        `../docs/phase9-evidence/closure/acceptance-${width}.json`,
        JSON.stringify(
          {
            width,
            ...stored,
            retrieved: fetched,
            no_api_interception: true,
            strict_tls: true,
            denied_foreign_appliance_link: invalid.status,
            denied_foreign_booking_link: unrelatedWarranty.status,
          },
          null,
          2,
        ),
      );
    } finally {
      await Promise.all([owner.context.close(), other.context.close(), tech.context.close()]);
    }
  });
}
