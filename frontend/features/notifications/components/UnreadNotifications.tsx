'use client';

import Link from 'next/link';
import { useState } from 'react';
import { apiRequest } from '@/lib/api/client';
import { useRealtimeRefresh } from '../useRealtimeRefresh';

/** No invented zero when authorization or the network is unavailable. */
export function UnreadNotifications({ href }: { href: string }) {
  const [count, setCount] = useState<number | null>(null);
  useRealtimeRefresh(async () => {
    try {
      const result = await apiRequest<{ unread_count: number }>('notifications?limit=1');
      setCount(result.unread_count);
    } catch {
      setCount(null);
    }
  });
  return (
    <div className="mb-4 flex justify-end">
      <Link
        href={href}
        className="inline-flex min-h-11 items-center rounded-xl border border-midnight/15 px-3 text-sm font-semibold"
      >
        Notifications · {count === null ? 'Open inbox' : `${count} unread`}
      </Link>
    </div>
  );
}
