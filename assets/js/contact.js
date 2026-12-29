const form = document.querySelector('.contact-form');
if (form && form.dataset.enabled === 'true') {
  const status = document.getElementById('form-status');
  const error = document.getElementById('form-error');
  const button = form.querySelector('button');
  // Point to an email or phone only when the site lists one.
  const listed = 'contactListed' in form.dataset;
  const messages = {
    INVALID_SUBMISSION: 'Some details could not be accepted. Check the fields and their length before trying again.',
    SPAM_CHECK_FAILED: 'The spam check did not finish. Try again. If it keeps failing, allow scripts from challenges.cloudflare.com in your browser.',
    WRONG_ORIGIN: 'Please open the contact form on this website and try again.',
    PAYLOAD_TOO_LARGE: 'Your message is too long. Shorten it before trying again.',
    RATE_LIMITED: 'Please wait ten minutes before sending another inquiry.',
    INTAKE_DISABLED: 'This website is not accepting inquiries through this form.' + (listed ? ' Use the listed contact details.' : ''),
    DELIVERY_UNCONFIRMED: `Delivery could not be confirmed. Please try again later${listed ? ' or use the listed contact details' : ''}.`,
  };
  // Cloudflare Turnstile, only when the build has a site key. Nothing loads until the form is used.
  const siteKey = form.dataset.turnstileKey;
  let turnstileLoad;
  const loadTurnstile = () => turnstileLoad ??= new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';
    script.onload = () => window.turnstile ? resolve(window.turnstile) : reject();
    script.onerror = reject;
    setTimeout(reject, 15000);
    document.head.append(script);
  }).catch(() => { turnstileLoad = undefined; throw spamFailure(); });
  const spamFailure = () => Object.assign(new Error('Spam check'), {code: 'SPAM_CHECK_FAILED'});
  // A token works once and expires, so every send gets its own.
  const spamToken = async () => {
    const turnstile = await loadTurnstile();
    const box = document.getElementById('spam-check');
    let widget, timer;
    try {
      return await new Promise((resolve, reject) => {
        const fail = () => { reject(spamFailure()); return true; };
        timer = setTimeout(fail, 120000);
        widget = turnstile.render(box, {
          sitekey: siteKey, action: 'contact', appearance: 'interaction-only', retry: 'never', 'response-field': false,
          size: box.clientWidth < 300 ? 'compact' : 'flexible',
          callback: resolve, 'error-callback': fail, 'expired-callback': fail, 'timeout-callback': fail,
          'before-interactive-callback': () => { status.textContent = 'One more step: complete the spam check below.'; },
        });
      });
    } finally {
      clearTimeout(timer);
      if (widget) turnstile.remove(widget);
    }
  };
  if (siteKey) form.addEventListener('focusin', () => loadTurnstile().catch(() => {}), {once: true});
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (button.disabled || !form.reportValidity()) return;
    button.disabled = true;
    error.hidden = true;
    status.textContent = siteKey ? 'Checking for spam before sending…' : 'Sending your inquiry…';
    const controller = new AbortController();
    let timer;
    try {
      const token = siteKey ? await spamToken() : '';
      status.textContent = 'Sending your inquiry…';
      const body = new URLSearchParams(new FormData(form));
      if (token) body.set('cf-turnstile-response', token);
      timer = setTimeout(() => controller.abort(), 15000);
      const response = await fetch(form.action, {
        method: 'POST', headers: {'Content-Type': 'application/x-www-form-urlencoded', Accept: 'application/json'},
        body: body.toString(), signal: controller.signal,
      });
      const result = await response.json().catch(() => null);
      if (!response.ok || result?.ok !== true) {
        const failure = new Error('Not accepted');
        failure.code = result?.code;
        throw failure;
      }
      status.textContent = 'Thank you. Your inquiry has been received.';
      status.focus();
      form.reset();
    } catch (failure) {
      status.textContent = '';
      error.textContent = (messages[failure.code] || 'We could not confirm delivery. Check your connection; if the request timed out, it may already have arrived.') + ' Your message is still here.';
      error.hidden = false;
      error.focus();
    } finally {
      clearTimeout(timer);
      button.disabled = false;
    }
  });
}
