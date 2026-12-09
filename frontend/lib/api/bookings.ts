import { apiRequest, jsonRequest } from '@/lib/api/client';

export type BookingStatus =
  | 'requested'
  | 'assigned'
  | 'accepted'
  | 'preparing'
  | 'inspection_pending'
  | 'quote_pending'
  | 'quote_rejected'
  | 'approved'
  | 'in_progress'
  | 'completed'
  | 'cancelled';
export type BookingEscalationStatus = 'normal' | 'escalated' | 'resolved';
export type CompletionState =
  'not_submitted' | 'pending_confirmation' | 'confirmed' | 'issue_reported';
export type IssueCategory = 'incomplete_work' | 'quality_concern' | 'damage_or_safety' | 'other';
export type QuoteStatus = 'pending' | 'approved' | 'rejected' | 'superseded' | 'expired';
// Categories a technician may author on a quote (Phase 4 contract, unchanged).
export type QuoteLineType = 'inspection' | 'labour' | 'part' | 'additional_fee' | 'tax';
// Display categories: technician categories plus the server-managed platform
// categories introduced by Phase 15 (never authored by a technician).
export type QuoteLineTypeDisplay = QuoteLineType | 'platform_fee' | 'discount' | 'wallet_credit';
export type QuoteLineSource = 'technician' | 'platform';

export type CustomerAddress = {
  id: string;
  label: string;
  recipient_name: string;
  address_line1: string;
  address_line2: string | null;
  locality: string;
  city: string;
  state: string;
  postal_code: string;
  contact_phone: string | null;
  latitude: number | null;
  longitude: number | null;
  location_accuracy_meters: number | null;
  is_default: boolean;
  created_at: string;
  updated_at: string;
};

export type CustomerAddressInput = Omit<CustomerAddress, 'id' | 'created_at' | 'updated_at'>;
export type CustomerAddressUpdate = Partial<CustomerAddressInput>;

export type BookingCreateInput = {
  appliance_id?: string;
  category_slug?: string;
  service_slug: string;
  address_id?: string;
  new_address?: CustomerAddressInput;
  save_new_address?: boolean;
  problem_description: string;
  preferred_date: string;
  preferred_start: string;
  preferred_end: string;
  timezone_name: string;
};

export type QuoteLineItem = {
  id: string;
  position: number;
  line_type: QuoteLineTypeDisplay;
  line_source: QuoteLineSource;
  description: string;
  quantity: number;
  unit_amount_paise: number;
  line_total_paise: number;
  seller_user_id: string | null;
  seller_name: string | null;
  warranty_note: string | null;
  return_note: string | null;
  availability_note: string | null;
};

export type BookingQuote = {
  id: string;
  version: number;
  status: QuoteStatus;
  is_current: boolean;
  currency: string;
  total_paise: number;
  technician_notes: string | null;
  revision_reason: string | null;
  issued_at: string;
  expires_at: string;
  is_expired: boolean;
  created_by_user_id: string;
  decision_by_user_id: string | null;
  decided_at: string | null;
  decision_note: string | null;
  line_items: QuoteLineItem[];
};

export type BookingEvent = {
  id: string;
  sequence: number;
  event_type: string;
  actor_user_id: string | null;
  target_user_id: string | null;
  from_status: string | null;
  to_status: string | null;
  reference_id: string | null;
  note: string | null;
  is_internal: boolean;
  created_at: string;
};

export type BookingSummary = {
  booking_reference?: string;
  id: string;
  service_slug: string;
  service_title: string;
  status: BookingStatus;
  completion_state: CompletionState;
  preferred_date: string;
  preferred_start: string;
  preferred_end: string;
  timezone_name: string;
  address_locality: string | null;
  city: string | null;
  assigned_technician_user_id: string | null;
  assigned_technician_name: string | null;
  current_quote_total_paise: number | null;
  current_quote_status: QuoteStatus | null;
  escalation_status: BookingEscalationStatus;
  created_at: string;
  updated_at: string;
  version: number;
};

