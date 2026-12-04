import { apiRequest } from '@/lib/api/client';
import { createIdempotentRequest } from '@/lib/api/bookings';

export type Matching = {
  booking_id: string;
  state: 'not_started' | 'offers_pending' | 'no_candidates' | 'expired' | 'accepted' | 'closed';
  pending_offers: number;
  started_at: string | null;
  expires_at: string | null;
  estimated_matching_seconds: null;
  message: string;
  criteria: string[];
};
export type JobOffer = {
  id: string;
  service_title: string;
  city: string;
  preferred_date: string;
  preferred_start: string;
  preferred_end: string;
  timezone_name: string;
  expires_at: string;
  explanation: string;
  category?: string;
  service_description?: string;
  area?: string;
  state?: 'pending' | 'accepted' | 'declined' | 'expired' | 'withdrawn';
  rejection_reason?: string | null;
  rejection_note?: string | null;
};
export const readMatching = (id: string) =>
  apiRequest<Matching>(`customer/bookings/${encodeURIComponent(id)}/matching`);
export const findTechnician = (id: string, key: string) =>
  apiRequest<Matching>(
    `customer/bookings/${encodeURIComponent(id)}/matching`,
    createIdempotentRequest('POST', {}, key),
  );
export const listJobOffers = (offset = 0, history = false) =>
  apiRequest<JobOffer[]>(
    `technician/job-requests${history ? '/history' : ''}?limit=25&offset=${offset}`,
  );
export const decideJobOffer = (
  id: string,
  decision: 'accept' | 'decline',
  key: string,
  rejection?: { rejection_reason: string; rejection_note?: string },
) =>
  apiRequest<{ offer_id: string; state: 'accepted' | 'declined'; booking_id: string | null }>(
    `technician/job-requests/${encodeURIComponent(id)}/decision`,
    createIdempotentRequest(
      'POST',
      { decision, ...(decision === 'decline' ? rejection : {}) },
      key,
    ),
  );
