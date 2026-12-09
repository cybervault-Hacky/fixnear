'use client';

import { useCallback, useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { FileText, ReceiptText } from 'lucide-react';

import { DashboardCard } from '@/features/dashboard/components/DashboardCard';
import { DashboardPageHeader } from '@/features/dashboard/components/DashboardPageHeader';
import { formatDateTime, adminErrorMessage } from './admin-errors';
import { BookingInvoiceSummary } from '@/features/bookings/components/BookingInvoiceSummary';
import { newIdempotencyKey } from '@/lib/api/bookings';
import type { BookingInvoice, BookingInvoiceStatus } from '@/lib/api/bookings';
import {
  createInvoiceCreditNote,
  generateBookingInvoice,
  getAdminInvoice,
  listAdminInvoices,
} from '@/lib/api/pricing';
import type { AdminInvoiceSummary } from '@/lib/api/pricing';

const field =
  'min-h-11 rounded-xl border border-midnight/15 bg-white px-3 text-sm text-midnight outline-none focus:border-midnight/50 focus:ring-2 focus:ring-lime/55';
const button =
  'min-h-11 rounded-xl border border-midnight/20 px-4 text-sm font-semibold disabled:opacity-40';
const PAGE = 20;

const statusFilters: { value: BookingInvoiceStatus | ''; label: string }[] = [
  { value: '', label: 'All statuses' },
  { value: 'issued', label: 'Issued' },
  { value: 'partially_credited', label: 'Partially credited' },
  { value: 'fully_credited', label: 'Fully credited' },
];

function parseRupees(value: string): number | null {
  const match = /^(\d+)(?:\.(\d{1,2}))?$/.exec(value.trim());
  if (!match) return null;
  const paise = BigInt(match[1]) * 100n + BigInt((match[2] ?? '').padEnd(2, '0'));
  return Number(paise);
}

export function AdminInvoicesPage() {
  const [items, setItems] = useState<AdminInvoiceSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(0);
  const [status, setStatus] = useState<BookingInvoiceStatus | ''>('');
  const [bookingFilter, setBookingFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [feedback, setFeedback] = useState('');
  const [busy, setBusy] = useState(false);
  const [selected, setSelected] = useState<BookingInvoice | null>(null);
  const [selectedLoading, setSelectedLoading] = useState(false);
  const [generateBookingId, setGenerateBookingId] = useState('');
  const [creditAmount, setCreditAmount] = useState('');
  const [creditReason, setCreditReason] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const result = await listAdminInvoices({
        status: status || undefined,
        booking_id: bookingFilter.trim() || undefined,
        limit: PAGE,
        offset: page * PAGE,
      });
      setItems(result.items);
      setTotal(result.total);
    } catch (caught) {
      setError(adminErrorMessage(caught, 'The invoice list could not be loaded.'));
    } finally {
      setLoading(false);
    }
  }, [status, bookingFilter, page]);

  useEffect(() => {
    void load();
  }, [load]);

  const openInvoice = useCallback(async (invoiceId: string) => {
    setSelectedLoading(true);
    setError('');
    try {
      setSelected(await getAdminInvoice(invoiceId));
    } catch (caught) {
      setError(adminErrorMessage(caught, 'The invoice detail could not be loaded.'));
    } finally {
      setSelectedLoading(false);
    }
  }, []);

  const generate = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const bookingId = generateBookingId.trim();
    if (!bookingId) {
      setError('Enter the booking id whose accepted quote should be invoiced.');
      return;
    }
    setBusy(true);
    setError('');
    setFeedback('');
    try {
      const invoice = await generateBookingInvoice(bookingId, newIdempotencyKey());
      setFeedback(
        `Invoice ${invoice.invoice_number} was generated from accepted quote version ${invoice.quote_version}. Re-running for the same accepted quote returns the same invoice.`,
      );
      setGenerateBookingId('');
      await load();
      await openInvoice(invoice.id);
    } catch (caught) {
      setError(adminErrorMessage(caught));
    } finally {
      setBusy(false);
    }
  };

  const creditNote = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selected) return;
    const amount = parseRupees(creditAmount);
    const reason = creditReason.trim();
    if (amount === null || amount <= 0) {
      setError('Enter the credit amount in rupees, greater than zero.');
      return;
    }
    if (reason.length < 10) {
      setError('A credit note requires a recorded reason of at least 10 characters.');
      return;
    }
    setBusy(true);
    setError('');
    setFeedback('');
    try {
      const updated = await createInvoiceCreditNote(
        selected.id,
        { amount_paise: amount, reason },
        newIdempotencyKey(),
      );
      setFeedback(
        `Credit note ${updated.credit_notes.at(-1)?.credit_number ?? ''} was recorded against ${updated.invoice_number}. The invoice itself was not edited; the net payable is now ${new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' }).format(updated.net_payable_paise / 100)}.`,
      );
      setCreditAmount('');
      setCreditReason('');
      await openInvoice(updated.id);
      await load();
    } catch (caught) {
      setError(adminErrorMessage(caught));
    } finally {
      setBusy(false);
    }
  };

  const pageCount = Math.max(1, Math.ceil(total / PAGE));

  return (
    <div className="grid gap-5">
      <DashboardPageHeader
        eyebrow="Admin · invoicing"
        title="Invoices and credit notes"
        description="Invoices are generated from customer-accepted PriceLock quotes and always reconcile with the accepted version. Finalized invoices are never edited; corrections happen through recorded credit notes with actor, reason, and timestamp."
      />

      {error ? (
        <p className="rounded-xl border border-[#d99b93] bg-[#fff3f1] p-3 text-sm leading-6 text-[#8d3028]">
          {error}
        </p>
      ) : null}
      {feedback ? (
        <p className="rounded-xl border border-[#cbe7ae] bg-[#eef7e5] p-3 text-sm leading-6 text-[#3e5c22]">
          {feedback}
        </p>
      ) : null}

      <DashboardCard
        title="Generate an invoice from an accepted quote"
        description="Admin-only. The booking must have an accepted PriceLock quote as its current version. Replays of the same request return the existing invoice instead of duplicating it."
        icon={ReceiptText}
      >
        <form onSubmit={generate} className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <label className="grid flex-1 gap-1.5 text-xs font-semibold text-midnight/75">
            Booking id
            <input
              value={generateBookingId}
              onChange={(event) => setGenerateBookingId(event.currentTarget.value)}
              placeholder="UUID of the booking with an accepted quote"
              className={field}
            />
          </label>
          <button
            type="submit"
            disabled={busy}
            className={`${button} border-midnight bg-midnight text-white`}
          >
            {busy ? 'Working…' : 'Generate invoice'}
          </button>
        </form>
      </DashboardCard>

      <DashboardCard
        title="Invoice history"
        description="Every invoice issued across bookings, with status and credit totals. Retrieve any invoice for dispute or correction review."
        icon={FileText}
      >
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <label className="grid gap-1.5 text-xs font-semibold text-midnight/75">
            Status
            <select
              value={status}
              onChange={(event) => {
                setPage(0);
                setStatus(event.currentTarget.value as BookingInvoiceStatus | '');
              }}
              className={field}
            >
              {statusFilters.map((option) => (
                <option key={option.value || 'all'} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>
          <label className="grid flex-1 gap-1.5 text-xs font-semibold text-midnight/75">
            Booking id · optional
            <input
              value={bookingFilter}
              onChange={(event) => {
                setPage(0);
                setBookingFilter(event.currentTarget.value);
              }}
              placeholder="Filter by booking"
              className={field}
            />
          </label>
        </div>
        {loading ? (
          <p className="mt-4 text-sm text-midnight/65">Loading…</p>
        ) : items.length ? (
          <div className="mt-4 grid gap-2">
            {items.map((invoice) => (
              <button
                key={invoice.id}
                type="button"
                onClick={() => void openInvoice(invoice.id)}
                className="grid gap-1 rounded-xl border border-midnight/10 bg-white p-3 text-left text-sm hover:bg-[#f8faf7] sm:grid-cols-[minmax(0,1fr)_auto] sm:items-center sm:gap-3"
              >
                <span className="min-w-0">
                  <span className="block font-semibold text-midnight">
                    {invoice.invoice_number}
                  </span>
                  <span className="mt-0.5 block text-xs text-muted">
                    {invoice.service_title_snapshot} ·{' '}
                    {invoice.customer_name_snapshot ?? 'Customer'} ·{' '}
                    {invoice.technician_name_snapshot ?? 'Technician'} · quote v
                    {invoice.quote_version} · {formatDateTime(invoice.issued_at)}
                  </span>
                </span>
                <span className="text-right text-xs text-midnight/70">
                  <span className="block font-semibold tabular-nums">
                    ₹{(invoice.total_paise / 100).toFixed(2)}
                  </span>
                  <span className="block capitalize">{invoice.status.replaceAll('_', ' ')}</span>
                </span>
              </button>
            ))}
            {pageCount > 1 ? (
              <div className="mt-2 flex items-center justify-between gap-3 text-xs text-muted">
                <button
                  type="button"
                  disabled={page === 0}
                  onClick={() => setPage((current) => Math.max(0, current - 1))}
                  className={button}
                >
                  Previous
                </button>
                <span>
                  Page {page + 1} of {pageCount} · {total} invoices
                </span>
                <button
                  type="button"
                  disabled={page + 1 >= pageCount}
                  onClick={() => setPage((current) => current + 1)}
                  className={button}
                >
                  Next
                </button>
              </div>
            ) : null}
          </div>
        ) : (
          <p className="mt-4 rounded-xl border border-dashed border-midnight/15 bg-[#f8faf7] p-4 text-sm text-midnight/60">
            No invoices match this filter yet.
          </p>
        )}
      </DashboardCard>

      {selected ? (
        <DashboardCard
          title={`Invoice ${selected.invoice_number}`}
          description="Immutable record. Corrections are recorded as credit notes below; the invoice total, lines, and number never change."
          icon={FileText}
        >
          {selectedLoading && !selected ? (
            <p className="text-sm text-midnight/65">Loading…</p>
          ) : (
            <>
              <BookingInvoiceSummary invoice={selected} />
              {selected.status !== 'fully_credited' ? (
                <form
                  onSubmit={creditNote}
                  className="mt-5 grid gap-3 border-t border-midnight/8 pt-5 sm:grid-cols-2"
                >
                  <label className="grid gap-1.5 text-xs font-semibold text-midnight/75">
                    Credit amount · INR
                    <input
                      inputMode="decimal"
                      maxLength={12}
                      value={creditAmount}
                      onChange={(event) => setCreditAmount(event.currentTarget.value)}
                      placeholder={`Up to ₹${(
                        (selected.total_paise - selected.credited_paise) /
                        100
                      ).toFixed(2)}`}
                      className={field}
                    />
                  </label>
                  <label className="grid gap-1.5 text-xs font-semibold text-midnight/75">
                    Reason · required · minimum 10 characters
                    <input
                      required
                      minLength={10}
                      maxLength={500}
                      value={creditReason}
                      onChange={(event) => setCreditReason(event.currentTarget.value)}
                      placeholder="What correction this credit note records"
                      className={field}
                    />
                  </label>
                  <div className="flex justify-end sm:col-span-2">
                    <button
                      type="submit"
                      disabled={busy}
                      className={`${button} border-midnight bg-midnight text-white`}
                    >
                      {busy ? 'Recording…' : 'Record credit note'}
                    </button>
                  </div>
                </form>
              ) : (
                <p className="mt-5 rounded-xl border border-midnight/10 bg-[#f8faf7] p-3 text-sm leading-6 text-midnight/70">
                  This invoice is fully credited. No further credit notes can be recorded.
                </p>
              )}
            </>
          )}
        </DashboardCard>
      ) : null}
    </div>
  );
}
