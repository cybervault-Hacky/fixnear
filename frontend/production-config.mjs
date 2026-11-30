import { pathToFileURL } from 'node:url';

import { parseAllowedHosts, parseAuthority } from './host-policy.mjs';

/** Offline release gate. Values are never included in diagnostics. */
export function productionConfigurationErrors(env) {
  const errors = [];
  const require = (condition, code) => {
    if (!condition) errors.push(code);
  };
  const httpsOrigin = (raw) => {
    try {
      const url = new URL(raw);
      return raw === raw.trim() &&
        url.protocol === 'https:' &&
        !url.username &&
        !url.password &&
        !url.search &&
        !url.hash &&
        ['', '/'].includes(url.pathname) &&
        Boolean(parseAuthority(url.host))
        ? url
        : null;
    } catch {
      return null;
    }
  };
  require(env.NODE_ENV === 'production', 'NODE_ENV');
  let hosts = [];
  try {
    hosts = parseAllowedHosts(env.FIXNEAR_ALLOWED_HOSTS, 'production');
  } catch {
    errors.push('FIXNEAR_ALLOWED_HOSTS');
  }
  const frontend = httpsOrigin(env.FRONTEND_URL);
  require(frontend, 'FRONTEND_URL');
  if (frontend)
    require(hosts.some(
      (host) => parseAuthority(host) === frontend.host,
    ), 'FRONTEND_HOST_MEMBERSHIP');
  require(httpsOrigin(env.FIXNEAR_API_BASE_URL), 'FIXNEAR_API_BASE_URL');
  require(httpsOrigin(env.SUPABASE_URL), 'SUPABASE_URL');
  const key = env.SUPABASE_ANON_KEY || '';
  let publicKey = /^sb_publishable_[A-Za-z0-9_-]{20,}$/.test(key);
  if (!publicKey && key.length < 4096) {
    try {
      const parts = key.split('.');
      const payload = JSON.parse(Buffer.from(parts[1] || '', 'base64url').toString('utf8'));
      publicKey =
        parts.length === 3 &&
        payload.role === 'anon' &&
        parts.every((part) => /^[A-Za-z0-9_-]+$/.test(part));
    } catch {
      /* Fixed code below; never log key or provider payload. */
    }
  }
  require(publicKey, 'SUPABASE_ANON_KEY_PUBLIC_ONLY');
  require([undefined, '', 'true', 'false'].includes(
    env.FIXNEAR_TRUST_PROXY_HEADERS,
  ), 'FIXNEAR_TRUST_PROXY_HEADERS');
  for (const name of Object.keys(env)) {
    if (
      name.startsWith('NEXT_PUBLIC_') &&
      /SECRET|PASSWORD|TOKEN|DATABASE|REDIS|SUPABASE|STORAGE/i.test(name)
    ) {
      errors.push('PUBLIC_SECRET_VARIABLE_FORBIDDEN');
    }
  }
  return [...new Set(errors)].sort();
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const errors = productionConfigurationErrors(process.env);
  if (errors.length) {
    console.error(`Unsafe production configuration: ${errors.join(', ')}`);
    process.exitCode = 2;
  } else {
    console.log(
      'Production configuration shape valid; provider, ingress and operational verification still required',
    );
  }
}
