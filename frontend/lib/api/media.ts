'use client';

import { apiRequest, getCsrfToken, jsonRequest } from '@/lib/api/client';

export type MediaKind = 'documents' | 'attachments';
export type UploadIntent = {
  upload_url: string;
  headers: Record<string, string>;
  document_id?: string;
  attachment_id?: string;
};

export async function uploadPrivateFile(
  intent: UploadIntent,
  file: File,
  kind: MediaKind,
  progress: (percent: number) => void,
) {
  const id = intent.document_id ?? intent.attachment_id;
  const expected = `/api/backend/v1/media/${kind}/${id}/content`;
  if (!id || intent.upload_url !== expected) throw new Error('Invalid private upload destination.');
  const csrf = await getCsrfToken();
  const sourceHash = await crypto.subtle.digest('SHA-256', await file.arrayBuffer());
  const checksum = Array.from(new Uint8Array(sourceHash), (byte) =>
    byte.toString(16).padStart(2, '0'),
  ).join('');
  await new Promise<void>((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open('PUT', expected);
    request.timeout = 60_000;
    request.setRequestHeader('Content-Type', 'application/octet-stream');
    request.setRequestHeader('X-CSRF-Token', csrf);
    request.setRequestHeader('X-Upload-Token', intent.headers['X-Upload-Token'] ?? '');
    request.upload.onprogress = (event) => {
      if (event.lengthComputable) progress(Math.round((event.loaded / event.total) * 100));
    };
    request.onload = () => {
      if (request.status >= 200 && request.status < 300) resolve();
      else
        reject(
          new Error('Upload rejected or interrupted. Check the file and retry with a new intent.'),
        );
    };
    request.onerror = request.ontimeout = () =>
      reject(new Error('Upload interrupted. Retry to create a new secure intent.'));
    request.send(file);
  });
  return apiRequest<{ status: 'available' }>(
    `media/${kind}/${id}/confirm`,
    jsonRequest('POST', { checksum_sha256: checksum }),
  );
}

export async function downloadPrivateFile(kind: MediaKind, id: string, filename: string) {
  const grant = await apiRequest<{ download_path: string; token: string }>(
    `media/${kind}/${encodeURIComponent(id)}/download-authorization`,
    { method: 'POST' },
  );
  const expected = `media/${kind}/${id}/content`;
  if (grant.download_path !== expected) throw new Error('Invalid private download destination.');
  const response = await fetch(`/api/backend/v1/${expected}`, {
    credentials: 'same-origin',
    cache: 'no-store',
    headers: { 'X-Download-Token': grant.token },
  });
  if (!response.ok) throw new Error('File is unavailable. Please try again.');
  const url = URL.createObjectURL(await response.blob());
  const anchor = document.createElement('a');
  anchor.href = url;
  const disposition = response.headers.get('content-disposition') ?? '';
  const safeName = /^attachment; filename="([A-Za-z0-9_.-]+)"$/.exec(disposition)?.[1];
  const stem =
    filename
      .replace(/\.[^.]*$/, '')
      .replace(/[^a-zA-Z0-9_-]/g, '-')
      .slice(0, 100) || 'document';
  const extension = response.headers.get('content-type') === 'application/pdf' ? 'pdf' : 'png';
  anchor.download = safeName ?? `${stem}.${extension}`;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
