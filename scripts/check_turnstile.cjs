/* The contact form's spam check in a real browser, under the page's real CSP. Cloudflare and the
   endpoint are stand-ins, so nothing leaves this computer; check_contact.sh asks the real ones. */
const {chromium} = require('playwright');
const {spawn, execFileSync} = require('node:child_process');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {ROOT, launchOptions, watchCSP} = require('./qa-paths.cjs');

const FAKE = `let n = 0; window.removed = 0;
window.turnstile = {render: (box, o) => { setTimeout(() => window.failNext ? o['error-callback']() : o.callback('token-' + ++n)); return 'w' + n; },
  remove: () => { window.removed++; }};`;

(async () => {
  const work = fs.mkdtempSync(path.join(os.tmpdir(), 'factory-turnstile-'));
  const port = process.env.PORT || '8791';
  const env = {...process.env, HUGO_PARAMS_FORMENABLED: 'true', HUGO_PARAMS_TURNSTILESITEKEY: '1x00000000000000000000AA'};
  let server, browser;
  try {
    const build = [path.join(ROOT, 'scripts/build.py'), '--destination', path.join(work, 'site')];
    execFileSync('python3', build, {env, stdio: 'pipe'});
    server = spawn('python3', [...build, '--serve', '--port', port], {env, stdio: 'ignore'});
    const base = `http://127.0.0.1:${port}/`;
    for (let i = 0; ; i++) {
      if (await fetch(base).then(r => r.ok, () => false)) break;
      assert.ok(i < 60 && server.exitCode === null, 'the preview server did not start');
      await new Promise(resolve => setTimeout(resolve, 500));
    }
    browser = await chromium.launch(launchOptions());
    const page = await browser.newPage();
    const csp = [], posts = [], replies = [];
    let loads = 0, blocked = false;
    watchCSP(page, csp);
    await page.route('https://challenges.cloudflare.com/**', route => {
      loads++;
      return blocked ? route.abort() : route.fulfill({contentType: 'text/javascript', body: FAKE});
    });
    await page.route('**/api/contact', route => {
      posts.push(new URLSearchParams(route.request().postData()));
      const [status, body] = replies.shift();
      return route.fulfill({status, json: body});
    });
    const fill = async () => {
      await page.fill('#name', 'Test Person');
      await page.fill('#email', 'test@example.com');
      await page.selectOption('#project-type', 'Not sure yet');
      await page.selectOption('#budget', 'Not sure yet');
      await page.fill('#message', 'Hello');
    };
    const send = () => page.click('.contact-form button[type=submit]');
    const refused = () => page.locator('#form-error').filter({hasText: 'Your message is still here.'}).waitFor();

    await page.goto(base + 'contact/');
    assert.equal(loads, 0, 'nothing loads from Cloudflare until the form is used');
    await fill();
    replies.push([403, {code: 'SPAM_CHECK_FAILED'}], [200, {ok: true}]);
    await send();
    await refused();
    assert.match(await page.textContent('#form-error'), /spam check did not finish/);
    assert.equal(await page.inputValue('#message'), 'Hello');
    await send();
    await page.locator('#form-status').filter({hasText: 'has been received'}).waitFor();
    assert.deepEqual(posts.map(p => p.getAll('cf-turnstile-response')), [['token-1'], ['token-2']], 'every send has its own token');
    assert.equal(await page.evaluate(() => window.removed), 2);
    assert.equal(loads, 1);

    await fill();
    await page.evaluate(() => { window.failNext = true; });
    await send();
    await refused();
    assert.equal(posts.length, 2, 'a failed check sends nothing');

    blocked = true;
    await page.reload();
    await fill();
    await send();
    await refused();
    assert.equal(posts.length, 2, 'a blocked check sends nothing');
    assert.equal(await page.isDisabled('.contact-form button[type=submit]'), false, 'the visitor can try again');

    // A refused message points to an email or phone only when data/site.yaml lists one.
    const listed = /^(email|phone): *"[^"]+"/m.test(fs.readFileSync(path.join(ROOT, 'data/site.yaml'), 'utf8'));
    blocked = false;
    await page.reload();
    for (const [status, code] of [[503, 'INTAKE_DISABLED'], [502, 'DELIVERY_UNCONFIRMED']]) {
      await fill();
      replies.push([status, {code}]);
      await send();
      await refused();
      assert.equal(/listed contact details/.test(await page.textContent('#form-error')), listed, code);
    }
    assert.deepEqual(csp, []);
    console.log('Spam check passed: loads on first use, one token per send, and failures keep the message.');
  } finally {
    await browser?.close();
    server?.kill();
    fs.rmSync(work, {recursive: true, force: true});
  }
})().catch(error => { console.error(error); process.exit(1); });
