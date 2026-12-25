/* Failure-path checks for the contact Pages Function, with no network or Cloudflare account.
   The endpoint is called directly with stub bindings; check_contact.sh covers the real ones. */
import assert from 'node:assert/strict';
import {onRequestPost} from '../functions/api/contact.js';
import {onRequest as middleware} from '../functions/_middleware.js';

const VALID = 'name=Test+Person&email=test%40example.com&project-type=Not+sure+yet&budget=Under+10k&message=Hello';
const post = (env, {json = true, body = VALID, headers = {}} = {}) => onRequestPost({
  request: new Request('https://example.invalid/api/contact', {
    method: 'POST',
    headers: {'content-type': 'application/x-www-form-urlencoded', ...(json ? {accept: 'application/json'} : {}), ...headers},
    body,
  }),
  env,
});

const store = () => {
  const written = [];
  const kv = new Map();
  return {
    written,
    kv,
    get: async key => kv.get(key) || null,
    put: async (key, value, opts) => { written.push([key, value, opts]); kv.set(key, value); }
  };
};
const failing = message => ({put: async () => { throw new Error(message); }});
// Runs fn with fetch replaced, so webhook calls never leave the process.
const withFetch = async (stub, fn) => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = stub;
  try { return await fn(); } finally { globalThis.fetch = originalFetch; }
};
const HOOK = {NOTIFICATION_WEBHOOK: 'https://webhook.invalid/notify'};
// STORE_ONLY: these cases store without a notifier on purpose. 'a store alone does not open intake' covers the default.
const ENABLED = {ENQUIRY_ENABLED: 'true', STORE_ONLY: 'true'};

const cases = [];
const check = (name, fn) => cases.push([name, fn]);

check('a stored enquiry is acknowledged', async () => {
  const ENQUIRY = store();
  const response = await post({...ENABLED, ENQUIRY});
  assert.equal(response.status, 200);
  assert.deepEqual(await response.json(), {ok: true});
  assert.equal(ENQUIRY.written.length, 1);
  assert.match(ENQUIRY.written[0][1], /test@example\.com/);
});

check('a form without a budget question is accepted', async () => {
  const ENQUIRY = store();
  const response = await post({...ENABLED, ENQUIRY}, {body: VALID.replace('&budget=Under+10k', '')});
  assert.equal(response.status, 200);
  assert.equal(ENQUIRY.written.length, 1);
});

check('a page submission is redirected to the receipt only when stored', async () => {
  const response = await post({...ENABLED, ENQUIRY: store()}, {json: false});
  assert.equal(response.status, 303);
  assert.match(response.headers.get('location'), /\/contact\/received\/$/);
});

check('a failed store is an error for the JSON submission', async () => {
  const response = await post({...ENABLED, ENQUIRY: failing('KV unavailable')});
  assert.equal(response.status, 502);
  assert.match((await response.json()).error, /not been received/);
});

check('a failed store is an error for the page submission too', async () => {
  const response = await post({...ENABLED, ENQUIRY: failing('KV unavailable')}, {json: false});
  assert.equal(response.status, 502, 'a no-JavaScript post must not be redirected to the receipt page');
  assert.equal(response.headers.get('location'), null);
});

check('a stored enquiry survives a notification failure', async () => {
  const ENQUIRY = store();
  const response = await withFetch(async () => { throw new Error('network down'); },
    () => post({...ENABLED, ...HOOK, ENQUIRY}));
  assert.equal(response.status, 200);
  assert.equal(ENQUIRY.written.filter(([key]) => key.startsWith('enquiry:')).length, 1);
});

check('notification-only delivery still fails loudly', async () => {
  const response = await withFetch(async () => { throw new Error('network down'); },
    () => post({...ENABLED, ...HOOK}));
  assert.equal(response.status, 502);
});

check('a stored enquiry is also notified', async () => {
  const sent = [];
  await withFetch(async (url, init) => { sent.push(JSON.parse(init.body)); return new Response('ok'); },
    () => post({...ENABLED, ...HOOK, ENQUIRY: store()}));
  assert.equal(sent.length, 1);
  assert.equal(sent[0].enquiry.message, 'Hello');
});

check('an email binding alone does not open intake', async () => {
  // Pages Functions cannot bind send_email; an EMAIL binding is not a delivery path.
  const response = await post({...ENABLED, EMAIL: {send: async () => {}}});
  assert.equal(response.status, 503);
});

