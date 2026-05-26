// HTTP Basic Auth on every request. Reads the password from the
// DECK_PASSWORD env var (set via `wrangler pages secret put`).
//
// Stopgap until Cloudflare Access magic-link is configured. Replace this
// middleware with Access by deleting the file and configuring Access in
// the Zero Trust dashboard — nothing else changes.

interface Env {
  DECK_PASSWORD: string;
}

const REALM = 'CFO Playbook Findings — Altus Nova × Blue Yeti';

function unauthorized(): Response {
  return new Response('Authentication required', {
    status: 401,
    headers: {
      'WWW-Authenticate': `Basic realm="${REALM}", charset="UTF-8"`,
      'Content-Type': 'text/plain; charset=utf-8',
      'Cache-Control': 'no-store',
    },
  });
}

export const onRequest: PagesFunction<Env> = async ({ request, env, next }) => {
  if (!env.DECK_PASSWORD) {
    // Fail closed: if no password configured, everyone gets a 503 so we
    // never accidentally ship the deck wide-open.
    return new Response('DECK_PASSWORD not configured.', { status: 503 });
  }

  const header = request.headers.get('Authorization') || '';
  if (!header.toLowerCase().startsWith('basic ')) return unauthorized();

  let decoded: string;
  try {
    decoded = atob(header.slice(6).trim());
  } catch {
    return unauthorized();
  }
  // Accept any username; only the password matters.
  const colon = decoded.indexOf(':');
  const password = colon >= 0 ? decoded.slice(colon + 1) : decoded;
  if (password !== env.DECK_PASSWORD) return unauthorized();

  return next();
};
