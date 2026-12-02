import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';
import { test } from 'node:test';

const asModule = (source) =>
  `data:text/javascript;base64,${Buffer.from(stripTypeScriptTypes(source)).toString('base64')}`;
const client = asModule(readFileSync(new URL('../lib/api/client.ts', import.meta.url), 'utf8'));
const catalog = await import(
  asModule(
    readFileSync(new URL('../lib/api/service-catalog.ts', import.meta.url), 'utf8').replaceAll(
      '@/lib/api/client',
      client,
    ),
  )
);

function responses(t, implementation) {
  const previous = globalThis.fetch;
  globalThis.fetch = implementation;
  t.after(() => {
    globalThis.fetch = previous;
  });
}

test('catalog client retrieves later bounded pages and retains search filters', async (t) => {
  const urls = [];
  responses(t, async (url) => {
    urls.push(url);
    return Response.json(
      url.includes('offset=100')
        ? [{ id: 'last' }]
        : Array.from({ length: 100 }, (_, id) => ({ id })),
    );
  });
  const result = await catalog.listPublicServices({ category: 'repairs', q: 'leaking tap' });
  assert.equal(result.length, 101);
  assert.equal(result[100].id, 'last');
  assert.equal(urls.length, 2);
  assert.ok(urls[1].includes('category=repairs&q=leaking+tap&limit=100&offset=100'));
});

test('a later catalog page failure is an error, never partial success', async (t) => {
  responses(t, async (url) =>
    url.includes('offset=100')
      ? Response.json({ detail: { message: 'Catalog unavailable.' } }, { status: 503 })
      : Response.json(Array.from({ length: 100 }, (_, id) => ({ id }))),
  );
  await assert.rejects(catalog.listPublicServices(), /Catalog unavailable/);
});

test('catalog pagination propagates cancellation', async (t) => {
  const controller = new AbortController();
  responses(t, async (_url, init) => {
    assert.equal(init.signal, controller.signal);
    controller.abort();
    init.signal.throwIfAborted();
  });
  await assert.rejects(catalog.listPublicServices({}, { signal: controller.signal }), {
    name: 'AbortError',
  });
});

test('empty admin catalogs are empty arrays, not fallback records', async (t) => {
  responses(t, async () => Response.json([]));
  assert.deepEqual(await catalog.listAdminServices(), []);
  assert.deepEqual(await catalog.listAdminServiceCategories(), []);
});
