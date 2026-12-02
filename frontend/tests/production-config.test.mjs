import assert from 'node:assert/strict';
import { test } from 'node:test';

import { productionConfigurationErrors } from '../production-config.mjs';

// Synthetic .invalid inputs exercise shape validation only; never provider credentials.
const valid = {
  NODE_ENV: 'production',
  FIXNEAR_ALLOWED_HOSTS: 'app.example.invalid',
  FRONTEND_URL: 'https://app.example.invalid',
  FIXNEAR_API_BASE_URL: 'https://api.example.invalid',
  SUPABASE_URL: 'https://project.example.invalid',
  SUPABASE_ANON_KEY: 'sb_publishable_unit_test_only_not_real_provider_key',
};

test('production shape gate is deterministic and does not certify connectivity', () => {
  assert.deepEqual(productionConfigurationErrors(valid), []);
  assert.deepEqual(
    productionConfigurationErrors({}),
    [...productionConfigurationErrors({})].sort(),
  );
});

for (const [field, value, code] of [
  ['NODE_ENV', 'staging', 'NODE_ENV'],
  ['FRONTEND_URL', 'http://app.example.invalid', 'FRONTEND_URL'],
  ['FRONTEND_URL', 'https://other.example.invalid', 'FRONTEND_HOST_MEMBERSHIP'],
  [
    'FIXNEAR_API_BASE_URL',
    'https://private-marker:password@example.invalid',
    'FIXNEAR_API_BASE_URL',
  ],
  ['FIXNEAR_ALLOWED_HOSTS', '*', 'FIXNEAR_ALLOWED_HOSTS'],
  ['SUPABASE_URL', 'https://example.invalid/path', 'SUPABASE_URL'],
  ['SUPABASE_ANON_KEY', 'sb_secret_private-marker', 'SUPABASE_ANON_KEY_PUBLIC_ONLY'],
  ['FIXNEAR_TRUST_PROXY_HEADERS', 'yes', 'FIXNEAR_TRUST_PROXY_HEADERS'],
  ['NEXT_PUBLIC_DATABASE_URL', 'private-marker', 'PUBLIC_SECRET_VARIABLE_FORBIDDEN'],
]) {
  test(`production shape gate rejects ${field} without echoing input`, () => {
    const errors = productionConfigurationErrors({ ...valid, [field]: value });
    assert.ok(errors.includes(code));
    assert.ok(!JSON.stringify(errors).includes('private-marker'));
  });
}

test('legacy Supabase JWT must be an anon key, not a service role', () => {
  const jwt = (role) =>
    `eyJhbGciOiJIUzI1NiJ9.${Buffer.from(JSON.stringify({ role })).toString('base64url')}.test_signature`;
  assert.deepEqual(productionConfigurationErrors({ ...valid, SUPABASE_ANON_KEY: jwt('anon') }), []);
  assert.ok(
    productionConfigurationErrors({ ...valid, SUPABASE_ANON_KEY: jwt('service_role') }).includes(
      'SUPABASE_ANON_KEY_PUBLIC_ONLY',
    ),
  );
});

for (const value of [undefined, '', '   ']) {
  test(`production gate reports missing hosts (${String(value).length} characters) without throwing`, () => {
    const errors = productionConfigurationErrors({ ...valid, FIXNEAR_ALLOWED_HOSTS: value });
    assert.ok(errors.includes('FIXNEAR_ALLOWED_HOSTS'));
    assert.ok(errors.includes('FRONTEND_HOST_MEMBERSHIP'));
  });
}

test('production gate rejects legacy service-role JWT configuration without exposing it', () => {
  // A synthetic shape-only key, not a provider response, credential or accepted JWT.
  const privateMarker = 'private-marker-never-print';
  const value = `${Buffer.from('{}').toString('base64url')}.${Buffer.from(JSON.stringify({ role: 'service_role', marker: privateMarker })).toString('base64url')}.synthetic`;
  const errors = productionConfigurationErrors({ ...valid, SUPABASE_ANON_KEY: value });
  assert.ok(errors.includes('SUPABASE_ANON_KEY_PUBLIC_ONLY'));
  assert.equal(JSON.stringify(errors).includes(privateMarker), false);
  assert.equal(JSON.stringify(errors).includes(value), false);
});
