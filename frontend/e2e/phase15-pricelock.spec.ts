import { test, expect, type Browser, type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { randomUUID } from 'node:crypto';
import AxeBuilder from '@axe-core/playwright';

// Phase15 PriceLock real-browser acceptance: real browser -> Next.js BFF ->
// FastAPI -> PostgreSQL. Strict TLS; certificates are never bypassed. Gated
// behind FIXNEAR_E2E_PHASE15=1 plus a real isolated harness token file and a
// running PostgreSQL-backed stack, neither of which exists in this sandbox,
// so this spec is documented as BLOCKED rather than faked.
test.beforeEach(() =>
  test.skip(
    process.env.FIXNEAR_E2E_PHASE15 !== '1',
    'Requires explicitly isolated real-local Phase15 harness',
  ),
);
const origin = 'https://localhost:3443';

async function actor(browser: Browser, role: string) {
  const context = await browser.newContext({
    baseURL: origin,
    ignoreHTTPSErrors: false,
    viewport: { width: 390, height: 900 },
  });
  const tokens = JSON.parse(readFileSync(process.env.FIXNEAR_PHASE15_TOKEN_FILE!, 'utf8'));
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

async function api(
  page: Page,
  path: string,
  body?: unknown,
  method = 'POST',
  idempotencyKey = randomUUID(),
) {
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
    { path, body, method, key: idempotencyKey },
  );
}

function quoteItems(laborPaise = 90_000) {
  return [
    {
      line_type: 'inspection',
      description: 'Inspection charge',
      quantity: 1,
      unit_amount_paise: 25_000,
    },
    {
      line_type: 'labour',
      description: 'Repair labor',
      quantity: 2,
      unit_amount_paise: laborPaise,
    },
    {
      line_type: 'part',
      description: 'Replacement filter',
      quantity: 2,
      unit_amount_paise: 12_500,
      warranty_note: '90-day seller warranty on the part itself.',
      return_note: 'Return to the selling technician within 7 days if unopened.',
    },
    {
      line_type: 'additional_fee',
      description: 'Travel fee',
      quantity: 1,
      unit_amount_paise: 5_000,
    },
  ];
}

// Every viewport mutates the same persisted platform-fee policy. Run these
// against one isolated CI database sequentially rather than racing global rules.
test.describe.configure({ mode: 'serial' });

for (const [viewportIndex, width] of [320, 390, 768, 1440].entries()) {
  test(`Phase15 PriceLock quote acceptance invoices and audits ${width}`, async ({ browser }) => {
    test.setTimeout(240000);
    const customer = await actor(browser, 'phase8_customer');
    const tech = await actor(browser, 'phase8_tech_a');
    const stranger = await actor(browser, 'phase8_other');
    const admin = await actor(browser, 'admin');
    const actors = [customer, tech, stranger, admin];
    try {
      for (const a of actors) await a.page.setViewportSize({ width, height: 900 });

      // 1. Customer books; admin assigns the eligible technician; tech inspects.
      const created = await api(customer.page, 'customer/bookings', {
        service_slug: 'ac-repair',
        problem_description: `Phase15 PriceLock acceptance at width ${width}`,
        // Active bookings remain after each viewport. Distinct dates prevent
        // the real technician schedule guard from rejecting later assignments.
        preferred_date: new Date(Date.now() + (15 + 3 * viewportIndex) * 86400000)
          .toISOString()
          .slice(0, 10),
        preferred_start: '09:00',
        preferred_end: '12:00',
        timezone_name: 'Asia/Kolkata',
        address: {
          label: 'Home',
          recipient_name: 'Phase15 Customer',
          address_line1: '15 Test Layout',
          locality: 'Kothrud',
          city: 'Pune',
          state: 'Maharashtra',
          postal_code: '411038',
          latitude: 18.5074,
          longitude: 73.8077,
        },
      });
      expect(created.status).toBe(201);
      const bookingId = created.body.id as string;

      const eligible = await api(
        admin.page,
        `admin/bookings/${bookingId}/eligible-technicians`,
        undefined,
        'GET',
      );
      expect(eligible.status).toBe(200);
      const technicianId = (eligible.body as { user_id: string }[])[0].user_id;
      const assigned = await api(admin.page, `admin/bookings/${bookingId}/assign`, {
        technician_user_id: technicianId,
        note: 'Phase15 PriceLock acceptance assignment.',
      });
      expect(assigned.status).toBe(200);
      const accepted = await api(
        tech.page,
        `technician/bookings/${bookingId}/assignment-decision`,
        {
          decision: 'accept',
        },
      );
      expect(accepted.status).toBe(200);
      const inspected = await api(tech.page, `technician/bookings/${bookingId}/transitions`, {
        action: 'start_inspection',
      });
      expect(inspected.status).toBe(200);

      // 2. Technician issues an itemized quote with seller-disclosed parts.
      const quoted = await api(tech.page, `technician/bookings/${bookingId}/quotes`, {
        items: quoteItems(),
        expires_at: new Date(Date.now() + 14 * 86400000).toISOString(),
        technician_notes: 'Phase15 acceptance quote.',
      });
      expect(quoted.status).toBe(200);
      const quote = (
        quoted.body.quotes as { id: string; version: number; total_paise: number }[]
      ).at(-1)!;

      // 3. Breakdown is an estimate before acceptance.
      const estimate = await api(
        customer.page,
        `customer/bookings/${bookingId}/price-breakdown`,
        undefined,
        'GET',
      );
      expect(estimate.status).toBe(200);
      expect(estimate.body.price_state).toBe('estimated_quote');
      expect(estimate.body.final_payable_state).toBe('estimated');
      expect(estimate.body.accepted_quote).toBeNull();
      const partsSection = (
        estimate.body.current_quote.sections as {
          key: string;
          lines: { seller_name: string | null }[];
        }[]
      ).find((section) => section.key === 'parts')!;
      expect(partsSection.lines[0].seller_name).toBeTruthy();

      // A stranger never sees this booking or its price.
      const strangerBreakdown = await api(
        stranger.page,
        `customer/bookings/${bookingId}/price-breakdown`,
        undefined,
        'GET',
      );
      expect(strangerBreakdown.status).toBe(404);
      for (const [page, path, expected] of [
        [tech.page, `technician/bookings/${bookingId}/price-breakdown`, 200],
        [admin.page, `admin/bookings/${bookingId}/price-breakdown`, 200],
        [customer.page, `admin/bookings/${bookingId}/price-breakdown`, 403],
        [tech.page, `admin/bookings/${bookingId}/price-breakdown`, 403],
        [stranger.page, `customer/bookings/${bookingId}`, 404],
      ] as const) {
        expect((await api(page, path, undefined, 'GET')).status).toBe(expected);
      }
      expect((await api(customer.page, `admin/bookings/${bookingId}/invoice`, {})).status).toBe(
        403,
      );
      expect((await api(tech.page, `admin/bookings/${bookingId}/invoice`, {})).status).toBe(403);

      // 4. Two distinct customer sessions race to approve the same version.
      // Distinct idempotency keys ensure the conflict is resolved by the real
      // booking/quote transaction, not by same-key replay caching.
      const concurrentCustomer = await actor(browser, 'phase8_customer');
      actors.push(concurrentCustomer);
      const decisions = await Promise.all([
        api(customer.page, `customer/bookings/${bookingId}/quotes/${quote.id}/decision`, {
          decision: 'approved',
        }),
        api(concurrentCustomer.page, `customer/bookings/${bookingId}/quotes/${quote.id}/decision`, {
          decision: 'approved',
        }),
      ]);
      expect(decisions.map((decision) => decision.status).sort()).toEqual([200, 409]);
      const confirmed = await api(
        customer.page,
        `customer/bookings/${bookingId}/price-breakdown`,
        undefined,
        'GET',
      );
      expect(confirmed.status).toBe(200);
      expect(confirmed.body.price_state).toBe('confirmed_quote');
      expect(confirmed.body.final_payable_state).toBe('confirmed');
      expect(confirmed.body.accepted_quote.version).toBe(quote.version);
      expect(confirmed.body.final_payable_paise).toBe(quote.total_paise);

      // Re-approving the same version conflicts; the version is immutable.
      const redecide = await api(
        customer.page,
        `customer/bookings/${bookingId}/quotes/${quote.id}/decision`,
        { decision: 'approved' },
      );
      expect(redecide.status).toBe(409);

      // 5. A revision requires a reason and creates a new pending version.
      const noReason = await api(tech.page, `technician/bookings/${bookingId}/quotes`, {
        items: quoteItems(95_000),
        expires_at: new Date(Date.now() + 14 * 86400000).toISOString(),
      });
      expect(noReason.status).toBe(422);
      const revised = await api(tech.page, `technician/bookings/${bookingId}/quotes`, {
        items: quoteItems(95_000),
        expires_at: new Date(Date.now() + 14 * 86400000).toISOString(),
        revision_reason: 'Deeper inspection found an additional sealed-system repair.',
      });
      expect(revised.status).toBe(200);
      const history = await api(
        customer.page,
        `customer/bookings/${bookingId}/price-breakdown`,
        undefined,
        'GET',
      );
      expect(history.body.quote_history.length).toBe(2);
      expect(history.body.quote_history[1].revision_reason).toContain('sealed-system');
      const revisedQuote = (
        revised.body.quotes as { id: string; version: number; total_paise: number }[]
      ).at(-1)!;
      expect(revisedQuote.version).toBe(quote.version + 1);
      const acceptedRevision = await api(
        customer.page,
        `customer/bookings/${bookingId}/quotes/${revisedQuote.id}/decision`,
        { decision: 'approved' },
      );
      expect(acceptedRevision.status).toBe(200);
      const acceptedHistory = await api(
        customer.page,
        `customer/bookings/${bookingId}/price-breakdown`,
        undefined,
        'GET',
      );
      expect(acceptedHistory.body.accepted_quote.version).toBe(revisedQuote.version);
      expect(acceptedHistory.body.quote_history[0].total_paise).toBe(quote.total_paise);

      // 6. Admin generates the invoice from the accepted current version and credits it.
      const invoice = await api(admin.page, `admin/bookings/${bookingId}/invoice`, {});
      expect(invoice.status).toBe(200);
      expect(invoice.body.invoice_number).toMatch(/^FN-INV-\d{4}-\d{6}$/);
      expect(invoice.body.total_paise).toBe(revisedQuote.total_paise);
      const replay = await api(admin.page, `admin/bookings/${bookingId}/invoice`, {});
      expect(replay.status).toBe(200);
      expect(replay.body.id).toBe(invoice.body.id);
      const retrieved = await api(
        admin.page,
        `admin/invoices/${invoice.body.id}`,
        undefined,
        'GET',
      );
      expect(retrieved.status).toBe(200);
      expect(retrieved.body.quote_id).toBe(revisedQuote.id);
      expect(retrieved.body.quote_version).toBe(revisedQuote.version);
      expect(retrieved.body.total_paise).toBe(revisedQuote.total_paise);
      for (const page of [customer.page, tech.page, stranger.page]) {
        expect(
          (await api(page, `admin/invoices/${invoice.body.id}`, undefined, 'GET')).status,
        ).toBe(403);
      }

      const creditKey = randomUUID();
      const creditBody = {
        amount_paise: 25_000,
        reason: 'Goodwill adjustment recorded after the Phase15 acceptance review.',
      };
      const credit = await api(
        admin.page,
        `admin/invoices/${invoice.body.id}/credit-notes`,
        creditBody,
        'POST',
        creditKey,
      );
      expect(credit.status).toBe(200);
      expect(credit.body.status).toBe('partially_credited');
      expect(credit.body.net_payable_paise).toBe(revisedQuote.total_paise - 25_000);
      const creditReplay = await api(
        admin.page,
        `admin/invoices/${invoice.body.id}/credit-notes`,
        creditBody,
        'POST',
        creditKey,
      );
      expect(creditReplay.status).toBe(200);
      expect(creditReplay.body.credit_notes).toHaveLength(1);
      const excess = await api(admin.page, `admin/invoices/${invoice.body.id}/credit-notes`, {
        amount_paise: revisedQuote.total_paise,
        reason: 'This must exceed the remaining creditable amount.',
      });
      expect(excess.status).toBe(422);
      expect(excess.body.detail.code).toBe('credit_amount_exceeds_remaining');
      expect(
        (await api(customer.page, `admin/invoices/${invoice.body.id}/credit-notes`, creditBody))
          .status,
      ).toBe(403);

      // The customer sees the invoice on the booking detail page.
      const detail = await api(customer.page, `customer/bookings/${bookingId}`, undefined, 'GET');
      expect(detail.status).toBe(200);
      expect((detail.body.invoices as { id: string }[]).map((entry) => entry.id)).toContain(
        invoice.body.id,
      );

      // 7. Admin pricing rules: platform fee applies to new quotes only; the
      // discount policy stays reserved and cannot be activated.
      const feeEnabled = await api(admin.page, 'admin/pricing/rules/platform_fee', {
        is_enabled: true,
        amount_paise: 7_900,
        reason: 'Phase15 acceptance enabled the pilot platform fee.',
      });
      expect(feeEnabled.status).toBe(200);
      const discountBlocked = await api(admin.page, 'admin/pricing/rules/discount', {
        is_enabled: true,
        reason: 'Phase15 acceptance must not activate referral pricing.',
      });
      expect(discountBlocked.status).toBe(422);
      expect(discountBlocked.body.detail.code).toBe('discount_rule_reserved');
      const overview = await api(admin.page, 'admin/pricing/overview', undefined, 'GET');
      expect(overview.status).toBe(200);
      const auditActions = (overview.body.audit_events as { action: string }[]).map(
        (event) => event.action,
      );
      expect(auditActions).toContain('created');
      for (const page of [customer.page, tech.page, stranger.page]) {
        expect((await api(page, 'admin/pricing/overview', undefined, 'GET')).status).toBe(403);
        expect((await api(page, 'admin/invoices', undefined, 'GET')).status).toBe(403);
      }
      const postFee = await api(
        customer.page,
        `customer/bookings/${bookingId}/price-breakdown`,
        undefined,
        'GET',
      );
      expect(postFee.body.accepted_quote.version).toBe(revisedQuote.version);
      expect(postFee.body.final_payable_paise).toBe(revisedQuote.total_paise);
      const feeDisabled = await api(admin.page, 'admin/pricing/rules/platform_fee', {
        is_enabled: false,
        reason: 'End the isolated viewport acceptance rule configuration.',
      });
      expect(feeDisabled.status).toBe(200);

      // 8. Customer-facing UI renders the confirmed price and is accessible.
      await customer.page.goto(`/bookings/${bookingId}`);
      await expect(
        customer.page.getByRole('heading', { name: 'Transparent price breakdown' }),
      ).toBeVisible();
      await admin.page.goto('/admin/pricing');
      await expect(
        admin.page.getByRole('heading', { name: 'Pricing rules and reference prices' }),
      ).toBeVisible();
      await admin.page.goto('/admin/invoices');
      await expect(
        admin.page.getByRole('heading', { name: 'Invoices and credit notes' }),
      ).toBeVisible();
      await tech.page.goto(`/technician/bookings/${bookingId}`);
      await expect(
        tech.page.getByRole('heading', { name: 'Transparent price breakdown' }),
      ).toBeVisible();
      for (const page of [customer.page, tech.page, admin.page]) {
        const results = await new AxeBuilder({ page })
          .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
          .analyze();
        expect(results.violations).toEqual([]);
      }
    } finally {
      for (const a of actors) await a.context.close();
    }
  });
}
