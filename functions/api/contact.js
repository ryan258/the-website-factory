// The contact form's only delivery path: a Cloudflare Pages Function, or part of the Worker ./wf package writes.
// Spam: a hidden trap field and a rate limit always; Cloudflare Turnstile too when the TURNSTILE_SECRET
// secret is set. The page needs the matching site key (turnstileSiteKey in hugo.toml).
// The hidden field a person never fills. 'website' was its old name, which browser autofill could fill;
// a page loaded before that change may still send it.
const TRAP = 'leave-empty';
const LIMITS = {name: 120, email: 254, company: 160, 'project-type': 80, budget: 80, message: 5000};
const OPTIONAL = new Set(['company', 'budget']); // a form can leave the budget question out
const ALLOWED_FIELDS = new Set(['name', 'email', 'company', 'project-type', 'budget', 'message', TRAP, 'website', 'cf-turnstile-response']);
const MAX_BODY_BYTES = 65536;
const MAIL_SETTINGS = ['CF_ACCOUNT_ID', 'CF_EMAIL_TOKEN', 'EMAIL_FROM', 'EMAIL_TO'];
const SECURITY = {'content-security-policy': "default-src 'self'; script-src 'none'; style-src 'none'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'", 'x-content-type-options': 'nosniff', 'x-frame-options': 'DENY', 'referrer-policy': 'strict-origin-when-cross-origin', 'permissions-policy': 'camera=(), microphone=(), geolocation=()', 'strict-transport-security': 'max-age=31536000', 'x-robots-tag': 'noindex, nofollow'};
const CODES = {400: 'INVALID_SUBMISSION', 403: 'WRONG_ORIGIN', 405: 'METHOD_NOT_ALLOWED', 413: 'PAYLOAD_TOO_LARGE', 415: 'UNSUPPORTED_CONTENT_TYPE', 429: 'RATE_LIMITED', 502: 'DELIVERY_UNCONFIRMED', 503: 'INTAKE_DISABLED'};
const reply = (status, body) => new Response(JSON.stringify(body), {status, headers: {...SECURITY, 'content-type': 'application/json', 'cache-control': 'no-store'}});
const escapeHTML = text => String(text).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
// A visitor without JavaScript sees this instead of raw JSON. No inline style or script, so
// each Function response carries its own explicit CSP; static _headers does not apply.
const errorPage = (status, message) => new Response(`<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex"><title>Your enquiry was not sent</title></head>
<body><main><h1>Your enquiry was not sent</h1><p>${escapeHTML(message)}</p>
<p><a href="/contact/">Go back to the contact form</a></p></main></body></html>
`, {status, headers: {...SECURITY, 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store'}});
// Chat tools read webhook text as markup: <!channel> or @here would ping a whole team.
const chatSafe = text => String(text).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/@/g, '@\u200b');
// Rate-limit keys hold a hash, never the raw address. Set RATE_LIMIT_SALT as a secret so the
// hash cannot be reversed by trying every address.
// One IPv6 customer holds a whole /64, so the limit counts the network, not each address in it.
const rateSubject = ip => {
  if (!ip.includes(':') || ip.includes('.')) return ip;
  const [head, tail = ''] = ip.split('::');
  const left = head ? head.split(':') : [], right = tail ? tail.split(':') : [];
  const groups = ip.includes('::') ? [...left, ...Array(Math.max(0, 8 - left.length - right.length)).fill('0'), ...right] : left;
  return groups.slice(0, 4).map(group => group.toLowerCase().replace(/^0+(?=.)/, '')).join(':');
};
const ipKey = async (ip, salt) => {
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(`${salt || 'enquiry-rate-limit'}:${ip}`));
  return [...new Uint8Array(digest)].slice(0, 16).map(b => b.toString(16).padStart(2, '0')).join('');
};

// Fails closed: no verified token, no enquiry. Cloudflare says "success" for any page showing the widget, so the
// token must also come from this website's contact form. Refusals are logged by reason, never with who sent it.
const passedSpamCheck = async (secret, token, ip, host) => {
  if (!token || token.length > 2048) return false;
  try {
    const response = await fetch('https://challenges.cloudflare.com/turnstile/v0/siteverify', {
      method: 'POST', signal: AbortSignal.timeout(10000),
      body: new URLSearchParams({secret, response: token, ...(ip ? {remoteip: ip} : {})}),
    });
    const result = await response.json();
    const passed = response.ok && result?.success === true;
    // Cloudflare's published test secret always answers for example.com, with no action.
    if (passed && (secret.startsWith('1x0000') || (result.hostname === host && result.action === 'contact'))) return true;
    console.warn(passed ? `Turnstile refused an enquiry: solved on ${result.hostname} for "${result.action}", not on ${host} for "contact".`
      : `Turnstile refused an enquiry: ${(result?.['error-codes'] || []).join(', ') || response.status}`);
  } catch { console.warn('Turnstile could not be reached, so an enquiry was refused.'); }
  return false;
};

// Content-Length is only the sender's claim, and a streamed body has none. Count the bytes
// themselves and stop reading past the limit; null means too large.
const readCapped = async request => {
  if (!request.body) return new Blob([]);
  const reader = request.body.getReader();
  const chunks = [];
  let size = 0;
  for (;;) {
    const {done, value} = await reader.read();
    if (done) break;
    size += value.byteLength;
    if (size > MAX_BODY_BYTES) { await reader.cancel(); return null; }
    chunks.push(value);
  }
  return new Blob(chunks);
};

// Whether this deployment takes enquiries, and how the owner hears about one.
const intake = env => {
  const set = name => String(env[name] || '').trim();
  // Email goes out through Cloudflare Email Sending only when all four settings exist;
  // a half-filled set is treated as no email at all.
  // A Worker can bind Email Sending directly (env.EMAIL), which needs only the two addresses.
  const binding = typeof env.EMAIL?.send === 'function' && ['EMAIL_FROM', 'EMAIL_TO'].every(set);
  const mail = binding || MAIL_SETTINGS.every(set);
  // Intake is an explicit per-deployment decision. Inherited bindings alone never open
  // this endpoint: ENQUIRY_ENABLED must be set to "true" for the deployment that owns them.
  const enabled = set('ENQUIRY_ENABLED').toLowerCase() === 'true';
  // A store nobody is told about loses enquiries quietly: they expire after 90 days. So a store
  // alone opens intake only when STORE_ONLY = "true" says the owner reads it (./wf inbox).
  const told = mail || Boolean(set('NOTIFICATION_WEBHOOK'));
  const storeOnly = !!env.ENQUIRY && set('STORE_ONLY').toLowerCase() === 'true';
  return {binding, mail, enabled, open: enabled && (told || storeOnly)};
};
// A GET never submits anything, so scripts/smoke.py reads x-intake here to see whether a live form can deliver.
const notAllowed = env => new Response(JSON.stringify({error: 'Method Not Allowed', code: 'METHOD_NOT_ALLOWED'}), {
  status: 405,
  headers: {...SECURITY, 'allow': 'POST', 'content-type': 'application/json', 'cache-control': 'no-store', 'x-intake': intake(env).open ? 'open' : 'closed'},
});

export async function onRequestPost({request, env, waitUntil}) {
  if (request.method !== 'POST') return notAllowed(env);
  // A form posted without JavaScript expects a page, not JSON.
  const wantsPage = !(request.headers.get('accept') || '').includes('application/json');
  const done = (status, body) => {
    if (status >= 400) body = {code: CODES[status] || 'REQUEST_FAILED', ...body};
    if (!wantsPage) return reply(status, body);
    return status < 400 ? new Response(null, {status: 303, headers: {...SECURITY, 'cache-control': 'no-store', location: new URL('/contact/received/', request.url).href}}) : errorPage(status, body.error);
  };

  const contentType = (request.headers.get('content-type') || '').toLowerCase();
  if (!contentType.includes('application/x-www-form-urlencoded') && !contentType.includes('multipart/form-data')) {
    return done(415, {error: 'Unsupported content type. Expected form submission.'});
  }

  const contentLength = parseInt(request.headers.get('content-length') || '0', 10);
  if (contentLength > MAX_BODY_BYTES) {
    return done(413, {error: 'Payload too large.'});
  }

  const {binding, mail, enabled, open} = intake(env);
  if (!mail && MAIL_SETTINGS.some(name => env[name])) console.warn(`Enquiry email is off: set all of ${MAIL_SETTINGS.join(', ')}.`);
  if (enabled && !open && env.ENQUIRY) console.warn('Enquiries are refused because nobody would be told about one. Set the email settings or NOTIFICATION_WEBHOOK, or STORE_ONLY = "true".');
  if (!open) return done(503, {error: 'This site is not configured to accept enquiries.'});
  // Browsers send Origin with a form POST. One from another website is not our form.
  const origin = request.headers.get('origin');
  if (origin && origin !== new URL(request.url).origin) return done(403, {error: 'Enquiries must be sent from this website.'});
  let form;
  try {
    const body = await readCapped(request);
    if (body === null) return done(413, {error: 'Payload too large.'});
    // The original header carries the multipart boundary, so it is passed through unchanged.
    form = await new Response(body, {headers: {'content-type': request.headers.get('content-type')}}).formData();
  } catch { return done(400, {error: 'Submission could not be read.'}); }

  const seen = new Set();
  for (const [key, value] of form.entries()) {
    if (!ALLOWED_FIELDS.has(key)) {
      return done(400, {error: `Unexpected field: ${key}.`});
    }
    if (seen.has(key)) {
      return done(400, {error: `Duplicate field: ${key}.`});
    }
    seen.add(key);
    if (typeof value !== 'string') {
      return done(400, {error: `File uploads are not accepted for ${key}.`});
    }
  }

  if ([TRAP, 'website'].some(name => String(form.get(name) || '').trim())) return done(200, {ok: true}); // Trap field: accept, discard.

  const ip = request.headers.get('cf-connecting-ip') || '';
  const enquiry = {};
  for (const [field, limit] of Object.entries(LIMITS)) {
    const value = String(form.get(field) || '').trim();
    if (!value && !OPTIONAL.has(field)) return done(400, {error: `Missing required field: ${field}.`});
    if (value.length > limit) return done(400, {error: `${field} exceeds the maximum length of ${limit} characters.`});
    enquiry[field] = value;
  }
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(enquiry.email)) return done(400, {error: 'Enter a valid email address.'});
  const secret = String(env.TURNSTILE_SECRET || '').trim();
  const token = String(form.get('cf-turnstile-response') || '').trim();
  if (secret && !await passedSpamCheck(secret, token, ip, new URL(request.url).hostname)) {
    return done(403, {code: 'SPAM_CHECK_FAILED', error: 'The spam check did not pass, so your enquiry was not sent. The check needs JavaScript. Please try again.'});
  }
  if (token && !secret) console.warn('Turnstile is on the page but TURNSTILE_SECRET is not set, so nothing is checked.');
  // Best-effort IP-based rate limiting via KV (max 5 requests per 10-minute window).
  // Cloudflare KV is an eventually consistent store without distributed atomic increments;
  // this provides practical burst throttling against single-IP abuse rather than a strict mutex.
  // An optional RATE_LIMIT namespace keeps these counters out of the enquiry store.
  // It runs after validation and the spam check, so a rejected post never costs a KV write.
  const limiter = env.RATE_LIMIT || env.ENQUIRY;
  if (ip && limiter && typeof limiter.get === 'function') {
    try {
      const rlKey = `ratelimit:${await ipKey(rateSubject(ip), env.RATE_LIMIT_SALT)}`;
      const current = parseInt(await limiter.get(rlKey) || '0', 10);
      if (current >= 5) {
        return done(429, {error: 'Too many enquiries submitted. Please wait before trying again.'});
      }
      await limiter.put(rlKey, String(current + 1), {expirationTtl: 600});
    } catch {
      // Best-effort rate limiting; do not block users if KV get fails
    }
  }
  enquiry.received = new Date().toISOString();
  // Nothing is acknowledged until the durable copy is written or a notification confirms delivery.
  // 90-day retention prevents indefinitely hoarding personal data in KV.
  const TTL_SECONDS = 90 * 24 * 60 * 60; // 90 days
  const id = `${enquiry.received}:${crypto.randomUUID()}`;
  let stored = false;
  if (env.ENQUIRY) {
    try {
      await env.ENQUIRY.put(`enquiry:${id}`, JSON.stringify(enquiry), {expirationTtl: TTL_SECONDS});
      stored = true;
    } catch { console.warn('An enquiry could not be stored; trying the notifications instead.'); }
  }
  // Notifications (webhook, email): best effort once a copy is stored. With no stored copy, at
  // least one of them must confirm delivery, or the visitor is told it was not received.
  const notifiers = [];
  if (env.NOTIFICATION_WEBHOOK) notifiers.push(async () => {
    const response = await fetch(env.NOTIFICATION_WEBHOOK, {
      method: 'POST', signal: AbortSignal.timeout(10000),
      headers: {'content-type': 'application/json'},
      body: JSON.stringify({text: chatSafe(`New website enquiry from ${enquiry.name} (${enquiry.email}):\n${enquiry.message}`), enquiry}),
    });
    return !!response?.ok;
  });
  // Same send as ryanleej.com's form (Jarvis-Vault method site-email-cloudflare-zoho).
  if (mail) notifiers.push(async () => {
    const line = text => String(text).replace(/[\r\n]+/g, ' ');
    const subject = line(`Website enquiry: ${enquiry['project-type']} from ${enquiry.name}`).slice(0, 200);
    const text = [`Name: ${enquiry.name}`, `Email: ${enquiry.email}`, enquiry.company ? `Company: ${enquiry.company}` : null,
      `Project type: ${enquiry['project-type']}`, enquiry.budget ? `Budget: ${enquiry.budget}` : null, `Received: ${enquiry.received}`,
      '', enquiry.message].filter(part => part !== null).join('\n');
    if (binding) {
      await env.EMAIL.send({from: env.EMAIL_FROM, to: env.EMAIL_TO, replyTo: enquiry.email, subject, text}); // throws when refused
      return true;
    }
    const response = await fetch(`https://api.cloudflare.com/client/v4/accounts/${env.CF_ACCOUNT_ID}/email/sending/send`, {
      method: 'POST', signal: AbortSignal.timeout(10000),
      headers: {authorization: `Bearer ${env.CF_EMAIL_TOKEN}`, 'content-type': 'application/json'},
      body: JSON.stringify({from: env.EMAIL_FROM, to: env.EMAIL_TO, reply_to: enquiry.email, subject, text}),
    });
    return response.ok && (await response.json().catch(() => null))?.success === true;
  });
  const notify = async () => {
    const results = await Promise.all(notifiers.map(send => send().catch(() => false)));
    if (results.includes(false)) console.warn('An enquiry notification failed.');
    const told = results.includes(true);
    // Stored, but nobody was told: leave a marker with no personal data, which ./wf inbox reports.
    if (stored && notifiers.length && !told) await env.ENQUIRY.put(`undelivered:${id}`, '1', {expirationTtl: TTL_SECONDS}).catch(() => {});
    return told;
  };
  if (stored && typeof waitUntil === 'function') {
    // The durable receipt already exists; notification must not delay acknowledgement.
    waitUntil(notify());
  } else if (!await notify() && !stored) {
    return done(502, {error: env.ENQUIRY ? 'Your enquiry could not be stored, so it has not been received. Please try again.' : 'Delivery could not be confirmed.'});
  }
  return done(200, {ok: true});
}

export async function onRequest(context) {
  if (context.request.method === 'POST') {
    return onRequestPost(context);
  }
  return notAllowed(context.env);
}
