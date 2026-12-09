'use client';

import { useEffect, useState } from 'react';
import { ReceiptText, ShieldCheck } from 'lucide-react';

import { DashboardCard } from '@/features/dashboard/components/DashboardCard';
import { formatDateTime, formatPaise } from '@/features/bookings/components/booking-ui';
import {
  getAdminPriceBreakdown,
  getCustomerPriceBreakdown,
  getTechnicianPriceBreakdown,
} from '@/lib/api/bookings';
import type { PriceBreakdown } from '@/lib/api/bookings';

type BreakdownViewer = 'customer' | 'technician' | 'admin';

const fetchers: Record<BreakdownViewer, (bookingId: string) => Promise<PriceBreakdown>> = {
  customer: getCustomerPriceBreakdown,
  technician: getTechnicianPriceBreakdown,
  admin: getAdminPriceBreakdown,
};

const priceStateLabels: Record<PriceBreakdown['price_state'], string> = {
  no_quote: 'No quote issued yet',
  estimated_quote: 'Estimate · awaiting your approval',
  confirmed_quote: 'Confirmed quote · accepted by the customer',
};

export function PriceLockBreakdownPanel({
  bookingId,
  viewer,
  refreshKey,
}: {
  bookingId: string;
  viewer: BreakdownViewer;
  // Bump from the parent after any quote-affecting mutation so the panel
  // re-reads the authoritative breakdown instead of a possibly stale copy.
  refreshKey?: number | string;
}) {
  const [breakdown, setBreakdown] = useState<PriceBreakdown | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');
    void fetchers[viewer](bookingId)
      .then((result) => {
        if (active) setBreakdown(result);
      })
      .catch(() => {
        if (active) {
          setBreakdown(null);
          setError('The itemized price breakdown is not available for this booking right now.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [bookingId, viewer, refreshKey]);

  if (loading) {
    return (
      <DashboardCard
        title="Transparent price breakdown"
        description="Loading the itemized PriceLock breakdown…"
        icon={ReceiptText}
      >
        <p className="text-sm text-midnight/65">Loading…</p>
      </DashboardCard>
    );
  }

  if (error || !breakdown) {
    return (
      <DashboardCard
        title="Transparent price breakdown"
        description="Itemized service base price, technician quote, parts, taxes, and platform lines."
        icon={ReceiptText}
      >
        <p className="rounded-xl border border-midnight/10 bg-[#f8faf7] p-3 text-sm leading-6 text-midnight/70">
          {error || 'The itemized price breakdown is not available.'}
        </p>
      </DashboardCard>
    );
  }

  const quote = breakdown.current_quote;
  return (
    <DashboardCard
      title="Transparent price breakdown"
      description="Every charge is itemized. There are no hidden fees, and no charge appears after you accept a quote without a new version you approve."
      icon={ReceiptText}
    >
      <div className="grid gap-2 text-sm">
        <p className="flex flex-wrap items-center gap-2">
          <span className="rounded-full bg-midnight px-3 py-1 text-xs font-semibold text-white">
            {priceStateLabels[breakdown.price_state]}
          </span>
          {breakdown.accepted_quote ? (
            <span className="rounded-full border border-[#cbe7ae] bg-[#eef7e5] px-3 py-1 text-xs font-semibold text-[#3e5c22]">
              Accepted version {breakdown.accepted_quote.version} ·{' '}
              {formatPaise(breakdown.accepted_quote.total_paise, breakdown.accepted_quote.currency)}
            </span>
          ) : null}
        </p>
        <p className="text-xs leading-5 text-muted">
          Service base price:{' '}
          {breakdown.base_price.is_configured && breakdown.base_price.amount_paise !== null
            ? `${formatPaise(breakdown.base_price.amount_paise, breakdown.currency)} (published reference, estimate only)`
            : 'not published for this service'}
          {' · '}
          {breakdown.base_price.note}
        </p>
      </div>

      {quote ? (
        <div className="mt-5 grid gap-4 border-t border-midnight/8 pt-5">
          <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-sm font-semibold text-midnight">
              Technician quote · version {quote.version}
              {quote.is_expired ? ' · expired' : ''}
            </p>
            <p className="text-xs text-muted">
              Issued {formatDateTime(quote.issued_at)} · expires {formatDateTime(quote.expires_at)}
            </p>
          </div>
          {quote.revision_reason ? (
            <p className="rounded-xl bg-[#f8faf7] p-3 text-xs leading-5 text-midnight/70">
              <span className="font-semibold text-midnight">Revision reason: </span>
              {quote.revision_reason}
            </p>
          ) : null}
          <div className="grid gap-4">
            {quote.sections.map((section) => (
              <section
                key={section.key}
                aria-label={section.label}
                className="rounded-xl border border-midnight/8 bg-white p-4"
              >
                <div className="flex items-center justify-between gap-3">
                  <h3 className="text-sm font-semibold text-midnight">{section.label}</h3>
                  <p className="text-sm font-semibold tabular-nums text-midnight">
                    {formatPaise(section.total_paise, quote.currency)}
                  </p>
                </div>
                <ul className="mt-3 grid gap-2">
                  {section.lines.map((line) => (
                    <li
                      key={line.id}
                      className="grid gap-x-3 gap-y-1 border-b border-midnight/8 pb-2 last:border-0 last:pb-0 sm:grid-cols-[minmax(0,1fr)_auto]"
                    >
                      <div className="min-w-0">
                        <p className="break-words text-sm text-midnight">
                          {line.description}
                          {line.line_source === 'platform' ? (
                            <span className="ml-2 rounded-full bg-[#f1f3f5] px-2 py-0.5 text-[0.65rem] font-semibold uppercase tracking-wide text-midnight/60">
                              FixNear
                            </span>
                          ) : null}
                        </p>
                        <p className="mt-0.5 text-xs capitalize text-muted">
                          {line.line_type.replaceAll('_', ' ')} · {line.quantity} ×{' '}
                          {formatPaise(line.unit_amount_paise, quote.currency)}
                        </p>
                        {line.line_type === 'part' && line.seller_name ? (
                          <p className="mt-1 text-xs leading-5 text-midnight/65">
                            Sold by {line.seller_name}, the servicing technician. FixNear is not the
                            seller and does not stock or fulfill parts.
                            {line.warranty_note ? ` Warranty: ${line.warranty_note}` : ''}
                            {line.return_note ? ` Returns: ${line.return_note}` : ''}
                            {line.availability_note
                              ? ` Availability: ${line.availability_note}`
                              : ''}
                          </p>
                        ) : null}
                      </div>
                      <p className="text-right text-sm tabular-nums text-midnight/75">
                        {formatPaise(line.line_total_paise, quote.currency)}
                      </p>
                    </li>
                  ))}
                </ul>
              </section>
            ))}
          </div>
          <div className="grid gap-2 rounded-xl bg-paper p-4 text-sm">
            <p className="flex items-center justify-between gap-3">
              <span className="text-midnight/70">Discounts and wallet credits</span>
              <span className="tabular-nums text-midnight/75">
                −{formatPaise(quote.discounts_and_credits_paise, quote.currency)}
              </span>
            </p>
            <p className="flex items-center justify-between gap-3 border-t border-midnight/10 pt-2">
              <span className="font-semibold text-midnight">
                {breakdown.final_payable_state === 'confirmed'
                  ? 'Final payable'
                  : breakdown.final_payable_state === 'estimated'
                    ? 'Estimated total'
                    : 'Total'}
              </span>
              <span className="text-lg font-semibold tabular-nums text-midnight">
                {breakdown.final_payable_paise !== null
                  ? formatPaise(breakdown.final_payable_paise, breakdown.currency)
                  : formatPaise(quote.total_paise, breakdown.currency)}
              </span>
            </p>
            <p className="text-xs leading-5 text-muted">{breakdown.final_payable_note}</p>
          </div>
        </div>
      ) : null}

      {breakdown.quote_history.length > 1 ? (
        <div className="mt-5 border-t border-midnight/8 pt-5">
          <h3 className="text-sm font-semibold text-midnight">Quote version history</h3>
          <ul className="mt-3 grid gap-2">
            {breakdown.quote_history.map((entry) => (
              <li
                key={entry.id}
                className="flex flex-col gap-1 rounded-xl border border-midnight/8 bg-white p-3 text-xs leading-5 sm:flex-row sm:items-center sm:justify-between"
              >
                <span className="font-semibold capitalize text-midnight">
                  Version {entry.version} · {entry.status}
                  {entry.is_current ? ' · current' : ''}
                </span>
                <span className="tabular-nums text-midnight/70">
                  {formatPaise(entry.total_paise, entry.currency)} ·{' '}
                  {formatDateTime(entry.issued_at)}
                </span>
                {entry.revision_reason ? (
                  <span className="text-midnight/60 sm:max-w-[55%] sm:text-right">
                    Reason: {entry.revision_reason}
                  </span>
                ) : null}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      <p className="mt-5 text-xs leading-5 text-muted">{breakdown.platform_policies_note}</p>
      <ul className="mt-3 grid gap-1.5">
        {breakdown.disclosures.map((disclosure) => (
          <li
            key={disclosure}
            className="flex items-start gap-2 text-xs leading-5 text-midnight/65"
          >
            <ShieldCheck aria-hidden="true" className="mt-0.5 shrink-0 text-muted" size={13} />
            {disclosure}
          </li>
        ))}
      </ul>
    </DashboardCard>
  );
}
