import { authorizeTestWorkspace } from './fixtures/customer-dashboard';
import { expect, test } from '@playwright/test';
test.beforeEach(async ({ page }) => {
  await authorizeTestWorkspace(page);
});
import type { Page } from '@playwright/test';

const ID = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa';
const pdf = Buffer.from('%PDF-1.4\n<< /Type /Catalog >>\n%%EOF');

async function mockVault(page: Page, { failUpload = false, configured = true } = {}) {
  let document: Record<string, unknown> | null = null;
  let puts = 0;
  let confirms = 0;
  await page.route('**/api/auth/session', (route) =>
    route.fulfill({ json: { csrfToken: 'c'.repeat(43) } }),
  );
  await page.route('**/api/backend/v1/**', async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname.replace('/api/backend/v1/', '');
    if (path === 'customer/dashboard') return route.fallback();
    if (path === 'customer/homepassport/documents/upload-intents') {
      document = {
        id: ID,
        appliance_id: null,
        warranty_id: null,
        claim_id: null,
        booking_id: null,
        document_type: 'purchase_invoice',
        original_filename: 'invoice.pdf',
        content_type: 'application/pdf',
        size_bytes: pdf.length,
        status: 'pending_upload',
        created_at: new Date().toISOString(),
      };
      return route.fulfill({
        status: 201,
        json: {
          document_id: ID,
          upload_url: `/api/backend/v1/media/documents/${ID}/content`,
          headers: { 'X-Upload-Token': 'u'.repeat(43) },
          expires_at: new Date(Date.now() + 300000).toISOString(),
        },
      });
    }
    if (path === `media/documents/${ID}/content` && request.method() === 'PUT') {
      puts++;
      expect(request.headers()['x-csrf-token']).toBe('c'.repeat(43));
      expect(request.headers()['x-upload-token']).toBe('u'.repeat(43));
      if (failUpload && puts === 1)
        return route.fulfill({ status: 503, json: { detail: 'Upload interrupted' } });
      expect(request.postDataBuffer()).toEqual(pdf);
      return route.fulfill({ json: { status: 'uploaded' } });
    }
    if (path === `media/documents/${ID}/confirm`) {
      confirms++;
      expect(request.postDataJSON().checksum_sha256).toMatch(/^[a-f0-9]{64}$/);
      if (document) document.status = 'available';
      return route.fulfill({ json: { id: ID, status: 'available' } });
    }
    if (path.endsWith('/download-authorization'))
      return route.fulfill({
        json: { download_path: `media/documents/${ID}/content`, token: 'user-bound-fixture-grant' },
      });
    if (path === `media/documents/${ID}/content`) {
      expect(request.headers()['x-download-token']).toBe('user-bound-fixture-grant');
      return route.fulfill({ contentType: 'application/pdf', body: pdf });
    }
    if (path === `customer/homepassport/documents/${ID}` && request.method() === 'DELETE') {
      document = null;
      return route.fulfill({ status: 204 });
    }
    if (path === 'customer/homepassport/documents')
      return route.fulfill({
        json: {
          items: document ? [document] : [],
          total: document ? 1 : 0,
          upload_available: configured,
        },
      });
    return route.fulfill({ json: { items: [], total: 0 } });
  });
  return { counts: () => ({ puts, confirms }) };
}

for (const width of [390, 1440]) {
  test(`vault validates, confirms, downloads and deletes at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    const state = await mockVault(page);
    await page.goto('/dashboard/documents');
    await expect(page.getByText('No documents yet', { exact: true })).toBeVisible();
    await page
      .getByLabel('File *', { exact: true })
      .setInputFiles({ name: 'invoice.pdf', mimeType: 'application/pdf', buffer: pdf });
    await page.getByRole('button', { name: 'Upload document', exact: true }).click();
    await expect(page.getByText('invoice.pdf stored, validated and available.')).toBeVisible();
    expect(state.counts()).toEqual({ puts: 1, confirms: 1 });
    await expect(page.getByLabel('Download invoice.pdf')).toBeVisible();
    const download = page.waitForEvent('download');
    await page.getByLabel('Download invoice.pdf').click();
    expect((await download).suggestedFilename()).toBe('invoice.pdf');
    const fits = await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth + 1,
    );
    expect(fits).toBe(true);
    await page.getByLabel('Delete invoice.pdf').click();
    await page.getByRole('button', { name: 'Confirm delete' }).click();
    await expect(page.getByText('No documents yet', { exact: true })).toBeVisible();
  });
}

test('vault rejects unsafe selection and supports retry without premature success', async ({
  page,
}) => {
  const state = await mockVault(page, { failUpload: true });
  await page.goto('/dashboard/documents');
  const picker = page.getByLabel('File *', { exact: true });
  await picker.setInputFiles({
    name: 'payload.exe',
    mimeType: 'application/x-msdownload',
    buffer: Buffer.from('MZ'),
  });
  await expect(page.getByText('Only JPEG, PNG, WebP or PDF files can be stored.')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Upload document', exact: true })).toBeDisabled();
  await picker.setInputFiles({ name: 'invoice.pdf', mimeType: 'application/pdf', buffer: pdf });
  await page.getByRole('button', { name: 'Upload document', exact: true }).click();
  await expect(page.getByText(/Upload rejected or interrupted/)).toBeVisible();
  expect(state.counts()).toEqual({ puts: 1, confirms: 0 });
  await expect(page.getByText('invoice.pdf stored, validated and available.')).toHaveCount(0);
  await page.getByRole('button', { name: 'Upload document', exact: true }).click();
  await expect(page.getByText('invoice.pdf stored, validated and available.')).toBeVisible();
  expect(state.counts()).toEqual({ puts: 2, confirms: 1 });
});

test('unconfigured vault has no decorative upload control', async ({ page }) => {
  await mockVault(page, { configured: false });
  await page.goto('/dashboard/documents');
  await expect(page.getByText('Uploads are not configured', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Upload document', exact: true })).toHaveCount(0);
});
