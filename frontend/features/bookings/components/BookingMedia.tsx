'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { FileText } from 'lucide-react';
import { DashboardCard } from '@/features/dashboard/components/DashboardCard';
import { apiRequest } from '@/lib/api/client';
import {
  prepareBookingAttachmentUpload,
  prepareTechnicianBookingAttachmentUpload,
} from '@/lib/api/bookings';
import { downloadPrivateFile, uploadPrivateFile } from '@/lib/api/media';

type Attachment = { id: string; original_filename: string; size_bytes: number; status: string };

export function BookingMedia({
  bookingId,
  canUpload = false,
  uploader = 'customer',
}: {
  bookingId: string;
  canUpload?: boolean;
  uploader?: 'customer' | 'technician';
}) {
  const picker = useRef<HTMLInputElement>(null);
  const [items, setItems] = useState<Attachment[]>([]);
  const [available, setAvailable] = useState(false);
  const [loading, setLoading] = useState(true);
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState(0);
  const [notice, setNotice] = useState('');
  const load = useCallback(async () => {
    try {
      const result = await apiRequest<{ items: Attachment[]; upload_available: boolean }>(
        `media/bookings/${encodeURIComponent(bookingId)}/attachments`,
      );
      setItems(result.items);
      setAvailable(result.upload_available);
    } catch {
      setNotice('Attachments could not be loaded. Refresh to retry.');
    } finally {
      setLoading(false);
    }
  }, [bookingId]);
  useEffect(() => {
    void load();
  }, [load]);

  async function upload() {
    if (!file) return;
    setBusy(true);
    setNotice('');
    setProgress(0);
    try {
      const prepare =
        uploader === 'technician'
          ? prepareTechnicianBookingAttachmentUpload
          : prepareBookingAttachmentUpload;
      const intent = await prepare(bookingId, {
        original_filename: file.name,
        content_type: file.type,
        size_bytes: file.size,
      });
      await uploadPrivateFile(intent, file, 'attachments', setProgress);
      setFile(null);
      if (picker.current) picker.current.value = '';
      setNotice('File stored, validated and available.');
      await load();
    } catch (error) {
      setNotice(error instanceof Error ? error.message : 'Upload failed. Retry with a new intent.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <DashboardCard
      title="Private booking attachments"
      description="Problem photos and repair documentation. JPEG, PNG, WebP or PDF, up to 10 MB. Active booking evidence cannot be deleted."
      icon={FileText}
    >
      {loading ? <p role="status">Loading attachments…</p> : null}
      {notice ? (
        <p role="status" className="mb-3 text-sm">
          {notice}
        </p>
      ) : null}
      {canUpload && available ? (
        <div className="mb-4 grid gap-3" aria-busy={busy}>
          <label htmlFor="booking-attachment" className="text-sm font-semibold">
            Choose booking evidence
          </label>
          <input
            ref={picker}
            id="booking-attachment"
            type="file"
            disabled={busy}
            accept="image/jpeg,image/png,image/webp,application/pdf"
            onChange={(event) => {
              const chosen = event.target.files?.[0];
              setFile(null);
              setNotice('');
              if (!chosen) return;
              if (
                !['image/jpeg', 'image/png', 'image/webp', 'application/pdf'].includes(
                  chosen.type,
                ) ||
                chosen.size < 1 ||
                chosen.size > 10 * 1024 * 1024
              ) {
                setNotice('Choose a supported file between 1 byte and 10 MB.');
                event.target.value = '';
                return;
              }
              setFile(chosen);
            }}
            className="min-h-11 w-full text-sm"
          />
          {busy ? (
            <progress
              aria-label="Booking upload progress"
              max={100}
              value={progress}
              className="w-full"
            />
          ) : null}
          <button
            type="button"
            disabled={!file || busy}
            onClick={() => void upload()}
            className="min-h-11 w-fit rounded-xl bg-midnight px-4 text-sm font-semibold text-white disabled:opacity-50"
          >
            {busy
              ? progress < 100
                ? `Uploading ${progress}%`
                : 'Validating…'
              : 'Upload attachment'}
          </button>
        </div>
      ) : canUpload ? (
        <p className="mb-3 text-sm">Private development uploads are not configured.</p>
      ) : null}
      {!loading && !items.length ? (
        <p className="text-sm text-midnight/65">No booking attachments yet.</p>
      ) : null}
      <ul className="grid gap-3">
        {items.map((item) => (
          <li
            key={item.id}
            className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-midnight/10 p-3 text-sm"
          >
            <span className="min-w-0 break-all">
              {item.original_filename} · {item.status.replace(/_/g, ' ')}
            </span>
            <div className="flex flex-wrap gap-2">
              {item.status === 'available' ? (
                <button
                  type="button"
                  disabled={busy}
                  className="min-h-11 rounded-xl border px-3"
                  onClick={() => {
                    setBusy(true);
                    void downloadPrivateFile('attachments', item.id, item.original_filename)
                      .catch(() => setNotice('Download unavailable. Retry.'))
                      .finally(() => setBusy(false));
                  }}
                >
                  Download
                </button>
              ) : null}
              {canUpload ? (
                <button
                  type="button"
                  disabled={busy}
                  className="min-h-11 rounded-xl border px-3"
                  onClick={() => {
                    if (
                      !window.confirm(
                        'Delete this attachment? Active booking evidence will be retained.',
                      )
                    )
                      return;
                    setBusy(true);
                    void apiRequest(`media/attachments/${item.id}`, { method: 'DELETE' })
                      .then(load)
                      .catch(() =>
                        setNotice('File cannot be deleted while retained for an active booking.'),
                      )
                      .finally(() => setBusy(false));
                  }}
                >
                  Delete
                </button>
              ) : null}
            </div>
          </li>
        ))}
      </ul>
    </DashboardCard>
  );
}