export type BookingVisitStatus = 'scheduled' | 'en_route' | 'arrived' | 'completed' | 'cancelled';
export type BookingVisit = {
  id: string;
  booking_id: string;
  status: BookingVisitStatus;
  eta_at: string | null;
  eta_source?: 'technician_manual' | 'admin_manual' | null;
  eta_updated_at?: string | null;
  updated_by_user_id: string | null;
  updated_at: string;
  live_tracking_status: 'unavailable';
};

export type BookingEvidence = {
  attachment_id: string;
  original_filename: string;
  content_type: string;
  size_bytes: number;
  status: string;
};
export type BookingIssueReport = {
  id: string;
  category: IssueCategory;
  details: string;
  state: 'open' | 'resolved' | 'closed';
  created_at: string;
};
export type BookingCompletion = {
  id: string;
  state: 'pending_customer' | 'confirmed' | 'issue_reported';
  note: string | null;
  submitted_by_user_id: string;
  submitted_by_name: string | null;
  submitted_at: string;
  reviewed_by_user_id: string | null;
  reviewed_at: string | null;
  review_note: string | null;
  evidence: BookingEvidence[];
  issue: BookingIssueReport | null;
};
export type BookingProgressUpdate = {
  id: string;
  note: string;
  author_user_id: string;
  author_name: string | null;
  created_at: string;
  evidence: BookingEvidence[];
};
export type BookingReschedule = {
  id: string;
  actor_user_id: string | null;
  actor_role: 'customer' | 'technician' | 'admin';
  previous_date: string;
  previous_start: string;
  previous_end: string;
  previous_timezone: string;
  new_date: string;
  new_start: string;
  new_end: string;
  new_timezone: string;
  reason: string;
  created_at: string;
};
export type BookingServiceRecord = {
  appliance_id: string;
  service_history_id: string;
};

export type BookingDetail = BookingSummary & {
  appliance?: { name: string; category: string; brand: string; model_number: string } | null;
  customer_user_id: string;
  customer_display_name: string | null;
  service_id: string;
  address: Omit<CustomerAddress, 'id' | 'is_default' | 'created_at' | 'updated_at'> | null;
  location_access_limited: boolean;
  problem_description: string;
  cancellation_reason: string | null;
  cancelled_at: string | null;
  cancelled_by_user_id: string | null;
  cancelled_by_role: 'customer' | 'technician' | 'admin' | null;
  escalation_reason: string | null;
  visit: BookingVisit | null;
  quotes: BookingQuote[];
  invoices: BookingInvoice[];
  events: BookingEvent[];
  completion: BookingCompletion | null;
  progress_updates: BookingProgressUpdate[];
  reschedules: BookingReschedule[];
  service_record: BookingServiceRecord | null;
};

export type BookingList = { items: BookingSummary[]; total: number };
export type EligibleTechnician = {
  user_id: string;
  display_name: string;
  coverage_area: string;
  years_experience: number | null;
};

export type BookingInvoiceStatus = 'issued' | 'partially_credited' | 'fully_credited';

export type BookingInvoiceLine = {
  id: string;
  position: number;
  line_type: QuoteLineTypeDisplay;
  line_source: QuoteLineSource;
  description: string;
  quantity: number;
  unit_amount_paise: number;
  line_total_paise: number;
  seller_user_id: string | null;
  seller_name_snapshot: string | null;
  warranty_note: string | null;
  return_note: string | null;
  availability_note: string | null;
};

export type BookingInvoiceCreditNote = {
  id: string;
  credit_number: string;
  amount_paise: number;
  reason: string;
  created_by_user_id: string;
  created_at: string;
};

export type BookingInvoice = {
  id: string;
  invoice_number: string;
  booking_id: string;
  quote_id: string;
  quote_version: number;
  currency: string;
  subtotal_paise: number;
  platform_fee_paise: number;
  tax_paise: number;
  discount_paise: number;
  total_paise: number;
  credited_paise: number;
  net_payable_paise: number;
  customer_name_snapshot: string | null;
  technician_user_id: string | null;
  technician_name_snapshot: string | null;
  service_slug_snapshot: string;
  service_title_snapshot: string;
  status: BookingInvoiceStatus;
  issued_at: string;
  created_by_user_id: string;
  created_at: string;
  updated_at: string;
  lines: BookingInvoiceLine[];
  credit_notes: BookingInvoiceCreditNote[];
  tax_disclaimer: string;
  parts_seller_disclaimer: string;
};

