'use client';

import { useEffect, useRef, useState } from 'react';

type Point = { latitude: number; longitude: number };

/** Private markers only from authorized booking projections. Never a schematic. */
export function BookingPositionMap({
  customer,
  technician,
}: {
  customer?: Point | null;
  technician?: Point | null;
}) {
  const element = useRef<HTMLDivElement>(null);
  const [consent, setConsent] = useState(false);
  const [status, setStatus] = useState('');
  const key = process.env.NEXT_PUBLIC_MAPTILER_KEY ?? '';
  const configured = /^[A-Za-z0-9_-]{1,128}$/.test(key);
  useEffect(() => {
    if (!consent || !configured || !element.current) return;
    let disposed = false;
    let map: import('leaflet').Map | undefined;
    void import('leaflet')
      .then((L) => {
        if (disposed || !element.current) return;
        const points: [number, number][] = [];
        map = L.map(element.current, { scrollWheelZoom: false });
        const tiles = L.tileLayer(
          `https://api.maptiler.com/maps/streets-v2/{z}/{x}/{y}.png?key=${encodeURIComponent(key)}`,
          {
            maxZoom: 18,
            attribution: '&copy; MapTiler &copy; OpenStreetMap contributors',
          },
        );
        tiles.on('tileerror', () => {
          if (!disposed)
            setStatus(
              'Map provider unavailable. Use the authorized address and location text instead.',
            );
        });
        tiles.addTo(map);
        for (const [point, label] of [
          [customer, 'Customer selected location'],
          [technician, 'Latest technician location (not a route)'],
        ] as const) {
          if (!point) continue;
          const position: [number, number] = [point.latitude, point.longitude];
          points.push(position);
          L.circleMarker(position, { radius: 8 }).bindTooltip(label).addTo(map);
        }
        if (points.length)
          map.fitBounds(L.latLngBounds(points), { padding: [25, 25], maxZoom: 15 });
      })
      .catch(() => {
        if (!disposed) setStatus('Map could not load. Address and location text remain available.');
      });
    return () => {
      disposed = true;
      map?.remove();
    };
  }, [consent, configured, key, customer, technician]);
  if (!customer && !technician)
    return (
      <p className="mt-3 text-sm">
        No authorized fresh coordinates to map. No marker or route is estimated.
      </p>
    );
  if (!configured)
    return (
      <p className="mt-3 text-sm">
        Interactive booking map unavailable: MapTiler is not configured. Address and location text
        remain available.
      </p>
    );
  return (
    <div className="mt-3 space-y-3">
      <p className="text-sm">
        Loading this map contacts MapTiler. Its tile requests reveal the viewed area to that
        provider. No map requests run until you choose to load it.
      </p>
      <button
        type="button"
        className="min-h-11 rounded-lg border px-3"
        onClick={() => {
          setConsent(!consent);
          setStatus('');
        }}
      >
        {consent ? 'Close private map' : 'Load private booking map'}
      </button>
      {status && <p role="alert">{status}</p>}
      {consent && (
        <div
          ref={element}
          className="h-72 w-full rounded-xl"
          aria-label="Authorized booking locations map"
          role="region"
        />
      )}
    </div>
  );
}
