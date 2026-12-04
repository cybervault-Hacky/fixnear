import assert from 'node:assert/strict';
import { test } from 'node:test';

import { BrowserLocationError, requestBrowserLocation } from '../lib/location/browser-location.ts';

function mockGeolocation(callback) {
  return {
    getCurrentPosition: (...args) => callback(...args),
  };
}

test('browser location resolves a foreground geolocation fix after the caller requests it', async () => {
  let options;
  const location = await requestBrowserLocation(
    mockGeolocation((success, _failure, requestOptions) => {
      options = requestOptions;
      success({
        timestamp: Date.UTC(2026, 11, 2),
        coords: { latitude: 0.123, longitude: 0.456, accuracy: 18 },
      });
    }),
  );

  assert.deepEqual(location, {
    latitude: 0.123,
    longitude: 0.456,
    accuracyMeters: 18,
    capturedAt: new Date(Date.UTC(2026, 11, 2)).toISOString(),
  });
  assert.deepEqual(options, { enableHighAccuracy: true, maximumAge: 0, timeout: 10_000 });
});

test('browser location reports explicit permission denial so the UI can offer manual area selection', async () => {
  await assert.rejects(
    requestBrowserLocation(mockGeolocation((_success, failure) => failure({ code: 1 }))),
    (error) => error instanceof BrowserLocationError && error.code === 'permission_denied',
  );
});

test('browser location reports unavailable hardware/data without inventing coordinates', async () => {
  await assert.rejects(
    requestBrowserLocation(undefined),
    (error) => error instanceof BrowserLocationError && error.code === 'unavailable',
  );
  await assert.rejects(
    requestBrowserLocation(mockGeolocation((_success, failure) => failure({ code: 2 }))),
    (error) => error instanceof BrowserLocationError && error.code === 'position_unavailable',
  );
});

test('foreground location preserves the device capture timestamp for server stale-fix validation', async () => {
  const timestamp = Date.UTC(2026, 11, 2, 9, 30);
  const location = await requestBrowserLocation(
    mockGeolocation((success) =>
      success({
        timestamp,
        coords: { latitude: 18.51, longitude: 73.85, accuracy: 25 },
      }),
    ),
  );
  assert.equal(location.capturedAt, new Date(timestamp).toISOString());
});

for (const timestamp of [undefined, NaN, Infinity, 0, -1, 1e100]) {
  test(`foreground location rejects unusable capture timestamp ${String(timestamp)}`, async () => {
    await assert.rejects(
      requestBrowserLocation({
        getCurrentPosition(success) {
          success({ timestamp, coords: { latitude: 18.5, longitude: 73.8, accuracy: 20 } });
        },
      }),
      (error) => error instanceof BrowserLocationError && error.code === 'position_unavailable',
    );
  });
}