export type PriceBreakdownSectionKey =
  | 'inspection'
  | 'labour'
  | 'parts'
  | 'additional_fees'
  | 'declared_taxes'
  | 'platform_fee'
  | 'configured_tax'
  | 'discounts';

export type PriceBreakdownLine = {
  id: string;
  position: number;
  line_type: QuoteLineTypeDisplay;
  line_source: QuoteLineSource;
  description: string;
  quantity: number;
  unit_amount_paise: number;
  line_total_paise: number;
  seller_user_id: string | null;
  seller_name: string | null;
  warranty_note: string | null;
  return_note: string | null;
  availability_note: string | null;
};

export type PriceBreakdownSection = {
  key: PriceBreakdownSectionKey;
  label: string;
  total_paise: number;
  lines: PriceBreakdownLine[];
};

export type PriceBreakdownQuoteHistoryEntry = {
  id: string;
  version: number;
  status: QuoteStatus;
  is_current: boolean;
  is_expired: boolean;
  currency: string;
  total_paise: number;
  revision_reason: string | null;
  issued_at: string;
  expires_at: string;
  created_by_user_id: string;
  decision_by_user_id: string | null;
  decided_at: string | null;
};

export type PriceBreakdown = {
  booking_id: string;
  booking_reference: string;
  currency: string;
  generated_at: string;
  price_state: 'no_quote' | 'estimated_quote' | 'confirmed_quote';
  base_price: {
    is_configured: boolean;
    amount_paise: number | null;
    note: string;
  };
  current_quote: {
    id: string;
    version: number;
    status: QuoteStatus;
    is_current: boolean;
    is_expired: boolean;
    currency: string;
    total_paise: number;
    revision_reason: string | null;
    technician_notes: string | null;
    issued_at: string;
    expires_at: string;
    sections: PriceBreakdownSection[];
    discounts_and_credits_paise: number;
  } | null;
  final_payable_paise: number | null;
  final_payable_state: 'quote_required' | 'estimated' | 'confirmed';
  final_payable_note: string;
  accepted_quote: {
    id: string;
    version: number;
    total_paise: number;
    currency: string;
    decision_by_user_id: string | null;
    decided_at: string | null;
  } | null;
  quote_history: PriceBreakdownQuoteHistoryEntry[];
  platform_policies_note: string;
  disclosures: string[];
};
export type QuoteDraft = {
  line_type: QuoteLineType;
  description: string;
  quantity: number;
  unit_amount_paise: number;
  // Phase15 seller disclosures; sent only for technician-supplied parts.
  warranty_note?: string | null;
  return_note?: string | null;
  availability_note?: string | null;
};
export type QuoteCreateInput = {
  items: QuoteDraft[];
  expires_at: string;
  technician_notes?: string | null;
  // Required by the API whenever this replaces an existing quote version.
  revision_reason?: string | null;
};

export function createIdempotentRequest(
  method: 'POST' | 'PATCH' | 'PUT',
  body: unknown,
  key: string,
): RequestInit {
  const headers = new Headers({ 'Idempotency-Key': key });
  return { ...jsonRequest(method, body), headers };
}

export function newIdempotencyKey(): string {
  return crypto.randomUUID();
}

export async function listCustomerAddresses() {
  return apiRequest<CustomerAddress[]>('customer/addresses');
}

export async function createCustomerAddress(body: CustomerAddressInput) {
  return apiRequest<CustomerAddress>('customer/addresses', jsonRequest('POST', body));
}

export async function updateCustomerAddress(id: string, body: CustomerAddressUpdate) {
  return apiRequest<CustomerAddress>(
    `customer/addresses/${encodeURIComponent(id)}`,
    jsonRequest('PATCH', body),
  );
}

export async function deleteCustomerAddress(id: string) {
  return apiRequest<void>(`customer/addresses/${encodeURIComponent(id)}`, { method: 'DELETE' });
}

export type BookingListOptions = { limit?: number; offset?: number };

function bookingListQuery(status: BookingStatus | undefined, options: BookingListOptions = {}) {
  const params = new URLSearchParams();
  if (status) params.set('status', status);
  if (options.limit !== undefined) params.set('limit', String(options.limit));
  if (options.offset !== undefined) params.set('offset', String(options.offset));
  return params.size ? `?${params.toString()}` : '';
}

