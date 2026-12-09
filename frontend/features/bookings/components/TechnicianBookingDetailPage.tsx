'use client';

import { TechnicianJobReports } from './TechnicianJobReports';

import { useRealtimeRefresh } from '@/features/notifications/useRealtimeRefresh';

import { useCallback, useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import Link from 'next/link';
import {
  ArrowLeft,
  CalendarDays,
  ClipboardList,
  MapPin,
  Plus,
  RefreshCw,
  ShieldCheck,
  Trash2,
} from 'lucide-react';

import { BookingLocationSharing } from '@/features/bookings/components/BookingLocationSharing';
import { BookingMedia } from '@/features/bookings/components/BookingMedia';
import { DashboardCard } from '@/features/dashboard/components/DashboardCard';
import { DashboardPageHeader } from '@/features/dashboard/components/DashboardPageHeader';
import {
  BookingStatusPill,
  BookingTimeline,
  CompletionPanel,
  formatBookingDate,
  formatWindow,
  LoadingNotice,
  messageForBookingError,
  Notice,
  PriceLockQuoteCard,
  ProgressUpdatesList,
  RescheduleHistoryList,
} from '@/features/bookings/components/booking-ui';
import {
  createTechnicianQuote,
  getTechnicianBooking,
  newIdempotencyKey,
  recordTechnicianProgress,
  respondToAssignment,
  transitionTechnicianBooking,
  updateTechnicianBookingVisit,
} from '@/lib/api/bookings';
import { EvidencePicker } from '@/features/bookings/components/EvidencePicker';
import { PriceLockBreakdownPanel } from '@/features/bookings/components/PriceLockBreakdownPanel';
import { BookingInvoiceList } from '@/features/bookings/components/BookingInvoiceSummary';
import type {
  BookingDetail,
  BookingVisitStatus,
  QuoteLineType,
  TechnicianTransitionAction,
} from '@/lib/api/bookings';

const MAX_UNIT_PAISE = 10_000_000_000n;
const MAX_QUOTE_TOTAL_PAISE = 1_000_000_000_000n;
const quoteEditableStatuses = [
  'inspection_pending',
  'quote_pending',
  'quote_rejected',
  'approved',
] as const;
const progressRecordableStatuses = [
  'accepted',
  'preparing',
  'inspection_pending',
  'quote_pending',
  'quote_rejected',
  'approved',
  'in_progress',
] as const;
const quoteLineTypes: { value: QuoteLineType; label: string }[] = [
  { value: 'inspection', label: 'Inspection' },
  { value: 'labour', label: 'Labour' },
  { value: 'part', label: 'Part or material' },
  { value: 'additional_fee', label: 'Additional fee' },
  { value: 'tax', label: 'Tax' },
];

type QuoteLineDraft = {
  key: number;
  line_type: QuoteLineType;
  description: string;
  quantity: string;
  amount_rupees: string;
  // Phase15 seller disclosures; only sent when line_type is 'part'.
  warranty_note: string;
  return_note: string;
  availability_note: string;
};

function newLineDraft(key: number): QuoteLineDraft {
  return {
    key,
    line_type: 'inspection',
    description: '',
    quantity: '1',
    amount_rupees: '',
    warranty_note: '',
    return_note: '',
    availability_note: '',
  };
}

function parseRupees(value: string): number | null {
  const match = /^(\d+)(?:\.(\d{1,2}))?$/.exec(value.trim());
  if (!match) return null;
  try {
    const paise = BigInt(match[1]) * 100n + BigInt((match[2] ?? '').padEnd(2, '0') || '0');
    if (paise > MAX_UNIT_PAISE) return null;
    return Number(paise);
  } catch {
    return null;
  }
}

function localDateTimeInput(date: Date): string {
  const localDate = new Date(date.getTime() - date.getTimezoneOffset() * 60_000);
  return localDate.toISOString().slice(0, 16);
}

function defaultQuoteExpiry(): string {
  return localDateTimeInput(new Date(Date.now() + 24 * 60 * 60 * 1000));
}

function quoteTotal(items: QuoteLineDraft[]): number | null {
  let total = 0n;
  for (const item of items) {
    const quantity = Number(item.quantity);
    const unitAmount = parseRupees(item.amount_rupees);
    if (!Number.isInteger(quantity) || quantity < 1 || quantity > 10_000 || unitAmount === null) {
      return null;
    }
    total += BigInt(quantity) * BigInt(unitAmount);
    if (total > MAX_QUOTE_TOTAL_PAISE) return null;
  }
  return Number(total);
}

function formatRupees(paise: number): string {
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(paise / 100);
}

type TechnicianBookingDetailPageProps = { bookingId: string };

export function TechnicianBookingDetailPage({ bookingId }: TechnicianBookingDetailPageProps) {
  const [booking, setBooking] = useState<BookingDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [loadAttempt, setLoadAttempt] = useState(0);
  const [actionError, setActionError] = useState('');
  const [feedback, setFeedback] = useState('');
  const [busy, setBusy] = useState(false);
  const [assignmentNote, setAssignmentNote] = useState('');
  const [assignmentReason, setAssignmentReason] = useState('other');
  const [transitionNote, setTransitionNote] = useState('');
  const [declined, setDeclined] = useState(false);
  const [quoteItems, setQuoteItems] = useState<QuoteLineDraft[]>([newLineDraft(1)]);
  const lineKey = useRef(1);
  const [quoteExpiry, setQuoteExpiry] = useState('');
  const [visitStatusDraft, setVisitStatusDraft] = useState<BookingVisitStatus>('scheduled');
  const [visitEtaDraft, setVisitEtaDraft] = useState('');
  const [progressNote, setProgressNote] = useState('');
  const [progressEvidence, setProgressEvidence] = useState<string[]>([]);
  const [completionNote, setCompletionNote] = useState('');
  const [completionEvidence, setCompletionEvidence] = useState<string[]>([]);
  const [localTimezone, setLocalTimezone] = useState('device local time');
  const [technicianNotes, setTechnicianNotes] = useState('');
  const [revisionReason, setRevisionReason] = useState('');
  const [quoteIdempotencyKey, setQuoteIdempotencyKey] = useState<string | null>(null);
  const assignmentKey = useRef<string | null>(null);
  const assignmentAction = useRef<'accept' | 'decline' | null>(null);
  const visitKey = useRef<string | null>(null);
  const progressKey = useRef<string | null>(null);
  const transitionKeys = useRef<Record<TechnicianTransitionAction, string | null>>({
    start_preparation: null,
    start_inspection: null,
    start_work: null,
    complete: null,
  });

  const refreshLiveBooking = useCallback(
    async (isCurrent: () => boolean) => {
      try {
        const updated = await getTechnicianBooking(bookingId);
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
    setLoadError('');
    setActionError('');
    setFeedback('');
    setDeclined(false);
    setAssignmentNote('');
    setTransitionNote('');
    setTechnicianNotes('');
    setRevisionReason('');
    setQuoteExpiry(defaultQuoteExpiry());
    setQuoteItems([newLineDraft(1)]);
    setQuoteIdempotencyKey(null);
    setVisitStatusDraft('scheduled');
    setVisitEtaDraft('');
    setProgressNote('');
    setProgressEvidence([]);
    setCompletionNote('');
    setCompletionEvidence([]);
    lineKey.current = 1;
    assignmentKey.current = null;
    assignmentAction.current = null;
    visitKey.current = null;
    progressKey.current = null;
    transitionKeys.current = {
      start_preparation: null,
      start_inspection: null,
      start_work: null,
      complete: null,
    };
  }, [bookingId]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setLoadError('');
    void getTechnicianBooking(bookingId)
      .then((result) => {
        if (!active) return;
        setBooking(result);
        setVisitStatusDraft(result.visit?.status ?? 'scheduled');
        setVisitEtaDraft(
          result.visit?.eta_at ? localDateTimeInput(new Date(result.visit.eta_at)) : '',
        );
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

  useEffect(() => {
    setLocalTimezone(Intl.DateTimeFormat().resolvedOptions().timeZone || 'device local time');
  }, []);

  const changeQuote = (update: (items: QuoteLineDraft[]) => QuoteLineDraft[]) => {
    setQuoteIdempotencyKey(null);
    setQuoteItems(update);
  };

  const respond = async (decision: 'accept' | 'decline') => {
    if (assignmentAction.current !== decision || !assignmentKey.current) {
      assignmentKey.current = newIdempotencyKey();
      assignmentAction.current = decision;
    }
    setBusy(true);
    setActionError('');
    setFeedback('');
    try {
      const result = await respondToAssignment(
        bookingId,
        decision,
        assignmentNote.trim(),
        assignmentKey.current,
        assignmentReason,
      );
      if (decision === 'decline') {
        assignmentKey.current = null;
        assignmentAction.current = null;
        setDeclined(true);
        setFeedback('You declined this assignment. It has been returned to the admin queue.');
      } else {
        const updated = await getTechnicianBooking(bookingId);
        assignmentKey.current = null;
        assignmentAction.current = null;
        setBooking(updated);
        setAssignmentNote('');
        setFeedback(
          `Assignment accepted. Current booking status: ${result.status.replaceAll('_', ' ')}.`,
        );
      }
    } catch (error) {
      setActionError(messageForBookingError(error));
    } finally {
      setBusy(false);
    }
  };

  const transition = async (action: TechnicianTransitionAction) => {
    transitionKeys.current[action] ??= newIdempotencyKey();
    setBusy(true);
    setActionError('');
    setFeedback('');
    // For completion, use the dedicated completion note and evidence selection.
    const note = action === 'complete' ? completionNote.trim() : transitionNote.trim();
    const evidence = action === 'complete' ? completionEvidence : [];
    try {
      const updated = await transitionTechnicianBooking(
        bookingId,
        action,
        note,
        transitionKeys.current[action]!,
        evidence,
      );
      transitionKeys.current[action] = null;
      setBooking(updated);
      if (action === 'complete') {
        setCompletionNote('');
        setCompletionEvidence([]);
      } else {
        setTransitionNote('');
      }
      setFeedback(
        action === 'start_preparation'
          ? 'Preparation recorded. The customer can see this status.'
          : action === 'start_inspection'
            ? 'Inspection start recorded.'
            : action === 'start_work'
              ? 'Repair work start recorded against the approved PriceLock quote.'
              : 'Service completion recorded. The customer must confirm or report an issue.',
      );
    } catch (error) {
      setActionError(messageForBookingError(error));
    } finally {
      setBusy(false);
    }
  };

  const recordProgress = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const note = progressNote.trim();
    if (note.length < 3) {
      setActionError('Add a short progress note of at least three characters.');
      return;
    }
    progressKey.current ??= newIdempotencyKey();
    setBusy(true);
    setActionError('');
    setFeedback('');
    try {
      const updated = await recordTechnicianProgress(
        bookingId,
        { note, attachment_ids: progressEvidence },
        progressKey.current,
      );
      progressKey.current = null;
      setBooking(updated);
      setProgressNote('');
      setProgressEvidence([]);
      setFeedback('Progress update recorded and visible to the customer.');
    } catch (error) {
      setActionError(messageForBookingError(error));
    } finally {
      setBusy(false);
    }
  };

  const saveVisit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    visitKey.current ??= newIdempotencyKey();
    setBusy(true);
    setActionError('');
    setFeedback('');
    try {
      const updatedVisit = await updateTechnicianBookingVisit(
        bookingId,
        {
          status: visitStatusDraft,
          eta_at: visitEtaDraft ? new Date(visitEtaDraft).toISOString() : null,
        },
        visitKey.current,
      );
      visitKey.current = null;
      setBooking((current) => (current ? { ...current, visit: updatedVisit } : current));
      setFeedback('Manual visit status and ETA saved. No live location was collected.');
    } catch (error) {
      setActionError(messageForBookingError(error));
    } finally {
      setBusy(false);
    }
  };

  const issueQuote = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setActionError('');
    setFeedback('');
    if (!quoteItems.length || quoteItems.length > 40) {
      setActionError('A PriceLock quote must contain between one and 40 itemized lines.');
      return;
    }
    const items = [];
    for (const [index, item] of quoteItems.entries()) {
      const quantity = Number(item.quantity);
      const unitAmountPaise = parseRupees(item.amount_rupees);
      if (!item.description.trim() || item.description.trim().length > 240) {
        setActionError(`Add a description of up to 240 characters for line ${index + 1}.`);
        return;
      }
      if (!Number.isInteger(quantity) || quantity < 1 || quantity > 10_000) {
        setActionError(`Enter a whole-number quantity from 1 to 10,000 for line ${index + 1}.`);
        return;
      }
      if (unitAmountPaise === null) {
        setActionError(
          `Enter a valid amount in rupees with up to two decimal places for line ${index + 1}.`,
        );
        return;
      }
      if (item.line_type === 'part') {
        for (const [field, value] of [
          ['warranty', item.warranty_note],
          ['return', item.return_note],
          ['availability', item.availability_note],
        ] as const) {
          if (value.trim() && value.trim().length > 500) {
            setActionError(
              `Keep the part ${field} note for line ${index + 1} within 500 characters.`,
            );
            return;
          }
        }
        items.push({
          line_type: item.line_type,
          description: item.description.trim(),
          quantity,
          unit_amount_paise: unitAmountPaise,
          warranty_note: item.warranty_note.trim() || null,
          return_note: item.return_note.trim() || null,
          availability_note: item.availability_note.trim() || null,
        });
      } else {
        items.push({
          line_type: item.line_type,
          description: item.description.trim(),
          quantity,
          unit_amount_paise: unitAmountPaise,
        });
      }
    }
    const total = quoteTotal(quoteItems);
    if (total === null) {
      setActionError(
        'The itemized total is invalid or exceeds the supported limit. Review each quantity and amount.',
      );
      return;
    }
    const expiryDate = new Date(quoteExpiry);
    const now = Date.now();
    if (
      !quoteExpiry ||
      Number.isNaN(expiryDate.getTime()) ||
      expiryDate.getTime() <= now ||
      expiryDate.getTime() > now + 90 * 24 * 60 * 60 * 1000
    ) {
      setActionError('Choose an expiry between now and 90 days from now.');
      return;
    }
    const trimmedRevisionReason = revisionReason.trim();
    const isRevision = Boolean(currentQuote) || (booking?.quotes.length ?? 0) > 0;
    if (isRevision && trimmedRevisionReason.length < 10) {
      setActionError(
        'Revising a quote requires a reason of at least 10 characters. It is stored with the version history and shown to the customer.',
      );
      return;
    }
    if (isRevision && trimmedRevisionReason.length > 500) {
      setActionError('Keep the revision reason within 500 characters.');
      return;
    }
    const key = quoteIdempotencyKey ?? newIdempotencyKey();
    setQuoteIdempotencyKey(key);
    setBusy(true);
    try {
      const updated = await createTechnicianQuote(
        bookingId,
        {
          items,
          expires_at: expiryDate.toISOString(),
          technician_notes: technicianNotes.trim() || null,
          revision_reason: isRevision ? trimmedRevisionReason : null,
        },
        key,
      );
      setQuoteIdempotencyKey(null);
      setBooking(updated);
      setTechnicianNotes('');
      setRevisionReason('');
      setQuoteExpiry(defaultQuoteExpiry());
      lineKey.current += 1;
      setQuoteItems([newLineDraft(lineKey.current)]);
      setFeedback(
        `PriceLock version ${updated.quotes.find((quote) => quote.is_current)?.version ?? ''} was submitted. The customer must approve this exact version before paid repair work starts.`,
      );
    } catch (error) {
      setActionError(messageForBookingError(error));
    } finally {
      setBusy(false);
    }
  };

  if (loading)
    return (
      <>
        <h1 className="sr-only">Booking details</h1>
        <LoadingNotice label="Loading this assigned booking from the FixNear API…" />
      </>
    );
  if (loadError || !booking) {
    return (
      <div className="grid gap-4">
        <DashboardPageHeader
          eyebrow="Technician · private assignment"
          title="Booking details"
          description="Only the technician currently assigned to this booking can view its customer details."
        />
        <Notice kind="error">{loadError || 'This booking is not assigned to your account.'}</Notice>
        <div className="flex flex-wrap gap-3">
          <Link
            href="/technician/bookings"
            className="inline-flex min-h-11 items-center gap-2 rounded-xl border border-midnight/15 bg-white px-4 text-sm font-semibold text-midnight hover:bg-[#f4f6f8]"
          >
            <ArrowLeft aria-hidden="true" size={15} />
            Assigned bookings
          </Link>
          <button
            type="button"
            onClick={() => setLoadAttempt((attempt) => attempt + 1)}
            className="inline-flex min-h-11 items-center gap-2 rounded-xl border border-midnight/15 bg-white px-4 text-sm font-semibold text-midnight hover:bg-[#f4f6f8]"
          >
            <RefreshCw aria-hidden="true" size={15} />
            Retry
          </button>
        </div>
      </div>
    );
  }
  if (declined) {
    return (
      <div className="grid gap-5">
        <DashboardPageHeader
          eyebrow="Technician · assignment decision"
          title={booking.service_title}
          description={`Booking ${booking.id}`}
        />
        <Notice kind="success">
          {feedback ||
            'You declined the assignment. It is no longer available in your assigned work list.'}
        </Notice>
        <Link
          href="/technician/bookings"
          className="inline-flex min-h-11 w-fit items-center gap-2 rounded-xl bg-midnight px-4 text-sm font-semibold text-white"
        >
          <ArrowLeft aria-hidden="true" size={15} />
          Return to assigned bookings
        </Link>
      </div>
    );
  }

  const currentQuote = booking.quotes.find((quote) => quote.is_current) ?? null;
  const canCreateQuote = quoteEditableStatuses.some((status) => status === booking.status);
  const canManageVisit = [
    'accepted',
    'preparing',
    'inspection_pending',
    'quote_pending',
    'quote_rejected',
    'approved',
    'in_progress',
  ].includes(booking.status);
  const currentVisitStatus = booking.visit?.status ?? null;
  const visitStatusOptions: BookingVisitStatus[] =
    currentVisitStatus === null
      ? ['scheduled']
      : currentVisitStatus === 'scheduled'
        ? ['scheduled', 'en_route', 'cancelled']
        : currentVisitStatus === 'en_route'
          ? ['en_route', 'arrived', 'cancelled']
          : currentVisitStatus === 'arrived'
            ? ['arrived', 'completed']
            : [];

  return (
    <div className="grid gap-5">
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
        eyebrow="Technician · private assignment"
        title={booking.service_title}
        description={`Booking ${booking.id} · Customer ${booking.customer_display_name ?? ''}. Review the customer’s report and record only work that has actually happened.`}
        action={
          <Link
            href="/technician/bookings"
            className="inline-flex min-h-10 items-center gap-2 rounded-xl border border-midnight/15 bg-white px-3 text-sm font-semibold text-midnight hover:bg-[#f4f6f8]"
          >
            <ArrowLeft aria-hidden="true" size={15} />
            Bookings
          </Link>
        }
      />
      {actionError ? <Notice kind="error">{actionError}</Notice> : null}
      {feedback ? <Notice kind="success">{feedback}</Notice> : null}

      <DashboardCard
        title="Assigned work"
        description="Assignment eligibility and state are validated by the API. A preferred time window does not indicate availability."
        icon={ClipboardList}
      >
        <div className="flex flex-wrap items-center gap-3">
          <BookingStatusPill status={booking.status} />
          <span className="text-xs text-muted">
            Customer: {booking.customer_display_name ?? 'Name not provided'}
          </span>
        </div>
        <dl className="mt-5 grid gap-4 border-t border-midnight/8 pt-5 sm:grid-cols-2">
          <div>
            <dt className="text-xs font-semibold uppercase tracking-[0.1em] text-muted">
              Customer preferred window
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
              Current PriceLock total
            </dt>
            <dd className="mt-1 text-sm leading-6 text-midnight/75">
              {currentQuote ? formatRupees(currentQuote.total_paise) : 'No quote issued'}
            </dd>
          </div>
        </dl>
      </DashboardCard>

      {booking.address ? (
        <DashboardCard
          title="Customer issue and service address"
          description="The API discloses exact service location only after the assigned technician accepts the booking, and records each access."
          icon={MapPin}
        >
          <p className="whitespace-pre-wrap break-words text-sm leading-6 text-midnight/75">
            {booking.problem_description}
          </p>
          <address className="mt-4 border-t border-midnight/8 pt-4 text-sm leading-6 not-italic text-midnight/70">
            <span className="font-semibold text-midnight">
              {booking.address.label} · {booking.address.recipient_name}
            </span>
            <br />
            {booking.address.address_line1}
            {booking.address.address_line2 ? `, ${booking.address.address_line2}` : ''}
            <br />
            {booking.address.locality}, {booking.address.city}, {booking.address.state}{' '}
            {booking.address.postal_code}
            <br />
            Personal phone contact is not disclosed. Use booking communication; privacy-preserving
            calling is blocked until a verified provider is available.
          </address>
        </DashboardCard>
      ) : (
        <Notice kind="info">
          The exact service address and coordinates are hidden until you accept this assignment. No
          customer location is exposed to unrelated technicians.
        </Notice>
      )}

      <BookingMedia bookingId={bookingId} canUpload uploader="technician" />
      <a
        className="inline-flex min-h-12 items-center underline"
        href={`/technician/bookings/${bookingId}/communication`}
      >
        Booking communication and contact safety
      </a>
      {canManageVisit ? (
        <BookingLocationSharing
          bookingId={bookingId}
          viewer="technician"
          customerLocation={
            booking.address?.latitude != null && booking.address.longitude != null
              ? { latitude: booking.address.latitude, longitude: booking.address.longitude }
              : null
          }
        />
      ) : null}

      {canManageVisit ? (
        <DashboardCard
          title="Visit status and ETA"
          description="Manual, visit-specific updates only. No background location or live technician movement is collected."
          icon={CalendarDays}
        >
          {booking.visit ? (
            <p className="text-sm leading-6 text-midnight/70">
              Current visit status:{' '}
              <strong className="capitalize">{booking.visit.status.replaceAll('_', ' ')}</strong>
              {booking.visit.eta_at && booking.visit.eta_source && booking.visit.eta_updated_at
                ? ` · ETA ${new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium', timeStyle: 'short', timeZone: localTimezone }).format(new Date(booking.visit.eta_at))} (${localTimezone})`
                : ' · no ETA provided'}
              {booking.visit.eta_at && booking.visit.eta_source && booking.visit.eta_updated_at
                ? ` · ${booking.visit.eta_source === 'admin_manual' ? 'Admin' : 'Technician'} estimate, updated ${new Date(booking.visit.eta_updated_at).toLocaleString()}`
                : ''}
            </p>
          ) : (
            <p className="text-sm leading-6 text-midnight/70">
              No visit status or ETA has been recorded. The customer’s preferred time window is not
              a confirmed visit.
            </p>
          )}
          {visitStatusOptions.length > 0 ? (
            <form
              onSubmit={saveVisit}
              className="mt-4 grid gap-4 border-t border-midnight/8 pt-4 sm:grid-cols-2"
            >
              <label
                htmlFor="visit-status"
                className="grid gap-2 text-xs font-semibold text-midnight/75"
              >
                Visit status
                <select
                  id="visit-status"
                  value={visitStatusDraft}
                  onChange={(event) => {
                    visitKey.current = null;
                    const status = event.currentTarget.value as BookingVisitStatus;
                    setVisitStatusDraft(status);
                    if (status !== 'scheduled' && status !== 'en_route') setVisitEtaDraft('');
                  }}
                  className="min-h-11 rounded-xl border border-midnight/15 bg-white px-3 text-sm font-normal text-midnight outline-none focus:border-midnight/50 focus:ring-2 focus:ring-lime/55"
                >
                  {visitStatusOptions.map((status) => (
                    <option key={status} value={status}>
                      {status.replaceAll('_', ' ')}
                    </option>
                  ))}
                </select>
              </label>
              {visitStatusDraft === 'scheduled' || visitStatusDraft === 'en_route' ? (
                <label
                  htmlFor="visit-eta"
                  className="grid gap-2 text-xs font-semibold text-midnight/75"
                >
                  ETA · optional, your local time
                  <input
                    id="visit-eta"
                    type="datetime-local"
                    value={visitEtaDraft}
                    onChange={(event) => {
                      visitKey.current = null;
                      setVisitEtaDraft(event.currentTarget.value);
                    }}
                    className="min-h-11 rounded-xl border border-midnight/15 bg-white px-3 text-sm font-normal text-midnight outline-none focus:border-midnight/50 focus:ring-2 focus:ring-lime/55"
                  />
                </label>
              ) : null}
              <div className="flex items-center justify-between gap-3 sm:col-span-2">
                <p className="text-xs leading-5 text-muted">
                  Live technician location sharing is unavailable. This form does not start GPS
                  tracking.
                </p>
                <button
                  type="submit"
                  disabled={busy}
                  className="inline-flex min-h-11 shrink-0 items-center justify-center rounded-xl bg-midnight px-4 text-sm font-semibold text-white hover:bg-[#1d2a3f] disabled:cursor-wait disabled:opacity-60"
                >
                  {busy ? 'Saving…' : 'Save visit update'}
                </button>
              </div>
            </form>
          ) : (
            <p className="mt-3 rounded-xl bg-[#f8faf7] p-3 text-xs leading-5 text-muted">
              This visit is {currentVisitStatus}. Further status changes are not allowed.
            </p>
          )}
        </DashboardCard>
      ) : booking.status === 'assigned' ? (
        <Notice kind="info">
          Visit status and ETA updates are available after you accept the assignment. Live location
          sharing is unavailable.
        </Notice>
      ) : null}

      {booking.status === 'assigned' ? (
        <DashboardCard
          title="Respond to assignment"
          description="Accept only if you are eligible and willing to take this request. This is not a confirmation of the customer's preferred window."
          icon={ShieldCheck}
        >
          <label className="grid gap-2 text-sm font-semibold">
            Reason if declining
            <select
              className="ui-field"
              value={assignmentReason}
              disabled={busy}
              onChange={(event) => {
                setAssignmentReason(event.target.value);
                assignmentKey.current = null;
              }}
            >
              <option value="schedule_conflict">Schedule conflict</option>
              <option value="outside_expertise">Outside expertise</option>
              <option value="travel_constraints">Travel constraints</option>
              <option value="equipment">Equipment unavailable</option>
              <option value="other">Other</option>
            </select>
          </label>
          <label
            htmlFor="assignment-note"
            className="grid gap-2 text-sm font-semibold text-midnight"
          >
            Optional note
            <textarea
              id="assignment-note"
              value={assignmentNote}
              maxLength={500}
              onChange={(event) => {
                assignmentKey.current = null;
                assignmentAction.current = null;
                setAssignmentNote(event.currentTarget.value);
              }}
              rows={3}
              className="w-full resize-y rounded-xl border border-midnight/15 bg-white px-3.5 py-3 text-sm font-normal leading-6 text-midnight outline-none focus:border-midnight/50 focus:ring-2 focus:ring-lime/55"
            />
          </label>
          <div className="mt-4 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
            <button
              type="button"
              disabled={busy}
              onClick={() => void respond('decline')}
              className="inline-flex min-h-11 items-center justify-center rounded-xl border border-midnight/15 bg-white px-4 text-sm font-semibold text-midnight disabled:opacity-50"
            >
              Decline assignment
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => void respond('accept')}
              className="inline-flex min-h-11 items-center justify-center rounded-xl bg-midnight px-4 text-sm font-semibold text-white disabled:opacity-50"
            >
              {busy ? 'Recording response…' : 'Accept assignment'}
            </button>
          </div>
        </DashboardCard>
      ) : null}

      {booking.status === 'accepted' ||
      booking.status === 'preparing' ||
      booking.status === 'approved' ||
      booking.status === 'in_progress' ? (
        <DashboardCard
          title="Record service progress"
          description="Each action is permission-checked and written to the booking history. Never mark a step that has not actually occurred."
          icon={ShieldCheck}
        >
          <label htmlFor="progress-note" className="grid gap-2 text-sm font-semibold text-midnight">
            Technician note · optional
            <textarea
              id="progress-note"
              value={transitionNote}
              maxLength={2000}
              onChange={(event) => {
                transitionKeys.current.start_preparation = null;
                transitionKeys.current.start_inspection = null;
                transitionKeys.current.start_work = null;
                setTransitionNote(event.currentTarget.value);
              }}
              rows={2}
              className="w-full resize-y rounded-xl border border-midnight/15 bg-white px-3.5 py-3 text-sm font-normal leading-6 text-midnight outline-none focus:border-midnight/50 focus:ring-2 focus:ring-lime/55"
            />
          </label>
          <div className="mt-4 flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:justify-end">
            {booking.status === 'accepted' ? (
              <button
                type="button"
                disabled={busy}
                onClick={() => void transition('start_preparation')}
                className="inline-flex min-h-11 items-center justify-center rounded-xl bg-midnight px-4 text-sm font-semibold text-white disabled:opacity-50"
              >
                {busy ? 'Saving…' : 'Start preparation'}
              </button>
            ) : null}
            {booking.status === 'accepted' || booking.status === 'preparing' ? (
              <button
                type="button"
                disabled={busy}
                onClick={() => void transition('start_inspection')}
                className="inline-flex min-h-11 items-center justify-center rounded-xl bg-midnight px-4 text-sm font-semibold text-white disabled:opacity-50"
              >
                {busy ? 'Saving…' : 'Start inspection'}
              </button>
            ) : null}
            {booking.status === 'approved' &&
            currentQuote?.status === 'approved' &&
            !currentQuote.is_expired ? (
              <button
                type="button"
                disabled={busy}
                onClick={() => void transition('start_work')}
                className="inline-flex min-h-11 items-center justify-center rounded-xl bg-midnight px-4 text-sm font-semibold text-white disabled:opacity-50"
              >
                {busy ? 'Saving…' : 'Start approved repair work'}
              </button>
            ) : null}
            {booking.status === 'approved' && currentQuote?.status !== 'approved' ? (
              <p className="w-full text-sm leading-6 text-midnight/60">
                Work cannot start until the customer approves the current quote version.
              </p>
            ) : null}
          </div>
        </DashboardCard>
      ) : null}

      {progressRecordableStatuses.includes(
        booking.status as (typeof progressRecordableStatuses)[number],
      ) ? (
        <DashboardCard
          title="Progress updates"
          description="Short manual notes for the customer. No background location or live ETA is recorded here."
          icon={ClipboardList}
        >
          {booking.progress_updates.length > 0 ? (
            <ProgressUpdatesList updates={booking.progress_updates} />
          ) : null}
          <form
            onSubmit={recordProgress}
            className="mt-4 grid gap-4 border-t border-midnight/8 pt-4"
          >
            <label
              htmlFor="technician-progress-note"
              className="grid gap-2 text-sm font-semibold text-midnight"
            >
              Progress note
              <textarea
                id="technician-progress-note"
                required
                minLength={3}
                maxLength={2000}
                value={progressNote}
                onChange={(event) => {
                  progressKey.current = null;
                  setProgressNote(event.currentTarget.value);
                }}
                rows={2}
                className="w-full resize-y rounded-xl border border-midnight/15 bg-white px-3.5 py-3 text-sm font-normal leading-6 text-midnight outline-none focus:border-midnight/50 focus:ring-2 focus:ring-lime/55"
              />
            </label>
            <EvidencePicker
              bookingId={bookingId}
              selected={progressEvidence}
              onChange={(ids) => {
                progressKey.current = null;
                setProgressEvidence(ids);
              }}
              idPrefix="progress"
            />
            <div className="flex justify-end">
              <button
                type="submit"
                disabled={busy}
                className="inline-flex min-h-11 items-center justify-center rounded-xl border border-midnight/15 bg-white px-4 text-sm font-semibold text-midnight disabled:opacity-50"
              >
                {busy ? 'Recording…' : 'Record progress update'}
              </button>
            </div>
          </form>
        </DashboardCard>
      ) : null}

      {booking.status === 'in_progress' ? (
        <DashboardCard
          title="Complete the job"
          description="Submit what you did. The customer must confirm it or report an unresolved issue before the job can be closed out."
          icon={ShieldCheck}
        >
          <label
            htmlFor="completion-note"
            className="grid gap-2 text-sm font-semibold text-midnight"
          >
            Completion note · what was done
            <textarea
              id="completion-note"
              value={completionNote}
              maxLength={2000}
              onChange={(event) => {
                transitionKeys.current.complete = null;
                setCompletionNote(event.currentTarget.value);
              }}
              rows={3}
              className="w-full resize-y rounded-xl border border-midnight/15 bg-white px-3.5 py-3 text-sm font-normal leading-6 text-midnight outline-none focus:border-midnight/50 focus:ring-2 focus:ring-lime/55"
            />
          </label>
          <div className="mt-4">
            <EvidencePicker
              bookingId={bookingId}
              selected={completionEvidence}
              onChange={(ids) => {
                transitionKeys.current.complete = null;
                setCompletionEvidence(ids);
              }}
              idPrefix="completion"
              legend="Completion evidence · optional"
            />
          </div>
          <div className="mt-4 flex justify-end">
            <button
              type="button"
              disabled={busy}
              onClick={() => void transition('complete')}
              className="inline-flex min-h-11 items-center justify-center rounded-xl bg-midnight px-5 text-sm font-semibold text-white disabled:opacity-50"
            >
              {busy ? 'Submitting…' : 'Mark service complete'}
            </button>
          </div>
        </DashboardCard>
      ) : null}

      {booking.completion ? (
        <DashboardCard
          title="Completion status"
          description="What was submitted and how the customer responded to it."
          icon={ShieldCheck}
        >
          <CompletionPanel completion={booking.completion} reviewer="technician" />
        </DashboardCard>
      ) : null}

      <DashboardCard
        title="PriceLock quote versions"
        description="Enter actual inspection, labour, part, fee and tax values only. The backend calculates each line and total and requires fresh customer approval after every revision."
        icon={ShieldCheck}
      >
        {booking.quotes.length ? (
          <div className="grid gap-4">
            {booking.quotes.map((quote) => (
              <PriceLockQuoteCard key={quote.id} quote={quote} />
            ))}
          </div>
        ) : (
          <p className="rounded-xl border border-dashed border-midnight/15 bg-[#f8faf7] p-4 text-sm leading-6 text-midnight/60">
            No quote exists. No standard price is assumed; enter itemized amounts only when you have
            assessed the job.
          </p>
        )}
        {currentQuote?.status === 'approved' ? (
          <div className="mt-4">
            <Notice kind="info">
              This version was approved by the customer. If you revise it before work starts, the
              new version returns to the customer for fresh approval.
            </Notice>
          </div>
        ) : null}
        <p className="mt-4 text-xs leading-5 text-muted">
          This workflow records quotations and approvals only. It does not collect payment,
          authorize a payment method, or issue a refund.
        </p>
      </DashboardCard>

      <PriceLockBreakdownPanel
        bookingId={bookingId}
        viewer="technician"
        refreshKey={booking.updated_at}
      />

      <DashboardCard
        title="Invoices"
        description="Invoices issued by FixNear administrators from the accepted PriceLock quote. Invoice totals always reconcile with the accepted version; corrections happen through recorded credit notes."
        icon={ShieldCheck}
      >
        <BookingInvoiceList invoices={booking.invoices} />
      </DashboardCard>

      {canCreateQuote ? (
        <DashboardCard
          title={
            currentQuote
              ? `Create PriceLock revision · current version ${currentQuote.version}`
              : 'Prepare a PriceLock quote'
          }
          description="Include a separate line for each inspection, labour item, part or quantity, additional fee, and tax. The customer must decide on the submitted version."
          icon={ClipboardList}
        >
          <form onSubmit={issueQuote} noValidate className="grid gap-5">
            <div className="grid gap-3">
              {quoteItems.map((item, index) => (
                <fieldset
                  key={item.key}
                  className="grid gap-3 rounded-xl border border-midnight/10 bg-[#fbfcfa] p-4 sm:grid-cols-2 sm:p-5"
                >
                  <legend className="px-1 text-sm font-semibold text-midnight">
                    Line item {index + 1}
                  </legend>
                  <div className="grid gap-2">
                    <label
                      htmlFor={`quote-type-${item.key}`}
                      className="text-xs font-semibold text-midnight/75"
                    >
                      Type
                    </label>
                    <select
                      id={`quote-type-${item.key}`}
                      value={item.line_type}
                      onChange={(event) => {
                        const lineType = event.currentTarget.value as QuoteLineType;
                        changeQuote((items) =>
                          items.map((line) =>
                            line.key === item.key ? { ...line, line_type: lineType } : line,
                          ),
                        );
                      }}
                      className="min-h-11 rounded-xl border border-midnight/15 bg-white px-3 text-sm text-midnight outline-none focus:border-midnight/50 focus:ring-2 focus:ring-lime/55"
                    >
                      {quoteLineTypes.map((type) => (
                        <option key={type.value} value={type.value}>
                          {type.label}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="grid gap-2">
                    <label
                      htmlFor={`quote-quantity-${item.key}`}
                      className="text-xs font-semibold text-midnight/75"
                    >
                      Quantity
                    </label>
                    <input
                      id={`quote-quantity-${item.key}`}
                      type="number"
                      min={1}
                      max={10000}
                      step={1}
                      value={item.quantity}
                      onChange={(event) => {
                        const quantity = event.currentTarget.value;
                        changeQuote((items) =>
                          items.map((line) =>
                            line.key === item.key ? { ...line, quantity } : line,
                          ),
                        );
                      }}
                      className="min-h-11 rounded-xl border border-midnight/15 bg-white px-3 text-sm text-midnight outline-none focus:border-midnight/50 focus:ring-2 focus:ring-lime/55"
                    />
                  </div>
                  <div className="grid gap-2 sm:col-span-2">
                    <label
                      htmlFor={`quote-description-${item.key}`}
                      className="text-xs font-semibold text-midnight/75"
                    >
                      Description
                    </label>
                    <input
                      id={`quote-description-${item.key}`}
                      required
                      maxLength={240}
                      value={item.description}
                      onChange={(event) => {
                        const description = event.currentTarget.value;
                        changeQuote((items) =>
                          items.map((line) =>
                            line.key === item.key ? { ...line, description } : line,
                          ),
                        );
                      }}
                      placeholder="Describe the inspection, labour, part, or charge"
                      className="min-h-11 rounded-xl border border-midnight/15 bg-white px-3 text-sm text-midnight outline-none placeholder:text-muted focus:border-midnight/50 focus:ring-2 focus:ring-lime/55"
                    />
                  </div>
                  {item.line_type === 'part' ? (
                    <div className="grid gap-3 rounded-xl border border-midnight/10 bg-white p-3 sm:col-span-2 sm:p-4">
                      <p className="text-xs leading-5 text-midnight/65">
                        Parts are sold by you, the servicing technician. FixNear is not the seller,
                        does not stock parts, and never fulfills them. Your disclosure below is
                        shown to the customer on this quote version.
                      </p>
                      <label
                        htmlFor={`quote-warranty-${item.key}`}
                        className="grid gap-1.5 text-xs font-semibold text-midnight/75"
                      >
                        Warranty · optional
                        <input
                          id={`quote-warranty-${item.key}`}
                          maxLength={500}
                          value={item.warranty_note}
                          onChange={(event) => {
                            const warrantyNote = event.currentTarget.value;
                            changeQuote((items) =>
                              items.map((line) =>
                                line.key === item.key
                                  ? { ...line, warranty_note: warrantyNote }
                                  : line,
                              ),
                            );
                          }}
                          placeholder="e.g. 90-day seller warranty on the part itself"
                          className="min-h-11 rounded-xl border border-midnight/15 bg-white px-3 text-sm font-normal text-midnight outline-none placeholder:text-muted focus:border-midnight/50 focus:ring-2 focus:ring-lime/55"
                        />
                      </label>
                      <label
                        htmlFor={`quote-return-${item.key}`}
                        className="grid gap-1.5 text-xs font-semibold text-midnight/75"
                      >
                        Return responsibility · optional
                        <input
                          id={`quote-return-${item.key}`}
                          maxLength={500}
                          value={item.return_note}
                          onChange={(event) => {
                            const returnNote = event.currentTarget.value;
                            changeQuote((items) =>
                              items.map((line) =>
                                line.key === item.key ? { ...line, return_note: returnNote } : line,
                              ),
                            );
                          }}
                          placeholder="e.g. return to the selling technician within 7 days if unopened"
                          className="min-h-11 rounded-xl border border-midnight/15 bg-white px-3 text-sm font-normal text-midnight outline-none placeholder:text-muted focus:border-midnight/50 focus:ring-2 focus:ring-lime/55"
                        />
                      </label>
                      <label
                        htmlFor={`quote-availability-${item.key}`}
                        className="grid gap-1.5 text-xs font-semibold text-midnight/75"
                      >
                        Availability · optional
                        <input
                          id={`quote-availability-${item.key}`}
                          maxLength={500}
                          value={item.availability_note}
                          onChange={(event) => {
                            const availabilityNote = event.currentTarget.value;
                            changeQuote((items) =>
                              items.map((line) =>
                                line.key === item.key
                                  ? { ...line, availability_note: availabilityNote }
                                  : line,
                              ),
                            );
                          }}
                          placeholder="e.g. in stock and ready for same-day fitting"
                          className="min-h-11 rounded-xl border border-midnight/15 bg-white px-3 text-sm font-normal text-midnight outline-none placeholder:text-muted focus:border-midnight/50 focus:ring-2 focus:ring-lime/55"
                        />
                      </label>
                    </div>
                  ) : null}
                  <div className="grid gap-2">
                    <label
                      htmlFor={`quote-amount-${item.key}`}
                      className="text-xs font-semibold text-midnight/75"
                    >
                      Unit amount · INR
                    </label>
                    <input
                      id={`quote-amount-${item.key}`}
                      required
                      inputMode="decimal"
                      maxLength={14}
                      value={item.amount_rupees}
                      onChange={(event) => {
                        const amountRupees = event.currentTarget.value;
                        changeQuote((items) =>
                          items.map((line) =>
                            line.key === item.key ? { ...line, amount_rupees: amountRupees } : line,
                          ),
                        );
                      }}
                      placeholder="e.g. 850.00"
                      className="min-h-11 rounded-xl border border-midnight/15 bg-white px-3 text-sm text-midnight outline-none placeholder:text-muted focus:border-midnight/50 focus:ring-2 focus:ring-lime/55"
                    />
                  </div>
                  <div className="flex items-end justify-between gap-3">
                    <p className="pb-3 text-xs leading-5 text-muted">
                      Line amount:{' '}
                      {parseRupees(item.amount_rupees) !== null &&
                      Number.isInteger(Number(item.quantity)) &&
                      Number(item.quantity) > 0
                        ? formatRupees(parseRupees(item.amount_rupees)! * Number(item.quantity))
                        : '—'}
                    </p>
                    <button
                      type="button"
                      disabled={quoteItems.length <= 1}
                      onClick={() =>
                        changeQuote((items) => items.filter((line) => line.key !== item.key))
                      }
                      className="inline-flex min-h-10 items-center gap-1.5 rounded-lg px-2 text-xs font-semibold text-[#8d3028] hover:bg-[#fff3f1] disabled:cursor-not-allowed disabled:opacity-40"
                    >
                      <Trash2 aria-hidden="true" size={14} />
                      Remove
                    </button>
                  </div>
                </fieldset>
              ))}
              <button
                type="button"
                disabled={quoteItems.length >= 40}
                onClick={() => {
                  lineKey.current += 1;
                  changeQuote((items) => [...items, newLineDraft(lineKey.current)]);
                }}
                className="inline-flex min-h-11 w-fit items-center gap-2 rounded-xl border border-midnight/15 bg-white px-4 text-sm font-semibold text-midnight hover:bg-[#f4f6f8] disabled:opacity-50"
              >
                <Plus aria-hidden="true" size={16} />
                Add line item
              </button>
            </div>

            <div className="grid gap-4 border-t border-midnight/8 pt-5 sm:grid-cols-2">
              <div className="grid gap-2">
                <label htmlFor="quote-expiry" className="text-sm font-semibold text-midnight">
                  Quote expires · your local time ({localTimezone})
                </label>
                <input
                  id="quote-expiry"
                  type="datetime-local"
                  required
                  value={quoteExpiry}
                  onChange={(event) => {
                    setQuoteIdempotencyKey(null);
                    setQuoteExpiry(event.currentTarget.value);
                  }}
                  className="min-h-12 rounded-xl border border-midnight/15 bg-white px-3 text-sm text-midnight outline-none focus:border-midnight/50 focus:ring-2 focus:ring-lime/55"
                />
                <p className="text-xs leading-5 text-muted">
                  Default: 24 hours from now. The expiry is part of this quote version.
                </p>
              </div>
              <div className="grid gap-2">
                <label
                  htmlFor="technician-quote-notes"
                  className="text-sm font-semibold text-midnight"
                >
                  Technician notes · optional
                </label>
                <textarea
                  id="technician-quote-notes"
                  rows={3}
                  maxLength={2000}
                  value={technicianNotes}
                  onChange={(event) => {
                    setQuoteIdempotencyKey(null);
                    setTechnicianNotes(event.currentTarget.value);
                  }}
                  className="w-full resize-y rounded-xl border border-midnight/15 bg-white px-3.5 py-3 text-sm leading-6 text-midnight outline-none focus:border-midnight/50 focus:ring-2 focus:ring-lime/55"
                />
              </div>
            </div>
            {booking.quotes.length > 0 ? (
              <label
                htmlFor="quote-revision-reason"
                className="grid gap-2 text-sm font-semibold text-midnight"
              >
                Reason for this revision · required, at least 10 characters
                <textarea
                  id="quote-revision-reason"
                  required
                  minLength={10}
                  maxLength={500}
                  value={revisionReason}
                  onChange={(event) => {
                    setQuoteIdempotencyKey(null);
                    setRevisionReason(event.currentTarget.value);
                  }}
                  rows={2}
                  placeholder="Explain what changed, e.g. deeper inspection found a sealed-system leak repair"
                  className="w-full resize-y rounded-xl border border-midnight/15 bg-white px-3.5 py-3 text-sm font-normal leading-6 text-midnight outline-none placeholder:text-muted focus:border-midnight/50 focus:ring-2 focus:ring-lime/55"
                />
                <span className="text-xs font-normal leading-5 text-muted">
                  Stored with this quote version and shown to the customer and FixNear admins in the
                  price-change audit history. Accepted versions are never edited; a revision always
                  creates a new version for fresh approval.
                </span>
              </label>
            ) : null}
            <div className="flex flex-col gap-3 rounded-xl bg-[#f8faf7] p-4 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.1em] text-muted">
                  Calculated quote total
                </p>
                <p className="mt-1 text-xl font-semibold tabular-nums text-midnight">
                  {quoteTotal(quoteItems) === null
                    ? 'Complete valid line items'
                    : formatRupees(quoteTotal(quoteItems)!)}
                </p>
              </div>
              <button
                type="submit"
                disabled={busy}
                className="inline-flex min-h-12 items-center justify-center rounded-xl bg-midnight px-5 text-sm font-semibold text-white hover:bg-[#1d2a3f] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-midnight disabled:cursor-wait disabled:opacity-60"
              >
                {busy
                  ? 'Submitting quote…'
                  : currentQuote
                    ? 'Submit revised quote'
                    : 'Submit PriceLock quote'}
              </button>
            </div>
            <p className="text-xs leading-5 text-muted">
              The server recalculates all line totals and stores this as a new version. A quote
              revision requires a fresh customer approval. No payment is taken.
            </p>
          </form>
        </DashboardCard>
      ) : null}

      {booking.status === 'completed' || booking.status === 'cancelled' ? (
        <Notice kind="info">
          This booking is closed. No further work transitions or quote changes are available.
        </Notice>
      ) : null}

      {booking.reschedules.length > 0 ? (
        <DashboardCard
          title="Reschedule history"
          description="Recorded preferred-window changes for this request."
          icon={CalendarDays}
        >
          <RescheduleHistoryList reschedules={booking.reschedules} />
        </DashboardCard>
      ) : null}

      <DashboardCard
        title="Booking activity"
        description="Technician-visible event sequence. Admin-only notes and escalation events are hidden."
        icon={CalendarDays}
      >
        <p className="text-sm text-midnight/65">{liveConnection}</p>
        <TechnicianJobReports
          bookingId={bookingId}
          active={!['assigned', 'completed', 'cancelled'].includes(booking.status)}
        />
        <BookingTimeline events={booking.events} />
      </DashboardCard>
    </div>
  );
}
