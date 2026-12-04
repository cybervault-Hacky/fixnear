'use client';

import { useEffect, useRef, useState } from 'react';

/** Invalidation-only SSE. Records are always reloaded from authorized APIs.
 * Reconnects and fallback polls deliberately refetch instead of trusting a
 * cursor that could miss out-of-order database commits. No token enters a URL.
 */
export function useRealtimeRefresh(
  refresh: (isCurrent: () => boolean) => Promise<unknown>,
  enabled = true,
) {
  const callback = useRef(refresh);
  const [connection, setConnection] = useState('Connecting to live updates…');
  useEffect(() => {
    callback.current = refresh;
  }, [refresh]);
  useEffect(() => {
    if (!enabled) return;
    let active = true;
    let pending = false;
    let source: EventSource | null = null;
    let revision = '';
    let lastFrame = Date.now();
    const reload = async () => {
      if (!active || pending || document.visibilityState === 'hidden') return;
      pending = true;
      try {
        const current = callback.current;
        await current(() => active && callback.current === current);
      } catch {
        /* Page owns its data/error state. */
      } finally {
        pending = false;
      }
    };
    const connect = () => {
      source?.close();
      if (typeof EventSource === 'undefined') {
        setConnection('Live transport unavailable · periodic refresh active');
        return;
      }
      source = new EventSource('/api/backend/v1/notifications/stream');
      source.onopen = () => {
        lastFrame = Date.now();
        if (active) setConnection('Live updates connected');
        void reload();
      };
      source.addEventListener('sync', (event) => {
        lastFrame = Date.now();
        try {
          const data = JSON.parse((event as MessageEvent).data);
          if (typeof data.revision !== 'string' || data.revision === revision) return;
          revision = data.revision;
          void reload();
        } catch {
          /* Malformed frames never become UI content. Fallback still refreshes. */
        }
      });
      source.onerror = () => {
        if (active) setConnection('Reconnecting to live updates · periodic refresh active');
      };
    };
    const resume = () => {
      if (document.visibilityState !== 'hidden') {
        connect();
        void reload();
      } else {
        source?.close();
      }
    };
    connect();
    const timer = window.setInterval(() => {
      void reload();
      if (Date.now() - lastFrame > 20000 && document.visibilityState !== 'hidden') connect();
    }, 15000);
    document.addEventListener('visibilitychange', resume);
    window.addEventListener('online', resume);
    return () => {
      active = false;
      source?.close();
      window.clearInterval(timer);
      document.removeEventListener('visibilitychange', resume);
      window.removeEventListener('online', resume);
    };
  }, [enabled]);
  return connection;
}