export async function listCustomerBookings(
  status?: BookingStatus,
  options: BookingListOptions = {},
) {
  return apiRequest<BookingList>(`customer/bookings${bookingListQuery(status, options)}`);
}

export async function createCustomerBooking(body: BookingCreateInput, key: string) {
  return apiRequest<BookingDetail>('customer/bookings', createIdempotentRequest('POST', body, key));
}

export async function getCustomerBooking(id: string) {
  return apiRequest<BookingDetail>(`customer/bookings/${encodeURIComponent(id)}`);
}

export async function cancelCustomerBooking(id: string, reason: string, key: string) {
  return apiRequest<BookingDetail>(
    `customer/bookings/${encodeURIComponent(id)}/cancel`,
    createIdempotentRequest('POST', { reason }, key),
  );
}

export async function reviewCustomerCompletion(
  id: string,
  body:
    | { decision: 'confirm'; note?: string | null }
    | { decision: 'report_issue'; note: string; category: IssueCategory },
  key: string,
) {
  return apiRequest<BookingDetail>(
    `customer/bookings/${encodeURIComponent(id)}/completion-review`,
    createIdempotentRequest('POST', body, key),
  );
}

export type RescheduleInput = {
  preferred_date: string;
  preferred_start: string;
  preferred_end: string;
  timezone_name: string;
  reason: string;
};

export async function rescheduleCustomerBooking(id: string, body: RescheduleInput, key: string) {
  return apiRequest<BookingDetail>(
    `customer/bookings/${encodeURIComponent(id)}/reschedule`,
    createIdempotentRequest('POST', body, key),
  );
}

export async function rescheduleAdminBooking(id: string, body: RescheduleInput, key: string) {
  return apiRequest<BookingDetail>(
    `admin/bookings/${encodeURIComponent(id)}/reschedule`,
    createIdempotentRequest('POST', body, key),
  );
}

export async function decideCustomerQuote(
  bookingId: string,
  quoteId: string,
  decision: 'approved' | 'rejected',
  note: string,
  key: string,
) {
  return apiRequest<BookingDetail>(
    `customer/bookings/${encodeURIComponent(bookingId)}/quotes/${encodeURIComponent(quoteId)}/decision`,
    createIdempotentRequest('POST', { decision, note: note || null }, key),
  );
}

export async function listTechnicianBookings(
  status?: BookingStatus,
  options: BookingListOptions = {},
) {
  return apiRequest<BookingList>(`technician/bookings${bookingListQuery(status, options)}`);
}

export async function getTechnicianBooking(id: string) {
  return apiRequest<BookingDetail>(`technician/bookings/${encodeURIComponent(id)}`);
}

export async function respondToAssignment(
  id: string,
  decision: 'accept' | 'decline',
  note: string,
  key: string,
  rejectionReason?: string,
) {
  return apiRequest<{ booking_id: string; decision: 'accept' | 'decline'; status: BookingStatus }>(
    `technician/bookings/${encodeURIComponent(id)}/assignment-decision`,
    createIdempotentRequest(
      'POST',
      {
        decision,
        note: note || null,
        ...(decision === 'decline' && rejectionReason ? { rejection_reason: rejectionReason } : {}),
      },
      key,
    ),
  );
}

export type TechnicianTransitionAction =
  'start_preparation' | 'start_inspection' | 'start_work' | 'complete';

export async function transitionTechnicianBooking(
  id: string,
  action: TechnicianTransitionAction,
  note: string,
  key: string,
  attachmentIds: string[] = [],
) {
  return apiRequest<BookingDetail>(
    `technician/bookings/${encodeURIComponent(id)}/transitions`,
    createIdempotentRequest(
      'POST',
      { action, note: note || null, attachment_ids: attachmentIds },
      key,
    ),
  );
}

export async function recordTechnicianProgress(
  id: string,
  body: { note: string; attachment_ids?: string[] },
  key: string,
) {
  return apiRequest<BookingDetail>(
    `technician/bookings/${encodeURIComponent(id)}/progress`,
    createIdempotentRequest(
      'POST',
      { note: body.note, attachment_ids: body.attachment_ids ?? [] },
      key,
    ),
  );
}

