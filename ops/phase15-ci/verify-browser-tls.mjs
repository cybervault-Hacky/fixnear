// Prove Chromium accepts the runner CA but rejects an unrelated self-signed cert.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createServer } from 'node:https';
import { createRequire } from 'node:module';
import { once } from 'node:events';

const requireFrontend = createRequire(new URL('../../frontend/package.json', import.meta.url));
const { chromium } = requireFrontend('@playwright/test');
const root = process.env.PHASE15_CI_TEMP;
if (!root?.startsWith('/tmp/fixnear-phase15-tls-')) throw new Error('No private CI TLS directory');
const server = createServer(
  { key: readFileSync(`${root}/untrusted.key`), cert: readFileSync(`${root}/untrusted.crt`) },
  (_request, response) => response.end('untrusted'),
);
server.listen(3446, '127.0.0.1');
await once(server, 'listening');
let browser;
try {
  browser = await chromium.launch();
  const context = await browser.newContext({ ignoreHTTPSErrors: false });
  const page = await context.newPage();
  const trusted = await page.goto('https://localhost:3443/');
  assert.equal(trusted?.status(), 200, 'The trusted localhost gateway must be browser-accessible');
  await assert.rejects(
    () => page.goto('https://localhost:3446/'),
    /ERR_CERT_AUTHORITY_INVALID|ERR_CERT_INVALID|ERR_CERT_COMMON_NAME_INVALID/,
    'Untrusted certificate must be rejected by Chromium',
  );
  console.log('Chromium accepted trusted TLS and rejected unrelated untrusted TLS.');
} finally {
  await browser?.close();
  server.close();
}
