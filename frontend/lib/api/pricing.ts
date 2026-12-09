import { apiRequest } from '@/lib/api/client';
import type { BookingInvoice, BookingInvoiceStatus } from '@/lib/api/bookings';
import { createIdempotentRequest } from '@/lib/api/bookings';

// ---------------------------------------------------------------------------
// Admin pricing rules and base-price references (Phase 15 PriceLock)
// ---------------------------------------------------------------------------

export type PricingRuleKey = 'platform_fee' | 'tax' | 'discount';

export type PricingRule = {
  id: string;
  rule_key: PricingRuleKey;
  is_enabled: boolean;
  config: Record<string, unknown>;
  legal_basis_note: string | null;
  created_by_user_id: string | null;
  updated_by_user_id: string | null;
  created_at: string;
  updated_at: string;
};

export type ServiceBasePrice = {
  service_id: string;
  service_slug: string;
  service_title: string;
  base_price_paise: number;
  is_active: boolean;
  updated_by_user_id: string | null;
  created_at: string;
  updated_at: string;
};

export type PricingAuditEvent = {
  id: string;
  entity_type: 'service_base_price' | 'pricing_rule';
  entity_key: string;
  action: 'created' | 'updated' | 'deactivated';
  old_state: Record<string, unknown> | null;
  new_state: Record<string, unknown> | null;
  reason: string;
  actor_user_id: string | null;
  created_at: string;
};

export type PricingOverview = {
  rules: PricingRule[];
  service_base_prices: ServiceBasePrice[];
  audit_events: PricingAuditEvent[];
  audit_total: number;
};

export type PricingRuleUpdate = {
  is_enabled: boolean;
  reason: string;
  amount_paise?: number | null;
  rate_bps?: number | null;
  legal_basis_note?: string | null;
};

export type ServiceBasePriceUpdate = {
  base_price_paise?: number | null;
  is_active?: boolean | null;
  reason: string;
};

export function getPricingOverview(params: { limit?: number; offset?: number } = {}) {
  const query = new URLSearchParams();
  if (params.limit !== undefined) query.set('limit', String(params.limit));
  if (params.offset !== undefined) query.set('offset', String(params.offset));
  const suffix = query.size ? `?${query.toString()}` : '';
  return apiRequest<PricingOverview>(`admin/pricing/overview${suffix}`);
}

export function updatePricingRule(ruleKey: PricingRuleKey, body: PricingRuleUpdate, key: string) {
  return apiRequest<PricingRule>(
    `admin/pricing/rules/${encodeURIComponent(ruleKey)}`,
    createIdempotentRequest('POST', body, key),
  );
}

export function updateServiceBasePrice(
  serviceId: string,
  body: ServiceBasePriceUpdate,
  key: string,
) {
  return apiRequest<ServiceBasePrice>(
    `admin/pricing/service-base-prices/${encodeURIComponent(serviceId)}`,
    createIdempotentRequest('POST', body, key),
  );
}

// ---------------------------------------------------------------------------
// Admin invoices and credit notes (Phase 15)
// ---------------------------------------------------------------------------

export type AdminInvoiceSummary = {
  id: string;
  invoice_number: string;
  booking_id: string;
  quote_id: string;
  quote_version: number;
  currency: string;
  total_paise: number;
  credited_paise: number;
  net_payable_paise: number;
  customer_name_snapshot: string | null;
  technician_name_snapshot: string | null;
  service_title_snapshot: string;
  status: BookingInvoiceStatus;
  issued_at: string;
};

export type AdminInvoiceList = { items: AdminInvoiceSummary[]; total: number };

export type InvoiceCreditNoteInput = {
  amount_paise: number;
  reason: string;
};

export function listAdminInvoices(
  params: {
    status?: BookingInvoiceStatus;
    booking_id?: string;
    limit?: number;
    offset?: number;
  } = {},
) {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([name, value]) => {
    if (value !== undefined && value !== '') query.set(name, String(value));
  });
  const suffix = query.size ? `?${query.toString()}` : '';
  return apiRequest<AdminInvoiceList>(`admin/invoices${suffix}`);
}

export function getAdminInvoice(invoiceId: string) {
  return apiRequest<BookingInvoice>(`admin/invoices/${encodeURIComponent(invoiceId)}`);
}

export function generateBookingInvoice(bookingId: string, key: string) {
  return apiRequest<BookingInvoice>(
    `admin/bookings/${encodeURIComponent(bookingId)}/invoice`,
    createIdempotentRequest('POST', {}, key),
  );
}

export function createInvoiceCreditNote(
  invoiceId: string,
  body: InvoiceCreditNoteInput,
  key: string,
) {
  return apiRequest<BookingInvoice>(
    `admin/invoices/${encodeURIComponent(invoiceId)}/credit-notes`,
    createIdempotentRequest('POST', body, key),
  );
}