export async function updateTechnicianBookingVisit(
  bookingId: string,
  body: { status: BookingVisitStatus; eta_at: string | null },
  key: string,
) {
  return apiRequest<BookingVisit>(
    `technician/bookings/${encodeURIComponent(bookingId)}/visit`,
    createIdempotentRequest('PUT', body, key),
  );
}

export async function updateAdminBookingVisit(
  bookingId: string,
  body: { status: BookingVisitStatus; eta_at: string | null },
  key: string,
) {
  return apiRequest<BookingVisit>(
    `admin/bookings/${encodeURIComponent(bookingId)}/visit`,
    createIdempotentRequest('PUT', body, key),
  );
}

export async function createTechnicianQuote(id: string, body: QuoteCreateInput, key: string) {
  return apiRequest<BookingDetail>(
    `technician/bookings/${encodeURIComponent(id)}/quotes`,
    createIdempotentRequest('POST', body, key),
  );
}

export type AdminBookingFilters = BookingListOptions & {
  status?: BookingStatus;
  escalation_status?: BookingEscalationStatus;
  service_slug?: string;
  technician_user_id?: string;
  date_from?: string;
  date_to?: string;
};

export async function listAdminBookings(filters: AdminBookingFilters = {}) {
  const query = new URLSearchParams();
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== undefined && value !== '') query.set(key, String(value));
  });
  return apiRequest<BookingList>(`admin/bookings${query.size ? `?${query.toString()}` : ''}`);
}

export async function getAdminBooking(id: string) {
  return apiRequest<BookingDetail>(`admin/bookings/${encodeURIComponent(id)}`);
}

export async function listEligibleTechnicians(id: string) {
  return apiRequest<EligibleTechnician[]>(
    `admin/bookings/${encodeURIComponent(id)}/eligible-technicians`,
  );
}

export async function assignAdminBooking(
  bookingId: string,
  technicianUserId: string,
  note: string,
  key: string,
) {
  return apiRequest<BookingDetail>(
    `admin/bookings/${encodeURIComponent(bookingId)}/assign`,
    createIdempotentRequest(
      'POST',
      { technician_user_id: technicianUserId, note: note || null },
      key,
    ),
  );
}

export async function cancelAdminBooking(id: string, reason: string, key: string) {
  return apiRequest<BookingDetail>(
    `admin/bookings/${encodeURIComponent(id)}/cancel`,
    createIdempotentRequest('POST', { reason }, key),
  );
}

export async function updateAdminBookingEscalation(
  id: string,
  status: 'escalated' | 'resolved',
  reason: string,
  key: string,
) {
  return apiRequest<BookingDetail>(
    `admin/bookings/${encodeURIComponent(id)}/escalation`,
    createIdempotentRequest('PATCH', { status, reason }, key),
  );
}

export async function prepareBookingAttachmentUpload(
  id: string,
  body: { original_filename: string; content_type: string; size_bytes: number },
) {
  return apiRequest<{
    attachment_id: string;
    upload_url: string;
    headers: Record<string, string>;
    expires_at: string;
  }>(
    `customer/bookings/${encodeURIComponent(id)}/attachments/upload-intents`,
    jsonRequest('POST', body),
  );
}

export async function prepareTechnicianBookingAttachmentUpload(
  id: string,
  body: { original_filename: string; content_type: string; size_bytes: number },
) {
  return apiRequest<{
    attachment_id: string;
    upload_url: string;
    headers: Record<string, string>;
    expires_at: string;
  }>(
    `technician/bookings/${encodeURIComponent(id)}/attachments/upload-intents`,
    jsonRequest('POST', body),
  );
}

export async function getCustomerPriceBreakdown(id: string) {
  return apiRequest<PriceBreakdown>(`customer/bookings/${encodeURIComponent(id)}/price-breakdown`);
}

export async function getTechnicianPriceBreakdown(id: string) {
  return apiRequest<PriceBreakdown>(
    `technician/bookings/${encodeURIComponent(id)}/price-breakdown`,
  );
}

export async function getAdminPriceBreakdown(id: string) {
  return apiRequest<PriceBreakdown>(`admin/bookings/${encodeURIComponent(id)}/price-breakdown`);
}
