import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';
import { test } from 'node:test';

// Load the real client modules through Node's TypeScript stripping, exactly
// like tests/catalog-pagination.test.mjs, so these assertions exercise the
// shipped request layer (paths, methods, idempotency keys, CSRF) rather than
// a re-implementation.
const asModule = (source) =>
  `data:text/javascript;base64,${Buffer.from(stripTypeScriptTypes(source)).toString('base64')}`;
const client = asModule(readFileSync(new URL('../lib/api/client.ts', import.meta.url), 'utf8'));
const bookingsModule = asModule(
  readFileSync(new URL('../lib/api/bookings.ts', import.meta.url), 'utf8').replaceAll(
    '@/lib/api/client',
    client,
  ),
);
const bookings = await import(bookingsModule);
const pricing = await import(
  asModule(
    readFileSync(new URL('../lib/api/pricing.ts', import.meta.url), 'utf8')
      .replaceAll('@/lib/api/client', client)
      .replaceAll("from '@/lib/api/bookings'", `from ${JSON.stringify(bookingsModule)}`),
  )
);

function mockFetch(t, handler) {
  const previous = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (input, init) => {
    calls.push({ url: String(input), init });
    return handler(String(input), init ?? {});
  };
  t.after(() => {
    globalThis.fetch = previous;
  });
  return calls;
}

function sessionAndApi(handler) {
  return async (url, init) => {
    if (url === '/api/auth/session') {
      return Response.json({ csrfToken: 'c'.repeat(43) });
    }
    return handler(url, init);
  };
}

const BREAKDOWN = {
  booking_id: 'b1',
  booking_reference: 'FN-B1',
  currency: 'INR',
  generated_at: '2026-12-04T00:00:00Z',
  price_state: 'confirmed_quote',
  base_price: { is_configured: false, amount_paise: null, note: 'none' },
  current_quote: null,
  final_payable_paise: 245000,
  final_payable_state: 'confirmed',
  final_payable_note: 'note',
  accepted_quote: {
    id: 'q1',
    version: 1,
    total_paise: 245000,
    currency: 'INR',
    decision_by_user_id: 'c1',
    decided_at: '2026-12-04T00:00:00Z',
  },
  quote_history: [],
  platform_policies_note: 'none',
  disclosures: [],
};

test('customer, technician, and admin breakdown fetchers target their own authorized routes', async (t) => {
  const calls = mockFetch(
    t,
    sessionAndApi(async () => Response.json(BREAKDOWN)),
  );

  const customer = await bookings.getCustomerPriceBreakdown('b1');
  const technician = await bookings.getTechnicianPriceBreakdown('b1');
  const admin = await bookings.getAdminPriceBreakdown('b1');

  assert.equal(customer.accepted_quote.version, 1);
  assert.equal(technician.accepted_quote.version, 1);
  assert.equal(admin.accepted_quote.version, 1);
  assert.deepEqual(
    calls.map((call) => call.url),
    [
      '/api/backend/v1/customer/bookings/b1/price-breakdown',
      '/api/backend/v1/technician/bookings/b1/price-breakdown',
      '/api/backend/v1/admin/bookings/b1/price-breakdown',
    ],
  );
  for (const call of calls) {
    assert.equal(call.init.credentials, 'same-origin');
    assert.equal(call.init.cache, 'no-store');
  }
});

test('pricing overview loads rules, base prices, and audits with bounded pagination', async (t) => {
  const calls = mockFetch(
    t,
    sessionAndApi(async () =>
      Response.json({ rules: [], service_base_prices: [], audit_events: [], audit_total: 0 }),
    ),
  );

  await pricing.getPricingOverview({ limit: 25, offset: 50 });
  assert.equal(calls[0].url, '/api/backend/v1/admin/pricing/overview?limit=25&offset=50');
});

test('pricing rule and base price updates POST with idempotency keys and CSRF', async (t) => {
  const calls = mockFetch(
    t,
    sessionAndApi(async (url) =>
      Response.json(
        url.includes('/rules/')
          ? { id: 'r1', rule_key: 'platform_fee', is_enabled: true }
          : { service_id: 's1', base_price_paise: 149900, is_active: true },
      ),
    ),
  );

  await pricing.updatePricingRule(
    'platform_fee',
    { is_enabled: true, reason: 'Pilot fee decided in operations review.', amount_paise: 7900 },
    'key-1',
  );
  await pricing.updateServiceBasePrice(
    's1',
    { base_price_paise: 149900, reason: 'Publish the pilot reference price.' },
    'key-2',
  );
  const apiCalls = calls.filter((call) => call.url.startsWith('/api/backend/'));

  assert.equal(apiCalls[0].url, '/api/backend/v1/admin/pricing/rules/platform_fee');
  assert.equal(apiCalls[0].init.method, 'POST');
  assert.equal(apiCalls[0].init.headers.get('Idempotency-Key'), 'key-1');
  assert.equal(apiCalls[0].init.headers.get('X-CSRF-Token'), 'c'.repeat(43));
  assert.deepEqual(JSON.parse(apiCalls[0].init.body), {
    is_enabled: true,
    reason: 'Pilot fee decided in operations review.',
    amount_paise: 7900,
  });
  assert.equal(apiCalls[1].url, '/api/backend/v1/admin/pricing/service-base-prices/s1');
  assert.equal(apiCalls[1].init.method, 'POST');
  assert.equal(apiCalls[1].init.headers.get('Idempotency-Key'), 'key-2');
});

