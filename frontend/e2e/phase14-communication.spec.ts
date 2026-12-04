import { test, expect, type Browser, type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { randomUUID } from 'node:crypto';
import AxeBuilder from '@axe-core/playwright';

// Strict-TLS real BFF/API/PostgreSQL acceptance. Certificate validation is never
// bypassed. Test coordinates exercise validation, not real GPS.
test.beforeEach(() =>
  test.skip(
    process.env.FIXNEAR_E2E_PHASE14 !== '1',
    'Requires explicitly isolated real-local Phase14 harness',
  ),
);
const origin = 'https://localhost:3443';
async function actor(browser: Browser, role: string) {
  const context = await browser.newContext({
    baseURL: origin,
    ignoreHTTPSErrors: false,
    viewport: { width: 390, height: 900 },
  });
  const tokens = JSON.parse(readFileSync(process.env.FIXNEAR_PHASE14_TOKEN_FILE!, 'utf8'));
  await context.addCookies([
    {
      name: '__Host-fixnear-access',
      value: tokens[role],
      url: origin,
      httpOnly: true,
      secure: true,
      sameSite: 'Strict',
    },
  ]);
  const page = await context.newPage();
  await page.goto('/');
  return { context, page };
}
async function api(page: Page, path: string, body?: unknown, method = 'POST') {
  return page.evaluate(
    async ({ path, body, method, key }) => {
      const session = await (await fetch('/api/auth/session')).json();
      const response = await fetch(
        `/api/backend/v1/${path}`,
        body === undefined
          ? {}
          : {
              method,
              headers: {
                'Content-Type': 'application/json',
                'X-CSRF-Token': session.csrfToken,
                'Idempotency-Key': key,
              },
              body: JSON.stringify(body),
            },
      );
      return { status: response.status, body: await response.json() };
    },
    { path, body, method, key: randomUUID() },
  );
}

for (const width of [320, 390, 768, 1440]) {
  test(`Phase14 real private communication reporting revocation and axe ${width}`, async ({
    browser,
  }) => {
    test.setTimeout(180000);
    await new Promise((resolve) => setTimeout(resolve, 61000));
    const owner = await actor(browser, 'phase8_customer');
    const tech = await actor(browser, 'phase8_tech_a');
    const replacement = await actor(browser, 'phase8_tech_b');
    const stranger = await actor(browser, 'phase8_other');
    const admin = await actor(browser, 'admin');
    const actors = [owner, tech, replacement, stranger, admin];
    try {
      for (const a of actors) await a.page.setViewportSize({ width, height: 900 });
      const created = await api(owner.page, 'customer/bookings', {
        service_slug: 'ac-repair',
        problem_description: 'Phase14 isolated communication acceptance',
        preferred_date: new Date(Date.now() + (14000 + width) * 86400000)
          .toISOString()
          .slice(0, 10),
        preferred_start: '09:00',
        preferred_end: '11:00',
        new_address: {
          label: 'Home',
          recipient_name: 'Communication owner',
          address_line1: '14 Private Acceptance Road',
          locality: 'Kothrud',
          city: 'Pune',
          state: 'Maharashtra',
          postal_code: '411038',
          contact_phone: '+919876543210',
        },
      });
      expect(created.status).toBe(201);
      const bid = created.body.id;
      const path = `bookings/${bid}/communication`;
      const eligible = await api(admin.page, `admin/bookings/${bid}/eligible-technicians`);
      expect(eligible.status).toBe(200);
      const a = eligible.body.find(
        (r: { display_name: string }) => r.display_name === 'phase8_tech_a',
      );
      const b = eligible.body.find(
        (r: { display_name: string }) => r.display_name === 'phase8_tech_b',
      );
      expect(a).toBeTruthy();
      expect(b).toBeTruthy();
      expect(
        (
          await api(admin.page, `admin/bookings/${bid}/assign`, {
            technician_user_id: a.user_id,
            note: 'Phase14 reviewed initial assignment',
          })
        ).status,
      ).toBe(200);
      expect((await api(owner.page, path)).body.can_send).toBe(false);
      expect(
        (
          await api(tech.page, `technician/bookings/${bid}/assignment-decision`, {
            decision: 'accept',
          })
        ).status,
      ).toBe(200);
      const privateDetail = await api(tech.page, `technician/bookings/${bid}`);
      expect(privateDetail.status).toBe(200);
      expect(privateDetail.body.address.contact_phone).toBeNull();
      expect(JSON.stringify(privateDetail.body)).not.toContain('+919876543210');
      await owner.page.goto(`/bookings/${bid}/communication`);
      await expect(
        owner.page.getByRole('heading', { name: 'Booking communication', exact: true }),
      ).toBeVisible();
      await expect(
        owner.page.getByText('Calling integration: blocked.', { exact: false }),
      ).toBeVisible();
      const text = `Private communication ${width} <script>doNotExecute</script>`;
      await owner.page.getByLabel('Message to booking participant').fill(text);
      if (width === 320) {
        let lost = false;
        await owner.page.route(
          '**/api/backend/v1/bookings/*/communication/messages',
          async (route) => {
            if (!lost) {
              lost = true;
              const committed = await route.fetch();
              expect(committed.status()).toBe(200);
              await route.abort('connectionreset');
            } else await route.continue();
          },
        );
        await owner.page.getByRole('button', { name: 'Send booking message', exact: true }).click();
        await expect(
          owner.page.getByRole('alert').filter({ hasText: 'Change was not confirmed' }),
        ).toBeVisible();
        await owner.page.getByRole('button', { name: 'Refresh conversation', exact: true }).click();
        await expect(owner.page.getByRole('list', { name: 'Booking messages' })).toContainText(
          text,
        );
      }
      // The unchanged retry after an actually committed but lost response must
      // reuse its key; the recipient below still sees exactly one persisted row.
      await owner.page.getByRole('button', { name: 'Send booking message', exact: true }).click();
      await expect(owner.page.getByRole('list', { name: 'Booking messages' })).toContainText(text);
      await expect(owner.page.getByRole('status')).toContainText('Message stored');
      expect(await owner.page.locator('script').filter({ hasText: 'doNotExecute' }).count()).toBe(
        0,
      );
      await tech.page.goto(`/technician/bookings/${bid}/communication`);
      await expect(tech.page.getByRole('list', { name: 'Booking messages' })).toContainText(text);
      const persisted = await api(tech.page, path);
      expect(persisted.body.items).toHaveLength(1);
      expect(persisted.body.items[0].state).toBe('stored');
      const messageId = persisted.body.items[0].id;
      await tech.page.getByRole('button', { name: 'Mark received messages read' }).click();
      await expect(tech.page.getByRole('list', { name: 'Booking messages' })).toContainText(
        'Recipient acknowledged',
      );
      await owner.page.getByRole('button', { name: 'Refresh conversation', exact: true }).click();
      await expect(owner.page.getByRole('list', { name: 'Booking messages' })).toContainText(
        'Recipient acknowledged',
      );
      const reply = `Technician job reply ${width}`;
      await tech.page.getByLabel('Message to booking participant').fill(reply);
      await tech.page.getByRole('button', { name: 'Send booking message', exact: true }).click();
      await expect(tech.page.getByRole('status')).toContainText('Message stored');
      await owner.page.getByRole('button', { name: 'Refresh conversation', exact: true }).click();
      await expect(owner.page.getByRole('list', { name: 'Booking messages' })).toContainText(reply);
      await owner.page.getByRole('button', { name: 'Mark received messages read' }).click();
      await expect(owner.page.getByRole('status')).toContainText('acknowledgement was recorded');
      expect((await api(stranger.page, path)).status).toBe(404);
      await stranger.page.goto(`/bookings/${bid}/communication`);
      await expect(
        stranger.page.getByRole('alert').filter({ hasText: 'Conversation unavailable' }),
      ).toContainText('Conversation unavailable');
      await expect(stranger.page.getByText(text, { exact: true })).toHaveCount(0);
      for (const who of [owner, tech, stranger]) {
        expect(
          await who.page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
        ).toBe(true);
        expect(
          (
            await new AxeBuilder({ page: who.page })
              .withTags(['wcag2a', 'wcag2aa', 'wcag21aa'])
              .analyze()
          ).violations,
        ).toEqual([]);
      }
      await tech.page.getByLabel('Reported message (optional)').selectOption(messageId);
      await tech.page
        .getByLabel('Describe the communication problem')
        .fill('Please investigate this unwanted contact.');
      await tech.page.getByRole('button', { name: 'Report and pause contact' }).click();
      await expect(tech.page.getByRole('status')).toContainText('Report recorded');
      await expect(
        tech.page.getByRole('button', { name: 'Send booking message', exact: true }),
      ).toBeDisabled();
      const thread = await api(tech.page, path);
      const rid = thread.body.reports[0].id;
      expect(
        (
          await api(owner.page, `admin/communication-reports/${rid}/evidence`, {
            reason: 'Unauthorized evidence request',
          })
        ).status,
      ).toBe(403);
      await admin.page.goto('/admin/communication-reports');
      await admin.page
        .getByRole('button', { name: `Select report ${rid.slice(0, 8)}`, exact: true })
        .click();
      await admin.page
        .getByLabel('Administrative operational reason')
        .fill('Reviewing the reported unwanted booking contact');
      await admin.page
        .getByRole('button', { name: 'Access reported evidence', exact: true })
        .click();
      await expect(
        admin.page.getByText(`Reported message: ${text}`, { exact: true }),
      ).toBeVisible();
      expect(
        await admin.page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
      ).toBe(true);
      expect(
        (
          await new AxeBuilder({ page: admin.page })
            .withTags(['wcag2a', 'wcag2aa', 'wcag21aa'])
            .analyze()
        ).violations,
      ).toEqual([]);
      await admin.page
        .getByRole('button', { name: 'Resolve and release report restriction' })
        .click();
      await expect(admin.page.getByRole('status')).toContainText(
        'Administrative decision recorded',
      );
      expect((await api(tech.page, path)).body.can_send).toBe(true);
      await owner.page
        .getByLabel('Message to booking participant')
        .fill('Draft intended for the previous technician');
      const oldEpoch = (await api(owner.page, path)).body.epoch;
      expect(
        (
          await api(admin.page, `admin/bookings/${bid}/assign`, {
            technician_user_id: b.user_id,
            note: 'Phase14 reassignment privacy acceptance',
          })
        ).status,
      ).toBe(200);
      expect((await api(tech.page, path)).status).toBe(404);
      expect((await api(replacement.page, path)).body.items).toEqual([]);
      expect((await api(owner.page, path)).body.items).toEqual([]);
      expect(
        (
          await api(owner.page, path + '/messages', {
            body: 'Stale draft must not be redirected',
            epoch: oldEpoch,
          })
        ).status,
      ).toBe(409);
      await owner.page.getByRole('button', { name: 'Refresh conversation', exact: true }).click();
      await expect(owner.page.getByLabel('Message to booking participant')).toHaveValue('');
      await expect(owner.page.getByRole('status')).toContainText('Assignment changed');
      expect(
        (
          await api(owner.page, `customer/bookings/${bid}/cancel`, {
            reason: 'Phase14 communication acceptance complete',
          })
        ).status,
      ).toBe(200);
      expect((await api(replacement.page, path)).body.can_send).toBe(false);
      expect(
        (
          await api(replacement.page, path + '/messages', {
            body: 'No post-termination contact',
            epoch: (await api(replacement.page, path)).body.epoch,
          })
        ).status,
      ).toBe(409);
    } finally {
      for (const a of actors) await a.context.close();
    }
  });
}