check('bindings alone do not open intake', async () => {
  const ENQUIRY = store();
  const response = await post({ENQUIRY});
  assert.equal(response.status, 503);
  assert.equal(ENQUIRY.written.length, 0, 'a deployment that has not enabled intake must store nothing');
});

check('enabled intake without a destination still refuses', async () => {
  assert.equal((await post({...ENABLED})).status, 503);
});

check('the honeypot is accepted and discarded', async () => {
  const ENQUIRY = store();
  const response = await post({...ENABLED, ENQUIRY}, {body: VALID + '&website=spam'});
  assert.equal(response.status, 200);
  assert.equal(ENQUIRY.written.length, 0);
});

check('invalid submissions are rejected before storage', async () => {
  const ENQUIRY = store();
  for (const body of [VALID.replace('message=Hello', 'message='), VALID.replace('test%40example.com', 'not-an-address'),
                      VALID.replace('Test+Person', 'x'.repeat(121))]) {
    assert.equal((await post({...ENABLED, ENQUIRY}, {body})).status, 400, body.slice(0, 40));
  }
  assert.equal(ENQUIRY.written.length, 0);
});

check('stored enquiry sets 90-day expiration TTL', async () => {
  const ENQUIRY = store();
  const response = await post({...ENABLED, ENQUIRY});
  assert.equal(response.status, 200);
  assert.equal(ENQUIRY.written.length, 1);
  const [, , opts] = ENQUIRY.written[0];
  assert.equal(opts?.expirationTtl, 90 * 24 * 60 * 60);
});

check('rate limiting restricts submissions from same IP to 5 per window', async () => {
  const ENQUIRY = store();
  const headers = {'cf-connecting-ip': '203.0.113.42'};
  for (let i = 0; i < 5; i++) {
    const res = await post({...ENABLED, ENQUIRY}, {headers});
    assert.equal(res.status, 200, `request ${i+1} should succeed`);
  }
  const rateLimitedRes = await post({...ENABLED, ENQUIRY}, {headers});
  assert.equal(rateLimitedRes.status, 429);
  assert.match((await rateLimitedRes.json()).error, /Too many enquiries/);
});