test('admin invoice list filters, detail, generation, and credit notes use the Phase 15 routes', async (t) => {
  const calls = mockFetch(
    t,
    sessionAndApi(async (url) => {
      if (url.includes('/credit-notes')) {
        return Response.json({
          id: 'inv1',
          invoice_number: 'FN-INV-2026-000001',
          status: 'partially_credited',
        });
      }
      if (url.startsWith('/api/backend/v1/admin/invoices?')) {
        return Response.json({ items: [], total: 0 });
      }
      if (url.includes('/invoice')) {
        return Response.json({ id: 'inv1', invoice_number: 'FN-INV-2026-000001' });
      }
      return Response.json({ id: 'inv1', invoice_number: 'FN-INV-2026-000001', status: 'issued' });
    }),
  );

  await pricing.listAdminInvoices({ status: 'issued', booking_id: 'b1', limit: 20, offset: 0 });
  assert.equal(
    calls[0].url,
    '/api/backend/v1/admin/invoices?status=issued&booking_id=b1&limit=20&offset=0',
  );

  await pricing.getAdminInvoice('inv1');
  assert.equal(calls[1].url, '/api/backend/v1/admin/invoices/inv1');

  await pricing.generateBookingInvoice('b1', 'gen-key');
  assert.equal(calls[2].url, '/api/backend/v1/admin/bookings/b1/invoice');
  assert.equal(calls[2].init.method, 'POST');
  assert.equal(calls[2].init.headers.get('Idempotency-Key'), 'gen-key');
  assert.equal(calls[2].init.headers.get('X-CSRF-Token'), 'c'.repeat(43));

  await pricing.createInvoiceCreditNote(
    'inv1',
    { amount_paise: 45000, reason: 'Filter replaced under seller warranty at no charge.' },
    'cn-key',
  );
  assert.equal(calls[3].url, '/api/backend/v1/admin/invoices/inv1/credit-notes');
  assert.equal(calls[3].init.method, 'POST');
  assert.equal(calls[3].init.headers.get('Idempotency-Key'), 'cn-key');
  assert.deepEqual(JSON.parse(calls[3].init.body), {
    amount_paise: 45000,
    reason: 'Filter replaced under seller warranty at no charge.',
  });
});

test('invoice and breakdown API errors surface the backend detail code', async (t) => {
  mockFetch(
    t,
    sessionAndApi(async () =>
      Response.json(
        {
          detail: { code: 'invoice_requires_accepted_quote', message: 'Accepted quote required.' },
        },
        { status: 409 },
      ),
    ),
  );

  await assert.rejects(
    () => pricing.generateBookingInvoice('b1', 'key'),
    (error) => {
      assert.equal(error.name, 'FixNearApiError');
      assert.equal(error.status, 409);
      assert.equal(error.code, 'invoice_requires_accepted_quote');
      return true;
    },
  );
});

test('quote creation input carries revision reasons and seller disclosures unchanged', async (t) => {
  const calls = mockFetch(
    t,
    sessionAndApi(async () =>
      Response.json({ id: 'bk1', status: 'quote_pending', quotes: [], invoices: [] }),
    ),
  );

  await bookings.createTechnicianQuote(
    'bk1',
    {
      items: [
        {
          line_type: 'part',
          description: 'Capacitor replacement',
          quantity: 2,
          unit_amount_paise: 45000,
          warranty_note: '90-day seller warranty',
          return_note: 'Return within 7 days if unopened',
          availability_note: 'In stock',
        },
      ],
      expires_at: '2026-12-18T00:00:00.000Z',
      technician_notes: 'Parts supplied by me',
      revision_reason: 'Deeper inspection found a sealed-system leak repair.',
    },
    'quote-key',
  );

  const call = calls[0];
  assert.equal(call.url, '/api/backend/v1/technician/bookings/bk1/quotes');
  assert.equal(call.init.headers.get('Idempotency-Key'), 'quote-key');
  const body = JSON.parse(call.init.body);
  assert.equal(body.revision_reason, 'Deeper inspection found a sealed-system leak repair.');
  assert.equal(body.items[0].warranty_note, '90-day seller warranty');
  assert.equal(body.items[0].return_note, 'Return within 7 days if unopened');
  assert.equal(body.items[0].availability_note, 'In stock');
});
