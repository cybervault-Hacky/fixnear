'use client';

import { useRealtimeRefresh } from '@/features/notifications/useRealtimeRefresh';

import { useCallback, useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { ArrowLeft, CalendarDays, MapPin, RefreshCw, ShieldCheck } from 'lucide-react';

import { Button } from '@/components/ui/Button';
import { BookingLocationSharing } from '@/features/bookings/components/BookingLocationSharing';
import { BookingMatchingPanel } from './BookingMatchingPanel';
import { BookingMedia } from '@/features/bookings/components/BookingMedia';
import { DashboardCard } from '@/features/dashboard/components/DashboardCard';
import { DashboardPageHeader } from '@/features/dashboard/components/DashboardPageHeader';
import { BookingFrame } from '@/features/bookings/components/BookingFrame';
import {
  BookingStatusPill,
  BookingTimeline,
  completionStateLabels,
  CompletionPanel,
  formatBookingDate,
  formatWindow,
  LoadingNotice,
  messageForBookingError,
  Notice,
  PriceLockQuoteCard,
  ProgressUpdatesList,
  RescheduleHistoryList,
  issueCategoryLabels,
} from '@/features/bookings/components/booking-ui';
import {
  cancelCustomerBooking,
  decideCustomerQuote,
  getCustomerBooking,
  newIdempotencyKey,
  rescheduleCustomerBooking,
  reviewCustomerCompletion,
} from '@/lib/api/bookings';
import type { BookingDetail, BookingStatus, IssueCategory } from '@/lib/api/bookings';
import { PriceLockBreakdownPanel } from '@/features/bookings/components/PriceLockBreakdownPanel';
import { BookingInvoiceList } from '@/features/bookings/components/BookingInvoiceSummary';

type CustomerBookingDetailPageProps = { bookingId: string };

const customerCancellableStatuses: BookingStatus[] = [
  'requested',
  'assigned',
  'accepted',
  'preparing',
  'inspection_pending',
  'quote_pending',
  'quote_rejected',
  'approved',
];

const customerReschedulableStatuses: BookingStatus[] = [
  'requested',
  'assigned',
  'accepted',
  'preparing',
  'inspection_pending',
  'quote_pending',
  'quote_rejected',
  'approved',
];

const issueCategories: IssueCategory[] = [
  'incomplete_work',
  'quality_concern',
  'damage_or_safety',
  'other',
];

export function CustomerBookingDetailPage({ bookingId }: CustomerBookingDetailPageProps) {
  const refreshAccepted = useCallback(() => {
    // Keep the matching result and drafts mounted when acceptance arrives.
    void getCustomerBooking(bookingId)
      .then(setBooking)
      .catch((error: unknown) => setLoadError(messageForBookingError(error)));
  }, [bookingId]);
  const [booking, setBooking] = useState<BookingDetail | null>(null);
  const [loadAttempt, setLoadAttempt] = useState(0);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [actionError, setActionError] = useState('');
  const [feedback, setFeedback] = useState('');
  const [cancelReason, setCancelReason] = useState('');
  const [decisionNote, setDecisionNote] = useState('');
  const [reviewNote, setReviewNote] = useState('');
  const [issueCategory, setIssueCategory] = useState<IssueCategory>('incomplete_work');
  const [rescheduleDate, setRescheduleDate] = useState('');
  const [rescheduleStart, setRescheduleStart] = useState('');
  const [rescheduleEnd, setRescheduleEnd] = useState('');
  const [rescheduleReason, setRescheduleReason] = useState('');
  const [busy, setBusy] = useState(false);
  const cancelKey = useRef<string | null>(null);
  const quoteDecisionKey = useRef<string | null>(null);
  const quoteDecisionAction = useRef<'approved' | 'rejected' | null>(null);
  const reviewKey = useRef<string | null>(null);
  const reviewAction = useRef<'confirm' | 'report_issue' | null>(null);
  const rescheduleKey = useRef<string | null>(null);

  const refreshLiveBooking = useCallback(
    async (isCurrent: () => boolean) => {
      try {
        const updated = await getCustomerBooking(bookingId);
        if (isCurrent()) {
          setBooking(updated);
          setLoadError('');
        }
      } catch (error) {
        if (isCurrent()) {
          setBooking(null);
          setLoadError(messageForBookingError(error));
        }
      }
    },
    [bookingId],
  );
  const liveConnection = useRealtimeRefresh(refreshLiveBooking, !busy);

  useEffect(() => {
    setBooking(null);
    setActionError('');
    setFeedback('');
    setCancelReason('');
    setDecisionNote('');
    setReviewNote('');
    setIssueCategory('incomplete_work');
    setRescheduleDate('');
    setRescheduleStart('');
    setRescheduleEnd('');
    setRescheduleReason('');
    cancelKey.current = null;
    quoteDecisionKey.current = null;
    quoteDecisionAction.current = null;
    reviewKey.current = null;
    reviewAction.current = null;
    rescheduleKey.current = null;
  }, [bookingId]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setLoadError('');
    void getCustomerBooking(bookingId)
      .then((result) => {
        if (active) setBooking(result);
      })
      .catch((error: unknown) => {
        if (!active) return;
        setBooking(null);
        setLoadError(messageForBookingError(error));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [bookingId, loadAttempt]);

  const cancel = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const reason = cancelReason.trim();
    if (reason.length < 5) {
      setActionError('Add a cancellation reason of at least five characters.');
      return;
    }
    cancelKey.current ??= newIdempotencyKey();
    setBusy(true);
    setActionError('');
    setFeedback('');
    try {
      const updated = await cancelCustomerBooking(bookingId, reason, cancelKey.current);
      cancelKey.current = null;
      setBooking(updated);
      setCancelReason('');
      setFeedback(
        'Your service request was cancelled. The cancellation is recorded in its history.',
      );
    } catch (error) {
      setActionError(messageForBookingError(error));
    } finally {
      setBusy(false);
    }
  };

  const reviewCompletion = async (decision: 'confirm' | 'report_issue') => {
    const note = reviewNote.trim();
    if (decision === 'report_issue' && note.length < 10) {
      setActionError('Describe the unresolved issue in at least 10 characters.');
      return;
    }
    if (reviewAction.current !== decision || !reviewKey.current) {
      reviewKey.current = newIdempotencyKey();
      reviewAction.current = decision;
    }
    setBusy(true);
    setActionError('');
    setFeedback('');
    try {
      const updated = await reviewCustomerCompletion(
        bookingId,
        decision === 'confirm'
          ? { decision, note: note || null }
          : { decision, note, category: issueCategory },
        reviewKey.current,
      );
      reviewKey.current = null;
      reviewAction.current = null;
      setBooking(updated);
      setReviewNote('');
      setFeedback(
        decision === 'confirm'
          ? 'You confirmed the completed work. Thank you.'
          : 'Your issue report is recorded. FixNear support will review it; the job is not closed as confirmed.',
      );
    } catch (error) {
      setActionError(messageForBookingError(error));
    } finally {
      setBusy(false);
    }
  };

  const reschedule = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const reason = rescheduleReason.trim();
    if (reason.length < 5) {
      setActionError('Add a short reason of at least five characters for the new window.');
      return;
    }
    rescheduleKey.current ??= newIdempotencyKey();
    setBusy(true);
    setActionError('');
    setFeedback('');
    try {
      const updated = await rescheduleCustomerBooking(
        bookingId,
        {
          preferred_date: rescheduleDate,
          preferred_start: rescheduleStart,
          preferred_end: rescheduleEnd,
          timezone_name: booking?.timezone_name ?? 'Asia/Kolkata',
          reason,
        },
        rescheduleKey.current,
      );
      rescheduleKey.current = null;
      setBooking(updated);
      setRescheduleDate('');
      setRescheduleStart('');
      setRescheduleEnd('');
      setRescheduleReason('');
      setFeedback('The preferred window changed. The change is recorded in the request history.');
    } catch (error) {
      setActionError(messageForBookingError(error));
    } finally {
      setBusy(false);
    }
  };

  const decideQuote = async (quoteId: string, decision: 'approved' | 'rejected') => {
    const note = decisionNote.trim();
    if (decision === 'rejected' && note.length < 5) {
      setActionError('Add a short reason of at least five characters before declining the quote.');
      return;
    }
    if (note && note.length < 5) {
      setActionError('A quote note must be at least five characters, or leave it blank.');
      return;
    }
    if (quoteDecisionAction.current !== decision || !quoteDecisionKey.current) {
      quoteDecisionKey.current = newIdempotencyKey();
      quoteDecisionAction.current = decision;
    }
    setBusy(true);
    setActionError('');
    setFeedback('');
    try {
      const updated = await decideCustomerQuote(
        bookingId,
        quoteId,
        decision,
        note,
        quoteDecisionKey.current,
      );
      quoteDecisionKey.current = null;
      setBooking(updated);
      setDecisionNote('');
      setFeedback(
        decision === 'approved'
          ? 'Your approval of this PriceLock version is recorded. The technician can now proceed with the approved scope.'
          : 'Your decision was recorded. A revised quote requires your fresh approval before paid work starts.',
      );
    } catch (error) {
      setActionError(messageForBookingError(error));
    } finally {
      setBusy(false);
    }
  };

  if (loading) {
    return (
      <BookingFrame>
        <h1 className="sr-only">Service request details</h1>
        <LoadingNotice label="Loading your private service request…" />
      </BookingFrame>
    );
  }

  if (loadError || !booking) {
    return (
      <BookingFrame narrow>
        <DashboardPageHeader
          eyebrow="Customer · private request"
          title="Service request details"
          description="Booking addresses and service notes are visible only to the customer who owns the request and authorized service roles."
        />
        <div className="grid gap-4">
          <Notice kind="error">
            {loadError || 'This service request is not available to your account.'}
          </Notice>
          <div className="flex flex-wrap gap-3">
            <Button href="/bookings" variant="secondary">
              <ArrowLeft aria-hidden="true" size={15} /> My requests
            </Button>
            <button
              type="button"
              onClick={() => setLoadAttempt((attempt) => attempt + 1)}
              className="inline-flex min-h-12 items-center gap-2 rounded-xl border border-midnight/15 bg-white px-4 text-sm font-semibold text-midnight hover:bg-[#f4f6f8] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-midnight"
            >
              <RefreshCw aria-hidden="true" size={15} />
              Refresh
            </button>
          </div>
        </div>
      </BookingFrame>
    );
  }

  const canCancel = customerCancellableStatuses.includes(booking.status);
  const canReschedule = customerReschedulableStatuses.includes(booking.status);
  const completion = booking.completion ?? null;
  const completionState = booking.completion_state;
  const currentQuote = booking.quotes.find((quote) => quote.is_current) ?? null;
  const canDecideQuote =
    booking.status === 'quote_pending' &&
    currentQuote?.status === 'pending' &&
    !currentQuote.is_expired;
  const address = booking.address;

  return (
    <BookingFrame narrow>
      {booking.appliance ? (
        <section aria-label="Linked appliance" className="mb-4 rounded-xl border bg-white p-4">
          <h2 className="font-semibold">Linked appliance</h2>
          <p className="text-sm">
            {booking.appliance.name} · {booking.appliance.brand} {booking.appliance.model_number}
          </p>
          <p className="text-xs">
            Customer-entered equipment details. Private serial numbers and documents are not
            included.
          </p>
        </section>
      ) : null}
      <DashboardPageHeader
        eyebrow="Customer · private service request"
        title={booking.service_title}
        description={`Reference ${booking.booking_reference ?? booking.id} · Submitted ${formatBookingDate(booking.created_at.slice(0, 10))}. Review the status, proposed scope, and activity recorded for this request.`}
        action={
          <Button href="/bookings" variant="secondary" size="small">
            <ArrowLeft aria-hidden="true" size={15} /> My requests
          </Button>
        }
      />

      {actionError ? <Notice kind="error">{actionError}</Notice> : null}
      {feedback ? (
        <div className="mt-4">
          <Notice kind="success">{feedback}</Notice>
        </div>
      ) : null}

      <div className="mt-5 grid gap-5">
        {['requested', 'accepted'].includes(booking.status) ? (
          <BookingMatchingPanel bookingId={bookingId} onAccepted={refreshAccepted} />
        ) : null}
        <DashboardCard
          title="Request status"
          description="The preferred time is a request, not an appointment confirmation. A technician is not matched automatically."
          icon={ShieldCheck}
        >
          <div className="flex flex-wrap items-center gap-3">
            <BookingStatusPill status={booking.status} />
            <span className="rounded-full bg-[#f1f3f5] px-3 py-1 text-xs font-semibold text-midnight/70">
              {completionStateLabels[completionState]}
            </span>
            {booking.escalation_status === 'escalated' ? (
              <span className="rounded-full bg-[#fff3f1] px-3 py-1 text-xs font-semibold text-[#8d3028]">
                Being reviewed by FixNear support
              </span>
            ) : null}
          </div>
          <dl className="mt-5 grid gap-4 border-t border-midnight/8 pt-5 sm:grid-cols-2">
            <div>
              <dt className="text-xs font-semibold uppercase tracking-[0.1em] text-muted">
                Preferred window
              </dt>
              <dd className="mt-1 flex items-start gap-2 text-sm leading-6 text-midnight/75">
                <CalendarDays aria-hidden="true" className="mt-1 shrink-0 text-muted" size={15} />
                {formatBookingDate(booking.preferred_date)} ·{' '}
                {formatWindow(booking.preferred_start, booking.preferred_end)} ·{' '}
                {booking.timezone_name}
              </dd>
            </div>
            <div>
              <dt className="text-xs font-semibold uppercase tracking-[0.1em] text-muted">
                Assigned technician
              </dt>
              <dd className="mt-1 text-sm leading-6 text-midnight/75">
                {booking.assigned_technician_name ?? 'Not assigned yet'}
              </dd>
            </div>
          </dl>
          {booking.status === 'approved' ? (
            <p className="mt-4 rounded-xl border border-[#cbe7ae] bg-[#eef7e5] p-3 text-sm leading-6 text-midnight/75">
              The current PriceLock quotation has been approved. Paid repair work still starts only
              after the assigned technician records that work has begun.
            </p>
          ) : null}
          {booking.status === 'quote_rejected' ? (
            <p className="mt-4 rounded-xl border border-midnight/10 bg-[#f8faf7] p-3 text-sm leading-6 text-midnight/65">
              The latest quote was declined. Any revised version will need a fresh decision from
              you.
            </p>
          ) : null}
        </DashboardCard>

        {completion ? (
          <DashboardCard
            title="Technician completion"
            description="The technician marked the work complete. Review what was submitted before confirming."
            icon={ShieldCheck}
          >
            <CompletionPanel completion={completion} reviewer="customer" />
            {completion.state === 'pending_customer' ? (
              <div className="mt-5 border-t border-midnight/8 pt-5">
                <label
                  htmlFor="completion-review-note"
                  className="grid gap-1.5 text-sm font-semibold text-midnight"
                >
                  Note for the technician · optional when confirming, required when reporting an
                  issue
                  <textarea
                    id="completion-review-note"
                    value={reviewNote}
                    maxLength={2000}
                    onChange={(event) => {
                      reviewKey.current = null;
                      reviewAction.current = null;
                      setReviewNote(event.currentTarget.value);
                    }}
                    rows={3}
                    className="w-full resize-y rounded-xl border border-midnight/15 bg-white px-3.5 py-3 text-sm font-normal leading-6 text-midnight outline-none focus:border-midnight/50 focus:ring-2 focus:ring-lime/55"
                  />
                </label>
                <fieldset className="mt-4 grid gap-1.5">
                  <legend className="text-sm font-semibold text-midnight">
                    Kind of unresolved issue · used only when reporting
                  </legend>
                  {issueCategories.map((category) => (
                    <label
                      key={category}
                      htmlFor={`issue-category-${category}`}
                      className="flex min-h-11 items-center gap-3 rounded-xl border border-midnight/10 bg-white px-3 text-sm text-midnight/80"
                    >
                      <input
                        id={`issue-category-${category}`}
                        type="radio"
                        name="issue-category"
                        value={category}
                        checked={issueCategory === category}
                        onChange={() => {
                          reviewKey.current = null;
                          reviewAction.current = null;
                          setIssueCategory(category);
                        }}
                        className="size-4 shrink-0"
                      />
                      {issueCategoryLabels[category]}
                    </label>
                  ))}
                </fieldset>
                <div className="mt-4 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void reviewCompletion('report_issue')}
                    className="inline-flex min-h-11 items-center justify-center rounded-xl border border-[#d99b93] px-4 text-sm font-semibold text-[#8d3028] disabled:opacity-50"
                  >
                    Report unresolved issue
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void reviewCompletion('confirm')}
                    className="inline-flex min-h-11 items-center justify-center rounded-xl bg-midnight px-4 text-sm font-semibold text-white disabled:opacity-50"
                  >
                    {busy ? 'Recording…' : 'Confirm completed work'}
                  </button>
                </div>
              </div>
            ) : (
              <p className="mt-4 rounded-xl border border-midnight/10 bg-[#f8faf7] p-3 text-xs leading-5 text-muted">
                {completion.state === 'confirmed'
                  ? 'You confirmed this work. The record is kept in the service history.'
                  : 'You reported an unresolved issue. FixNear support will review it. The booking is not silently closed.'}
              </p>
            )}
          </DashboardCard>
        ) : null}

        {booking.service_record ? (
          <DashboardCard
            title="HomePassport service record"
            description="A verified repair record was added to the linked appliance’s HomePassport history."
            icon={ShieldCheck}
          >
            <a
              href={`/dashboard/homepassport/${booking.service_record.appliance_id}`}
              className="inline-flex min-h-11 items-center gap-2 rounded-xl border border-midnight/15 bg-white px-4 text-sm font-semibold text-midnight hover:bg-[#f4f6f8]"
            >
              View appliance service history
            </a>
          </DashboardCard>
        ) : null}

        <DashboardCard
          title="Technician progress updates"
          description="Updates recorded by the assigned technician. They are manual notes, not live tracking."
          icon={CalendarDays}
        >
          <ProgressUpdatesList updates={booking.progress_updates} />
        </DashboardCard>

        <BookingMedia bookingId={bookingId} canUpload />
        <a
          className="inline-flex min-h-12 items-center underline"
          href={`/bookings/${bookingId}/communication`}
        >
          Booking communication and contact safety
        </a>
        <BookingLocationSharing
          bookingId={bookingId}
          viewer="customer"
          customerLocation={
            booking.address?.latitude != null && booking.address.longitude != null
              ? { latitude: booking.address.latitude, longitude: booking.address.longitude }
              : null
          }
        />

        <DashboardCard
          title="Technician visit status and ETA"
          description="Visit updates are submitted manually for this booking. FixNear does not track technician movement in the background."
          icon={CalendarDays}
        >
          {booking.visit ? (
            <p className="text-sm leading-6 text-midnight/75">
              Status:{' '}
              <strong className="capitalize">{booking.visit.status.replaceAll('_', ' ')}</strong>
              {booking.visit.eta_at && booking.visit.eta_source && booking.visit.eta_updated_at
                ? ` · ETA ${new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(booking.visit.eta_at))} (device local time)`
                : ' · no ETA provided'}
              {booking.visit.eta_at && booking.visit.eta_source && booking.visit.eta_updated_at
                ? ` · ${booking.visit.eta_source === 'admin_manual' ? 'Admin' : 'Technician'} estimate, updated ${new Date(booking.visit.eta_updated_at).toLocaleString()}`
                : ''}
            </p>
          ) : (
            <p className="text-sm leading-6 text-midnight/65">
              No visit status or ETA has been recorded. Your preferred window is not a confirmed
              appointment.
            </p>
          )}
          <p className="mt-3 rounded-xl bg-[#f8faf7] p-3 text-xs leading-5 text-muted">
            Live technician location sharing is unavailable. No live movement is shown or collected.
          </p>
        </DashboardCard>

        {address ? (
          <DashboardCard
            title="Service address and issue"
            description="These details are part of your private booking record."
            icon={MapPin}
          >
            <address className="not-italic text-sm leading-6 text-midnight/75">
              <span className="font-semibold text-midnight">
                {address.label} · {address.recipient_name}
              </span>
              <br />
              {address.address_line1}
              {address.address_line2 ? `, ${address.address_line2}` : ''}
              <br />
              {address.locality}, {address.city}, {address.state} {address.postal_code}
              {address.contact_phone ? (
                <>
                  <br />
                  Contact phone: {address.contact_phone}
                </>
              ) : null}
            </address>
            <div className="mt-5 border-t border-midnight/8 pt-4">
              <h3 className="text-sm font-semibold text-midnight">Issue description</h3>
              <p className="mt-2 whitespace-pre-wrap break-words text-sm leading-6 text-midnight/70">
                {booking.problem_description}
              </p>
            </div>
            {booking.cancellation_reason ? (
              <p className="mt-4 rounded-xl bg-[#f8faf7] p-3 text-sm leading-6 text-midnight/65">
                <span className="font-semibold text-midnight">Cancellation note: </span>
                {booking.cancellation_reason}
              </p>
            ) : null}
          </DashboardCard>
        ) : (
          <Notice kind="error">
            The private service address is unavailable in this booking response.
          </Notice>
        )}

        <PriceLockBreakdownPanel
          bookingId={bookingId}
          viewer="customer"
          refreshKey={booking.updated_at}
        />

        {booking.invoices.length ? (
          <DashboardCard
            title="Invoices"
            description="Invoices generated from your accepted PriceLock quote. Finalized invoices are never edited; corrections happen through recorded credit notes."
            icon={ShieldCheck}
          >
            <BookingInvoiceList invoices={booking.invoices} />
          </DashboardCard>
        ) : null}

        <DashboardCard
          title="PriceLock quote history"
          description="Each version is itemized. The total is the technician's proposal, not a payment or an automatic work authorization."
          icon={ShieldCheck}
        >
          {booking.quotes.length > 0 ? (
            <div className="grid gap-4">
              {booking.quotes.map((quote) => (
                <PriceLockQuoteCard
                  key={quote.id}
                  quote={quote}
                  actions={
                    canDecideQuote && quote.id === currentQuote?.id ? (
                      <div>
                        <p className="text-xs leading-5 text-midnight/60">
                          Review the exact scope above. Approval is specific to this version; a
                          revised quote will need a new decision. No payment is collected here.
                        </p>
                        <label
                          htmlFor="quote-decision-note"
                          className="mt-4 grid gap-1.5 text-sm font-semibold text-midnight"
                        >
                          Note · required when declining
                          <textarea
                            id="quote-decision-note"
                            value={decisionNote}
                            maxLength={1000}
                            onChange={(event) => {
                              quoteDecisionKey.current = null;
                              setDecisionNote(event.currentTarget.value);
                            }}
                            rows={3}
                            className="w-full resize-y rounded-xl border border-midnight/15 bg-white px-3.5 py-3 text-sm font-normal leading-6 text-midnight outline-none focus:border-midnight/50 focus:ring-2 focus:ring-lime/55"
                          />
                        </label>
                        <div className="mt-4 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => void decideQuote(quote.id, 'rejected')}
                            className="inline-flex min-h-11 items-center justify-center rounded-xl border border-[#d99b93] px-4 text-sm font-semibold text-[#8d3028] disabled:opacity-50"
                          >
                            Decline quote
                          </button>
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => void decideQuote(quote.id, 'approved')}
                            className="inline-flex min-h-11 items-center justify-center rounded-xl bg-midnight px-4 text-sm font-semibold text-white disabled:opacity-50"
                          >
                            {busy ? 'Recording decision…' : 'Approve this quote'}
                          </button>
                        </div>
                      </div>
                    ) : undefined
                  }
                />
              ))}
            </div>
          ) : (
            <p className="rounded-xl border border-dashed border-midnight/15 bg-[#f8faf7] p-4 text-sm leading-6 text-midnight/60">
              No PriceLock quotation has been issued. No price is estimated or shown until the
              technician submits an itemized proposal.
            </p>
          )}
          {currentQuote?.is_expired ? (
            <div className="mt-4">
              <Notice kind="info">
                This current quote has expired. Ask the technician for a revised version before
                making a decision.
              </Notice>
            </div>
          ) : null}
        </DashboardCard>

        {canReschedule ? (
          <DashboardCard
            title="Reschedule preferred window"
            description="Choose a future window. The previous and new windows are kept in the request history."
            icon={CalendarDays}
          >
            <form onSubmit={reschedule} className="grid gap-4 sm:grid-cols-2" noValidate>
              <label
                htmlFor="reschedule-date"
                className="grid gap-1.5 text-sm font-semibold text-midnight"
              >
                Date
                <input
                  id="reschedule-date"
                  type="date"
                  required
                  value={rescheduleDate}
                  onChange={(event) => {
                    rescheduleKey.current = null;
                    setRescheduleDate(event.currentTarget.value);
                  }}
                  className="min-h-11 rounded-xl border border-midnight/15 bg-white px-3 text-sm font-normal text-midnight outline-none focus:border-midnight/50 focus:ring-2 focus:ring-lime/55"
                />
              </label>
              <div className="grid grid-cols-2 gap-3">
                <label
                  htmlFor="reschedule-start"
                  className="grid gap-1.5 text-sm font-semibold text-midnight"
                >
                  From
                  <input
                    id="reschedule-start"
                    type="time"
                    required
                    value={rescheduleStart}
                    onChange={(event) => {
                      rescheduleKey.current = null;
                      setRescheduleStart(event.currentTarget.value);
                    }}
                    className="min-h-11 rounded-xl border border-midnight/15 bg-white px-3 text-sm font-normal text-midnight outline-none focus:border-midnight/50 focus:ring-2 focus:ring-lime/55"
                  />
                </label>
                <label
                  htmlFor="reschedule-end"
                  className="grid gap-1.5 text-sm font-semibold text-midnight"
                >
                  Until
                  <input
                    id="reschedule-end"
                    type="time"
                    required
                    value={rescheduleEnd}
                    onChange={(event) => {
                      rescheduleKey.current = null;
                      setRescheduleEnd(event.currentTarget.value);
                    }}
                    className="min-h-11 rounded-xl border border-midnight/15 bg-white px-3 text-sm font-normal text-midnight outline-none focus:border-midnight/50 focus:ring-2 focus:ring-lime/55"
                  />
                </label>
              </div>
              <label
                htmlFor="reschedule-reason"
                className="grid gap-1.5 text-sm font-semibold text-midnight sm:col-span-2"
              >
                Reason
                <textarea
                  id="reschedule-reason"
                  required
                  minLength={5}
                  maxLength={1000}
                  value={rescheduleReason}
                  onChange={(event) => {
                    rescheduleKey.current = null;
                    setRescheduleReason(event.currentTarget.value);
                  }}
                  rows={2}
                  className="w-full resize-y rounded-xl border border-midnight/15 bg-white px-3.5 py-3 text-sm font-normal leading-6 text-midnight outline-none focus:border-midnight/50 focus:ring-2 focus:ring-lime/55"
                />
              </label>
              <div className="flex sm:col-span-2 sm:justify-end">
                <button
                  type="submit"
                  disabled={busy}
                  className="inline-flex min-h-11 items-center justify-center rounded-xl border border-midnight/15 bg-white px-4 text-sm font-semibold text-midnight disabled:opacity-50"
                >
                  {busy ? 'Saving…' : 'Save new preferred window'}
                </button>
              </div>
            </form>
            <RescheduleHistoryList reschedules={booking.reschedules} />
          </DashboardCard>
        ) : booking.reschedules.length > 0 ? (
          <DashboardCard
            title="Reschedule history"
            description="Recorded preferred-window changes for this request."
            icon={CalendarDays}
          >
            <RescheduleHistoryList reschedules={booking.reschedules} />
          </DashboardCard>
        ) : null}

        <DashboardCard
          title="Request history"
          description="Events are shown in recorded sequence. Notes are limited to information visible to you."
          icon={CalendarDays}
        >
          <p className="text-sm text-midnight/65">{liveConnection}</p>
          <BookingTimeline events={booking.events} />
        </DashboardCard>

        {canCancel ? (
          <DashboardCard
            title="Cancel this request"
            description="Customers may cancel before paid work begins. Once repair work has started, contact FixNear support instead."
            icon={RefreshCw}
          >
            <form onSubmit={cancel} noValidate>
              <label
                htmlFor="cancel-reason"
                className="grid gap-2 text-sm font-semibold text-midnight"
              >
                Reason for cancellation
                <textarea
                  id="cancel-reason"
                  minLength={5}
                  maxLength={1000}
                  required
                  value={cancelReason}
                  onChange={(event) => {
                    cancelKey.current = null;
                    setCancelReason(event.currentTarget.value);
                  }}
                  rows={3}
                  className="w-full resize-y rounded-xl border border-midnight/15 bg-white px-3.5 py-3 text-sm font-normal leading-6 text-midnight outline-none focus:border-midnight/50 focus:ring-2 focus:ring-lime/55"
                />
              </label>
              <button
                type="submit"
                disabled={busy}
                className="mt-4 inline-flex min-h-11 items-center justify-center rounded-xl border border-[#d99b93] px-4 text-sm font-semibold text-[#8d3028] hover:bg-[#fff3f1] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-midnight disabled:opacity-50"
              >
                {busy ? 'Cancelling…' : 'Cancel service request'}
              </button>
            </form>
          </DashboardCard>
        ) : booking.status === 'in_progress' ? (
          <Notice kind="info">
            This request is already in progress. The customer cancellation window has closed;
            contact FixNear support if you need help.
          </Notice>
        ) : null}
      </div>
    </BookingFrame>
  );
}