check('webhook-only deployment returns 502 when webhook returns HTTP 500', async () => {
  const originalFetch = globalThis.fetch;
  try {
    globalThis.fetch = async () => new Response('Internal Server Error', {status: 500});
    const response = await post({ENQUIRY_ENABLED: 'true', NOTIFICATION_WEBHOOK: 'https://webhook.invalid/notify'});
    assert.equal(response.status, 502);
    assert.match((await response.json()).error, /Delivery could not be confirmed/);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

check('webhook-only deployment returns 200 when webhook succeeds', async () => {
  const originalFetch = globalThis.fetch;
  try {
    globalThis.fetch = async () => new Response('{"ok":true}', {status: 200});
    const response = await post({ENQUIRY_ENABLED: 'true', NOTIFICATION_WEBHOOK: 'https://webhook.invalid/notify'});
    assert.equal(response.status, 200);
    assert.equal((await response.json()).ok, true);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

check('rate limiting restricts burst submissions from same IP beyond window limit', async () => {
  const ENQUIRY = store();
  const headers = {'cf-connecting-ip': '198.51.100.22'};
  const results = [];
  for (let i = 0; i < 7; i++) {
    results.push(await post({...ENABLED, ENQUIRY}, {headers}));
  }
  const statuses = results.map(r => r.status);
  assert.equal(statuses.slice(0, 5).every(s => s === 200), true);
  assert.equal(statuses.slice(5).every(s => s === 429), true);
});

check('a webhook that times out with no store is refused', async () => {
  const response = await withFetch(async () => { throw new DOMException('timed out', 'TimeoutError'); },
    () => post({...ENABLED, ...HOOK}));
  assert.equal(response.status, 502);
});

check('a stored enquiry is still acknowledged when the webhook fails', async () => {
  const originalFetch = globalThis.fetch;
  try {
    globalThis.fetch = async () => new Response('down', {status: 500});
    const ENQUIRY = store();
    const response = await post({...ENABLED, ENQUIRY, NOTIFICATION_WEBHOOK: 'https://webhook.invalid/notify'});
    assert.equal(response.status, 200);
    assert.equal(ENQUIRY.written.filter(([key]) => key.startsWith('enquiry:')).length, 1);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

check('a no-JavaScript error is a readable page, not JSON', async () => {
  const response = await post({...ENABLED, ENQUIRY: store()}, {json: false, body: 'name=A'});
  assert.equal(response.status, 400);
  assert.match(response.headers.get('content-type'), /text\/html/);
  const page = await response.text();
  assert.match(page, /Missing required field/);
  assert.match(page, /href="\/contact\/"/);
});

check('a post from another website is refused', async () => {
  const ENQUIRY = store();
  const response = await post({...ENABLED, ENQUIRY}, {headers: {origin: 'https://elsewhere.invalid'}});
  assert.equal(response.status, 403);
  assert.equal(ENQUIRY.written.length, 0);
  const same = await post({...ENABLED, ENQUIRY}, {headers: {origin: 'https://example.invalid'}});
  assert.equal(same.status, 200);
});

check('rate limiting never stores the raw IP address', async () => {
  const ENQUIRY = store();
  await post({...ENABLED, ENQUIRY}, {headers: {'cf-connecting-ip': '203.0.113.77'}});
  const keys = ENQUIRY.written.map(([key]) => key);
  assert.ok(keys.some(key => /^ratelimit:[0-9a-f]{32}$/.test(key)), keys.join(', '));
  assert.ok(!keys.join(' ').includes('203.0.113.77'));
});

check('a RATE_LIMIT namespace keeps counters out of the enquiry store', async () => {
  const ENQUIRY = store(), RATE_LIMIT = store();
  await post({...ENABLED, ENQUIRY, RATE_LIMIT}, {headers: {'cf-connecting-ip': '203.0.113.78'}});
  assert.ok(ENQUIRY.written.every(([key]) => key.startsWith('enquiry:')));
  assert.equal(RATE_LIMIT.written.length, 1);
});

check('webhook text cannot ping a whole chat channel', async () => {
  const sent = [];
  const body = 'name=%3C%21channel%3E&email=test%40example.com&project-type=A&budget=B&message=%40here+hello';
  await withFetch(async (url, init) => { sent.push(JSON.parse(init.body)); return new Response('ok'); },
    () => post({...ENABLED, ...HOOK, ENQUIRY: store()}, {body}));
  assert.equal(sent.length, 1);
  assert.ok(!sent[0].text.includes('<!channel>'), sent[0].text);
  assert.ok(!sent[0].text.includes('@here'), sent[0].text);
  assert.equal(sent[0].enquiry.name, '<!channel>', 'the structured copy stays exact');
});

check('middleware hides dotfiles but serves /.well-known/', async () => {
  const visit = path => middleware({request: new Request('https://example.invalid' + path),
    next: async () => new Response('served', {status: 200})});
  assert.equal((await visit('/.factory-build.json')).status, 404);
  assert.equal((await visit('/.env')).status, 404);
  assert.equal((await visit('/.well-known/security.txt')).status, 200);
  assert.equal((await visit('/contact/')).status, 200);
});

check('unexpected fields in submission are rejected with 400', async () => {
  const ENQUIRY = store();
  const response = await post({...ENABLED, ENQUIRY}, {body: VALID + '&extra_field=unexpected'});
  assert.equal(response.status, 400);
  assert.match((await response.json()).error, /Unexpected field/);
  assert.equal(ENQUIRY.written.length, 0);
});

check('duplicate fields in submission are rejected with 400', async () => {
  const ENQUIRY = store();
  const response = await post({...ENABLED, ENQUIRY}, {body: VALID + '&name=Second+Name'});
  assert.equal(response.status, 400);
  assert.match((await response.json()).error, /Duplicate field/);
  assert.equal(ENQUIRY.written.length, 0);
});

check('file uploads in submission are rejected with 400', async () => {
  const ENQUIRY = store();
  const form = new FormData();
  form.append('name', new Blob(['file content']), 'test.txt');
  form.append('email', 'test@example.com');
  form.append('project-type', 'Not sure yet');
  form.append('budget', 'Under 10k');
  form.append('message', 'Hello');
  const response = await onRequestPost({
    request: new Request('https://example.invalid/api/contact', {
      method: 'POST',
      headers: {accept: 'application/json'},
      body: form,
    }),
    env: {...ENABLED, ENQUIRY},
  });
  assert.equal(response.status, 400);
  assert.match((await response.json()).error, /File uploads are not accepted/);
  assert.equal(ENQUIRY.written.length, 0);
});

check('unsupported content-type is rejected with 415', async () => {
  const ENQUIRY = store();
  const response = await onRequestPost({
    request: new Request('https://example.invalid/api/contact', {
      method: 'POST',
      headers: {'content-type': 'application/json', accept: 'application/json'},
      body: JSON.stringify({name: 'Test'}),
    }),
    env: {...ENABLED, ENQUIRY},
  });
  assert.equal(response.status, 415);
  assert.match((await response.json()).error, /Unsupported content type/);
});

check('non-POST requests are rejected with 405', async () => {
  const response = await onRequestPost({
    request: new Request('https://example.invalid/api/contact', {
      method: 'GET',
      headers: {accept: 'application/json'},
    }),
    env: {...ENABLED},
  });
  assert.equal(response.status, 405);
  assert.equal(response.headers.get('allow'), 'POST');
});

check('oversize payload is rejected with 413', async () => {
  const ENQUIRY = store();
  const response = await post({...ENABLED, ENQUIRY}, {
    headers: {'content-length': '70000'},
    body: VALID,
  });
  assert.equal(response.status, 413);
  assert.match((await response.json()).error, /Payload too large/);
});

check('oversize payload without a size header is still rejected with 413', async () => {
  const ENQUIRY = store();
  const encode = text => new TextEncoder().encode(text);
  const body = new ReadableStream({start(controller) {
    controller.enqueue(encode(`${VALID}${'x'.repeat(40000)}`));
    controller.enqueue(encode('x'.repeat(40000)));
    controller.close();
  }});
  const response = await onRequestPost({
    request: new Request('https://example.invalid/api/contact', {
      method: 'POST', duplex: 'half', body,
      headers: {'content-type': 'application/x-www-form-urlencoded', accept: 'application/json'},
    }),
    env: {...ENABLED, ENQUIRY},
  });
  assert.equal(response.status, 413);
  assert.equal(ENQUIRY.written.length, 0);
});

check('a multipart submission is still read', async () => {
  const form = new FormData();
  for (const [key, value] of new URLSearchParams(VALID)) form.append(key, value);
  const ENQUIRY = store();
  const response = await onRequestPost({
    request: new Request('https://example.invalid/api/contact', {method: 'POST', body: form, headers: {accept: 'application/json'}}),
    env: {...ENABLED, ENQUIRY},
  });
  assert.equal(response.status, 200);
  assert.equal(ENQUIRY.written.length, 1);
});

check('Function JSON, HTML errors and redirects carry their own security headers', async () => {
  for (const response of [await post({}), await post({}, {json:false}), await post({...ENABLED, ENQUIRY:store()}, {json:false})]) {
    assert.match(response.headers.get('content-security-policy'), /frame-ancestors 'none'/);
    assert.equal(response.headers.get('x-content-type-options'), 'nosniff');
    assert.equal(response.headers.get('cache-control'), 'no-store');
    // Not includeSubDomains: on a client's domain it would break an older http-only subdomain for a year.
    assert.equal(response.headers.get('strict-transport-security'), 'max-age=31536000');
  }
  assert.equal((await (await post({})).json()).code, 'INTAKE_DISABLED');
});

const TURNSTILE = {TURNSTILE_SECRET: 'turnstile-secret'};
const WITH_TOKEN = {body: VALID + '&cf-turnstile-response=token-1'};
const VERIFIED = {success: true, hostname: 'example.invalid', action: 'contact'}; // solved on this site's contact form

check('a verified spam check lets the enquiry through and the token is not stored', async () => {
  const calls = [];
  const ENQUIRY = store();
  const response = await withFetch(async (url, init) => { calls.push([String(url), init]); return Response.json(VERIFIED); },
    () => post({...ENABLED, ...TURNSTILE, ENQUIRY}, {...WITH_TOKEN, headers: {'cf-connecting-ip': '203.0.113.90'}}));
  assert.equal(response.status, 200);
  assert.equal(calls.length, 1);
  assert.equal(calls[0][0], 'https://challenges.cloudflare.com/turnstile/v0/siteverify');
  assert.deepEqual(Object.fromEntries(calls[0][1].body), {secret: 'turnstile-secret', response: 'token-1', remoteip: '203.0.113.90'});
  const stored = ENQUIRY.written.filter(([key]) => key.startsWith('enquiry:'));
  assert.equal(stored.length, 1);
  assert.ok(!stored[0][1].includes('token-1'));
});

check('a refused, broken or unreachable spam check stores nothing', async () => {
  for (const stub of [async () => Response.json({success: false, 'error-codes': ['timeout-or-duplicate']}),
                      async () => new Response('<html>', {status: 500}),
                      async () => { throw new Error('network down'); }]) {
    const ENQUIRY = store();
    const response = await withFetch(stub, () => post({...ENABLED, ...TURNSTILE, ENQUIRY}, WITH_TOKEN));
    assert.equal(response.status, 403);
    assert.equal((await response.json()).code, 'SPAM_CHECK_FAILED');
    assert.equal(ENQUIRY.written.length, 0);
  }
});

check('a token from another website or another form is refused', async () => {
  // Cloudflare says "success" for any page that shows this widget, so where it was solved has to match too.
  for (const claim of [{hostname: 'elsewhere.example'}, {action: 'newsletter'}, {hostname: undefined}, {action: undefined}]) {
    const ENQUIRY = store();
    const response = await withFetch(async () => Response.json({...VERIFIED, ...claim}), () => post({...ENABLED, ...TURNSTILE, ENQUIRY}, WITH_TOKEN));
    assert.equal(response.status, 403, JSON.stringify(claim));
    assert.equal((await response.json()).code, 'SPAM_CHECK_FAILED');
    assert.equal(ENQUIRY.written.length, 0);
  }
});

check("Cloudflare's published test secret still passes: it always answers for example.com, with no action", async () => {
  const answer = async () => Response.json({success: true, hostname: 'example.com'});
  const TEST_SECRET = {TURNSTILE_SECRET: '1x0000000000000000000000000000000AA'};
  assert.equal((await withFetch(answer, () => post({...ENABLED, ...TEST_SECRET, ENQUIRY: store()}, WITH_TOKEN))).status, 200);
});

check('a missing or oversize token is refused without asking Cloudflare', async () => {
  for (const body of [VALID, VALID + '&cf-turnstile-response=' + 'x'.repeat(2049)]) {
    const ENQUIRY = store();
    let asked = 0;
    const response = await withFetch(async () => { asked++; return Response.json({success: true}); },
      () => post({...ENABLED, ...TURNSTILE, ENQUIRY}, {body}));
    assert.equal(response.status, 403);
    assert.equal(asked, 0);
    assert.equal(ENQUIRY.written.length, 0);
  }
});

check('a no-JavaScript visitor is told the spam check needs JavaScript', async () => {
  const response = await post({...ENABLED, ...TURNSTILE, ENQUIRY: store()}, {json: false});
  assert.equal(response.status, 403);
  assert.match(await response.text(), /JavaScript/);
});

check('without a Turnstile secret the form still works, with or without a token', async () => {
  for (const options of [{}, WITH_TOKEN]) {
    let asked = 0;
    const ENQUIRY = store();
    const response = await withFetch(async () => { asked++; return Response.json({success: true}); }, () => post({...ENABLED, ENQUIRY}, options));
    assert.equal(response.status, 200);
    assert.equal(asked, 0);
    assert.equal(ENQUIRY.written.length, 1);
  }
});

const MAIL = {CF_ACCOUNT_ID: 'acct123', CF_EMAIL_TOKEN: 'token-abc', EMAIL_FROM: 'website@forms.example.com', EMAIL_TO: 'owner@example.com'};
const sentMail = (calls, ok = true) => async (url, init) => {
  calls.push({url: String(url), init, body: JSON.parse(init.body)});
  return Response.json({success: ok}, {status: ok ? 200 : 400});
};

check('a stored enquiry is emailed to the owner with the visitor as reply-to', async () => {
  const calls = [];
  const ENQUIRY = store();
  const response = await withFetch(sentMail(calls), () => post({...ENABLED, ...MAIL, ENQUIRY}));
  assert.equal(response.status, 200);
  assert.equal(ENQUIRY.written.filter(([key]) => key.startsWith('enquiry:')).length, 1);
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, 'https://api.cloudflare.com/client/v4/accounts/acct123/email/sending/send');
  assert.equal(calls[0].init.headers.authorization, 'Bearer token-abc');
  const {from, to, reply_to, subject, text} = calls[0].body;
  assert.deepEqual([from, to, reply_to], ['website@forms.example.com', 'owner@example.com', 'test@example.com']);
  assert.match(subject, /Not sure yet/);
  assert.match(text, /Test Person/);
  assert.match(text, /Hello/);
});

check('an email-only deployment is open and confirms delivery', async () => {
  const calls = [];
  const response = await withFetch(sentMail(calls), () => post({...ENABLED, ...MAIL}));
  assert.equal(response.status, 200);
  assert.equal(calls.length, 1);
});

check('an email-only deployment refuses when Cloudflare does not confirm the send', async () => {
  const response = await withFetch(sentMail([], false), () => post({...ENABLED, ...MAIL}));
  assert.equal(response.status, 502);
  assert.match((await response.json()).error, /Delivery could not be confirmed/);
});

check('a stored enquiry is still acknowledged when the email fails', async () => {
  const ENQUIRY = store();
  const response = await withFetch(sentMail([], false), () => post({...ENABLED, ...MAIL, ENQUIRY}));
  assert.equal(response.status, 200);
});

// A Worker (the ./wf package folder) can bind send_email, so it needs no API token.
check('a Worker email binding sends the enquiry without an API token', async () => {
  const sent = [];
  const EMAIL = {send: async message => { sent.push(message); }};
  const response = await post({...ENABLED, EMAIL, EMAIL_FROM: MAIL.EMAIL_FROM, EMAIL_TO: MAIL.EMAIL_TO});
  assert.equal(response.status, 200);
  assert.equal(sent.length, 1);
  assert.equal(sent[0].from, MAIL.EMAIL_FROM);
  assert.equal(sent[0].to, MAIL.EMAIL_TO);
  assert.equal(sent[0].replyTo, 'test@example.com');
  assert.match(sent[0].text, /Hello/);
});
check('a Worker email binding that fails is not confirmed as delivered', async () => {
  const EMAIL = {send: async () => { throw new Error('destination not verified'); }};
  const response = await post({...ENABLED, EMAIL, EMAIL_FROM: MAIL.EMAIL_FROM, EMAIL_TO: MAIL.EMAIL_TO});
  assert.equal(response.status, 502);
});

check('half-configured email does not open intake or send', async () => {
  const calls = [];
  const {EMAIL_TO, ...partial} = MAIL;
  const response = await withFetch(sentMail(calls), () => post({...ENABLED, ...partial}));
  assert.equal(response.status, 503);
  assert.equal(calls.length, 0);
  const stored = await withFetch(sentMail(calls), () => post({...ENABLED, ...partial, ENQUIRY: store()}));
  assert.equal(stored.status, 200);
  assert.equal(calls.length, 0, 'a store with incomplete email settings stores without sending');
});

check('the email subject cannot carry a line break', async () => {
  const calls = [];
  const body = 'name=A&email=test%40example.com&project-type=Redesign%0D%0ABcc%3A+x%40y.z&budget=B&message=Hi';
  await withFetch(sentMail(calls), () => post({...ENABLED, ...MAIL}, {body}));
  assert.equal(calls.length, 1);
  assert.doesNotMatch(calls[0].body.subject, /[\r\n]/);
});

check('webhook and email both run, and either one confirms delivery', async () => {
  const urls = [];
  const response = await withFetch(async url => {
    urls.push(String(url));
    return String(url).includes('webhook') ? new Response('down', {status: 500}) : Response.json({success: true});
  }, () => post({...ENABLED, ...HOOK, ...MAIL}));
  assert.equal(response.status, 200);
  assert.equal(urls.length, 2);
});

check('stored acknowledgement does not wait for background notification', async () => {
  let release;
  const pending=new Promise(resolve=>{release=resolve;});
  const background=[];
  const response=await withFetch(()=>pending,()=>onRequestPost({
    request:new Request('https://example.invalid/api/contact',{method:'POST',headers:{'content-type':'application/x-www-form-urlencoded',accept:'application/json'},body:VALID}),
    env:{...ENABLED,...HOOK,ENQUIRY:store()},waitUntil:promise=>background.push(promise),
  }));
  assert.equal(response.status,200);
  assert.equal(background.length,1);
  release(new Response('ok'));
  await Promise.all(background);
});

const OPEN = {ENQUIRY_ENABLED: 'true'};
const hookAnswers = ok => async () => new Response('x', {status: ok ? 200 : 500});
const intakeHeader = async env => (await onRequestPost({request: new Request('https://example.invalid/api/contact'), env})).headers.get('x-intake');

check('a store alone does not open intake: nobody would be told', async () => {
  const ENQUIRY = store();
  const response = await post({...OPEN, ENQUIRY});
  assert.equal(response.status, 503);
  assert.equal(ENQUIRY.written.length, 0);
  assert.equal((await post({...OPEN, STORE_ONLY: 'true', ENQUIRY})).status, 200, 'STORE_ONLY is the explicit way to store without a notice');
});

check('a GET reports whether intake is open, without submitting anything', async () => {
  assert.equal(await intakeHeader({...OPEN, ...HOOK}), 'open');
  assert.equal(await intakeHeader({...OPEN, NOTIFICATION_WEBHOOK: '   '}), 'closed');
  assert.equal(await intakeHeader({...OPEN, STORE_ONLY: 'true', ENQUIRY: store()}), 'open');
  assert.equal(await intakeHeader({...OPEN, ENQUIRY: store()}), 'closed');
  assert.equal(await intakeHeader({...HOOK, ENQUIRY: store()}), 'closed');
});

check('a failed store falls back to a notification that confirms delivery', async () => {
  const env = {...OPEN, ...HOOK, ENQUIRY: failing('KV write quota reached')};
  assert.equal((await withFetch(hookAnswers(true), () => post(env))).status, 200);
  const refused = await withFetch(hookAnswers(false), () => post(env));
  assert.equal(refused.status, 502);
  assert.match((await refused.json()).error, /not been received/);
});

check('a stored enquiry nobody was told about leaves a marker with no personal data', async () => {
  const ENQUIRY = store();
  assert.equal((await withFetch(hookAnswers(false), () => post({...OPEN, ...HOOK, ENQUIRY}))).status, 200);
  const marker = ENQUIRY.written.find(([key]) => key.startsWith('undelivered:'));
  assert.ok(marker, 'no undelivered marker was written');
  assert.doesNotMatch(marker.join(' '), /test@example|Test Person|Hello/);
  assert.equal(marker[0].slice('undelivered:'.length), ENQUIRY.written.find(([key]) => key.startsWith('enquiry:'))[0].slice('enquiry:'.length));
  const told = store();
  await withFetch(hookAnswers(true), () => post({...OPEN, ...HOOK, ENQUIRY: told}));
  assert.equal(told.written.filter(([key]) => key.startsWith('undelivered:')).length, 0);
});

check('a rejected post costs no storage write', async () => {
  const ENQUIRY = store();
  const headers = {'cf-connecting-ip': '203.0.113.77'};
  assert.equal((await post({...ENABLED, ENQUIRY}, {headers, body: VALID.replace('message=Hello', 'message=')})).status, 400);
  assert.equal((await post({...ENABLED, ENQUIRY, TURNSTILE_SECRET: 'secret'}, {headers})).status, 403);
  assert.equal(ENQUIRY.written.length, 0);
});

check('addresses in one IPv6 /64 share a rate limit', async () => {
  const ENQUIRY = store();
  const from = ip => post({...ENABLED, ENQUIRY}, {headers: {'cf-connecting-ip': ip}});
  for (const host of ['1', '2', '3', '4', 'ffff:1']) assert.equal((await from(`2001:db8:0:1::${host}`)).status, 200);
  assert.equal((await from('2001:0db8:0000:0001:aaaa:bbbb:cccc:dddd')).status, 429);
  assert.equal((await from('2001:db8:0:2::1')).status, 200, 'the next /64 is a different customer');
});

check('the trap field is discarded under its new name', async () => {
  const ENQUIRY = store();
  assert.equal((await post({...ENABLED, ENQUIRY}, {body: VALID + '&leave-empty=spam'})).status, 200);
  assert.equal(ENQUIRY.written.length, 0);
});

let failures = 0;
for (const [name, fn] of cases) {
  try { await fn(); } catch (error) { failures++; console.error(`FAIL: ${name}\n  ${error.message}`); }
}
console.log(failures
  ? `Contact endpoint checks FAILED: ${failures} of ${cases.length}`
  : `Contact endpoint checks passed: ${cases.length} cases, including storage failure, notification failure, webhook errors, unopened intake, and dotfile protection.`);
process.exitCode = failures ? 1 : 0;
