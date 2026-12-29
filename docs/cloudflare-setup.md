# Putting a site on Cloudflare, step by step

This is the part nobody else can do for you, because it needs your Cloudflare login.
Everything here happens in one Cloudflare account, so there is only one place to look later.

Do the steps in order. Each one says what to type, what you should see, and what it
means if you see something else. If a step looks wrong, stop there rather than
carrying on — a wrong step early makes the later ones confusing.

Written for the domain **258webco.com**. If you use a different domain, swap the name.

---

## Before you start

Open a terminal in the project folder:

```sh
cd ~/Projects/the-website-factory
```

Every command below is run from there.

---

## Step 1 — Let Claude talk to Cloudflare

This step is optional. It only applies if the Cloudflare MCP server is in your own
Claude Code config (it is not in this project's `.mcp.json`). If it is, log it in. In
Claude Code, type:

```
/mcp
```

Pick **cloudflare** from the list and choose to authenticate. A browser window opens,
Cloudflare asks if you want to allow access, and you say yes.

**You should see:** `cloudflare … ✔ Connected` when you run `/mcp` again.

From then on Claude can look things up in your account — which domains you have,
whether a deploy worked, what the DNS records are. It is a helper, not a replacement
for the steps below; the commands are still the reliable path.

---

## Step 2 — Log the deploy tool in

```sh
npx wrangler login
```

A browser window opens and asks you to allow Wrangler. Say yes.

**You should see:** `Successfully logged in.`

Check it picked the right account:

```sh
npx wrangler whoami
```

**You should see:** your email address and your account name.

---

## Step 3 — Make the website project

This creates an empty project in Cloudflare that the site will live in.

```sh
npx wrangler pages project create 258webco --production-branch main
```

**You should see:** a confirmation and a web address ending in `.pages.dev`. Write that
address down — it is your private preview link, and it keeps working forever, even
after the real domain is attached.

If it says the name is taken, pick another one (`258webco-site`) and use that name
everywhere below instead.

---

## Step 4 — Make the box that enquiries get stored in

When someone fills in the contact form, the message is saved here first. This is the
safety net: even if a notification fails, the message is not lost.

```sh
npx wrangler kv namespace create ENQUIRY
```

**You should see:** a short block of text containing an `id = "..."` with a long
string of letters and numbers.

Now open `wrangler.toml` in this project.

In **this master project**, the block is already filled in with the 258webco namespace
id, so there is nothing to uncomment. Check the `id` matches the one you were just given
(or skip this step if you did not create a new namespace).

In a **new client copy** made with `scripts/new_site.py`, find these three lines:

```toml
# [[kv_namespaces]]
# binding = "ENQUIRY"
# id = "<paste the id wrangler prints>"
```

Delete the `#` and the space at the start of each one, and replace
`<paste the id wrangler prints>` with the id you were just given. It should end up
looking like this, with your own id:

```toml
[[kv_namespaces]]
binding = "ENQUIRY"
id = "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4"
```

### Turn intake on for this deployment

A namespace is somewhere to put enquiries; it is not permission to accept them. The
endpoint also requires an explicit variable, so that a copy of this project — which
starts without it — can never write into the namespace above:

```toml
[vars]
ENQUIRY_ENABLED = "true"
```

In `wrangler.toml`, this stays `"false"` in source control. Without `"true"` every submission is refused with a 503 and nothing is stored — safe, but silent to you.

**Someone must be told.** The endpoint also refuses every message until it can tell you about one: the four email settings (step 5b) or a `NOTIFICATION_WEBHOOK` secret. A store nobody reads loses messages after 90 days. To store with no notice on purpose, add `STORE_ONLY = "true"` under `[vars]` and read them with `./wf inbox`.

**The form and the endpoint must be switched on together.** The page's form (`HUGO_PARAMS_FORMENABLED`) and the endpoint (`ENQUIRY_ENABLED`) are two settings. If the form is on but the endpoint is off, every visitor gets an error.

- **From GitHub (recommended):** run the deploy workflow with **Accept enquiries** ticked. It sets both in its own copy of the project and checks they agree before publishing. Nothing is committed.
- **From your own machine:** change `ENQUIRY_ENABLED` to `"true"`, build with `HUGO_PARAMS_FORMENABLED=true` (step 7), deploy (step 8), then change it back to `"false"` before you commit.

**The dashboard cannot turn this on.** When a Pages project has a `wrangler.toml`, Cloudflare treats that file as the only source of its variables and bindings. A value typed into **Settings → Variables and Secrets** does not override it. Whatever `wrangler.toml` says at deploy time is what the live site uses. Secrets, such as `NOTIFICATION_WEBHOOK`, are the exception: add them with `npx wrangler pages secret put NOTIFICATION_WEBHOOK --project-name 258webco`. Also set `RATE_LIMIT_SALT` the same way, to any long random string: the rate limiter stores a hash of each visitor's IP address, and without a secret salt that hash can be reversed by trying every address.

After deploying, check the live endpoint answers: a form submission should return a success page, not "could not confirm delivery". A 503 means intake is still off.

---

## Step 5 — Set up mail on the domain

This forwards mail sent to your domain into your own inbox, using Cloudflare Email Routing.
Do these in order.

258webco.com's mail records already point at Cloudflare (checked 2026-12-28), so step 3 is done
there. The forwarding rules were not checked; step 5 proves them.

> **Where Email Routing lives:** Cloudflare's docs (checked 2026-10-14) put it under
> **Compute → Email Service → Email Routing**. Pick the domain, then use the **Routing Rules** and
> **Destination Addresses** tabs. Menus move, so if you do not see it, search the dashboard for
> "Email Routing". An older layout put it under the domain's **DNS → Records → Email Routing**
> sub-tab; the steps are the same. Not yet confirmed against this account's dashboard.

1. **Destination Addresses** → add your destination email (e.g. `you@example.com`). Open your inbox and click Cloudflare's
   verification link. Rules stay off until you do.
2. Open **Routing Rules** for **258webco.com**.
3. Enable Email Routing and accept the DNS records it offers. This replaces the domain's old mail (MX) records.
4. Add a rule: `ryan@258webco.com` → your destination inbox. Add a **catch-all** → your destination inbox too,
   so nothing else bounces.
5. Send a message to `ryan@258webco.com` from another account and confirm it arrives.

Email Routing forwards all incoming mail sent to `ryan@258webco.com` (and the catch-all) directly to your Gmail.

*(Note: this is mail sent to your domain. The contact form does not use it. Enquiries are stored in the `ENQUIRY` KV namespace for 90 days (`expirationTtl: 7776000`). To get each one by email, follow step 5b.)*

## Step 5b — Email each enquiry to your inbox

Optional, and proven on ryanleej.com (2026-12-01). The function sends through Cloudflare Email
Sending's REST API, from a `forms.` subdomain so form mail cannot hurt the domain's own inbox.
The full method, with DNS records, is in the Jarvis-Vault note `Methods/site-email-cloudflare-zoho.md`.

1. In the dashboard, **Email Service → Email Sending**: add the sending subdomain
   (`forms.258webco.com`) and accept the records Cloudflare creates. Do not touch the main domain's MX.
2. Verify the inbox that should receive enquiries as a destination address.
3. Make an API token: **Start from scratch → Account policy**, only **Email Sending: Edit**,
   no expiry. A real token is about 53 characters; a short value is a placeholder and the
   email silently stops (that is what broke ryanleej.com's form at first).
4. Set the four settings on the Pages project. All four, or email stays off:
   ```sh
   npx wrangler pages secret put CF_EMAIL_TOKEN --project-name 258webco
   npx wrangler pages secret put CF_ACCOUNT_ID --project-name 258webco
   npx wrangler pages secret put EMAIL_FROM --project-name 258webco    # website@forms.258webco.com
   npx wrangler pages secret put EMAIL_TO --project-name 258webco      # your verified inbox
   ```
5. Redeploy, send a test inquiry, and confirm the email arrives (subject `Website inquiry: ...`) with **Reply** going to the visitor. If it does not appear in your inbox, check Spam and add a filter for `website@forms.258webco.com`.

The email is best-effort once the KV copy is stored: if it fails, the visitor is still told the
enquiry arrived, and it is in KV. Without KV, the email (or webhook) must succeed or the visitor sees
an error. Sending to a verified address is free on every plan; sending to anyone else needs
the Workers Paid plan (checked 2026-12-22).

## Step 5c — Turn on the spam check (Turnstile)

Optional and free. Cloudflare Turnstile checks that a visitor is not a bot before the form sends.
Most people see nothing; a few get one box to tick. It is off until both keys below are in place.

1. In the Cloudflare dashboard, open **Turnstile** → **Add widget**. Name it `258webco contact form`,
   leave the region on **Rest of World** (it cannot be changed later), add only the hostname
   `258webco.com`, and pick **Managed**. Make a separate widget for each site.
   The form accepts only a check solved on the same address as the form, and on the contact form itself.
2. Save the **secret key** as a Pages secret. Paste it when asked; it never goes in a file:
   ```sh
   npx wrangler pages secret put TURNSTILE_SECRET --project-name 258webco
   ```
3. Put the **site key** in `hugo.toml` as `turnstileSiteKey`. It is public, so committing it is fine.
4. Deploy, then send a real test enquiry from the live contact page and confirm it arrives. Use the real
   domain: the form refuses messages sent from the `pages.dev` address.

For 258webco.com, steps 1 to 3 were done on 2026-12-28. Step 4 is left.

**Keep the order: secret first, then site key and deploy.** With the secret set but no site key in the
build, every enquiry is refused. To turn the check off, delete the secret, empty the site key, and deploy.

The form then needs JavaScript, and the privacy page must say that Turnstile is used. The build lets
only the contact page load it; every other page keeps the strict policy. The key is ignored when
`formAction` sends the form to an outside service.

### Security & Privacy Protections

- **Rate Limiting:** `functions/api/contact.js` counts submissions per visitor in KV under `ratelimit:<hash>`, a SHA-256 hash of the IP address (never the raw address), and returns HTTP 429 after 5 enquiries within 10 minutes. Add a `RATE_LIMIT_SALT` secret so the hash cannot be reversed by trying every address. KV is eventually consistent, so this is a best-effort limit: a fast burst can exceed it. Counters share the `ENQUIRY` namespace unless you bind a separate `RATE_LIMIT` KV namespace, so list enquiries with `--prefix enquiry:` (as `scripts/enquiries.py` does).
- **Payload Size Cap:** `functions/api/contact.js` enforces a 64 KB limit counting streamed body bytes directly (protecting against oversized chunked requests without Content-Length), parsed via web-standard `Blob` chunks into `FormData`.
- **Cross-site Posts:** a POST whose `Origin` header names another website is refused with HTTP 403.
- **No-JavaScript Errors:** visitors without JavaScript get a small HTML error page with a link back to the form, not raw JSON.
- **Data Retention TTL:** Enquiries are stored with a 90-day expiration TTL in KV to avoid hoarding personal information indefinitely.
- **Privacy Notice:** `/privacy/` tells visitors what the form stores, for how long, and how to ask for deletion. Keep it in step with any change to the form or these settings.
- **Alerts:** the four email settings (step 5b) email each enquiry to the owner, with the visitor as Reply-To; a `NOTIFICATION_WEBHOOK` secret posts it to a chat or automation service. Either one that answers with an error or takes more than 10 seconds counts as a failed delivery. With neither, nobody is alerted: someone must check the KV store on a schedule.
- **Internal Artifact & Dotfile Protection:** `functions/_middleware.js` intercepts and returns HTTP 404 for `/.factory-build.json` and hidden dotfiles (the public `/.well-known/` folder stays reachable), backed by `static/_headers` with `X-Robots-Tag: noindex, nofollow, noarchive` and `Cache-Control: no-store`.
- **Functions only where needed:** `static/_routes.json` runs Functions only for `/api/*` and top-level dotfiles (not `/.well-known/`). Pages, styles, images and fonts are served without a Function call, so they cost no Functions quota and a busy day cannot use up the free daily allowance. The preview workflow's smoke check proves the dotfiles still answer 404 after each preview upload; the production workflow checks the same after release. If you add a Function at a new path, add that path to `include`.

---

## Step 6 — Check it still works before anyone can see it

```sh
sh scripts/check_contact.sh
```

This builds the site, runs the contact form on your own machine, and sends fake
enquiries through it — a good one, a spam one, several broken ones, and one with the
settings missing.

**You should see:** `Contact endpoint checks passed: ...`

If you see `FAIL:` instead, stop and fix that before deploying. Nothing has gone live
at this point, so there is no rush and nothing is broken in public.

---

## Step 7 — Build the real site

The recommended way to publish is the GitHub workflow (see **Deploying from GitHub**
below). It does steps 7 and 8 for you. Use these two steps only to deploy from your own
machine.

Up to now every build has been a private draft: the contact form is switched off, and
every page tells search engines to ignore it. The public build is refused until the content
review is current: read `./wf review`, then `./wf approve --by YOUR_NAME`. This command turns both of those off and
builds the public version. Before running it with the form on, set
`ENQUIRY_ENABLED = "true"` in `wrangler.toml` (step 4), or the live form refuses every
message. Set it back to `"false"` after deploying.

```sh
rm -rf public
HUGO_PARAMS_FORMENABLED=true HUGO_PARAMS_NOINDEX=false \
  python3 scripts/build.py --base-url https://258webco.com/
```

**You should see:** `Build and generated-output checks passed: public`

**Only run this when you actually want the site to be public and findable on Google.**
For a private preview, leave both settings off and just run `python3 scripts/build.py`.

---

## Step 8 — Send it to Cloudflare

```sh
npx wrangler pages deploy public --project-name 258webco
```

**You should see:** an upload progress list, then `Deployment complete!` and a
`.pages.dev` address (e.g. `https://258webco.pages.dev`).

Open that address in a browser. The site should be there. Go to the contact page and
send yourself a real test inquiry (once Turnstile is set up in step 5c, send the test from
your real domain in step 9 instead, because the form refuses `pages.dev`). Then check it arrived:

```sh
npx wrangler kv key list --binding ENQUIRY --remote --prefix enquiry:
```

The `--prefix` hides the rate-limit counters that share this store.

**You should see:** one entry, starting with `enquiry:` and today's date. To view the
submitted message content:

```sh
npx wrangler kv key get --binding ENQUIRY --remote "<paste-key-name>"
```

To list or export every stored enquiry later (read-only; needs `npx wrangler login`):

```sh
./wf inbox                             # how many are stored, how old, and any nobody was told about
./wf inbox triage                      # sort them into enquiries-to-read.md: who to read, who to set aside
python3 scripts/enquiries.py list
python3 scripts/enquiries.py export --format csv -o enquiries.csv
python3 scripts/enquiries.py summary   # counts by month and project type, no personal data
```

### Review enquiries offline

Use `./wf inbox triage --from enquiries.csv` to review a local export. The
report flags an address under at least three distinct names. Shared addresses
can be legitimate. Missing or malformed identities stay in the reading pile.
Check flagged contacts in the original CSV before dismissing them.

The private report replaces the previous report only after a successful write.
A valid header-only export produces a zero-count report. If parsing or writing
fails, the existing report is from an earlier run. Keep output separate from
the source and avoid opening visitor links.

An export contains personal data. Keep it out of the repository (`.gitignore` covers
`enquiries*.csv`, `enquiries*.json` and `enquiries*.md`) and delete it when you are done.

When someone asks you to delete what they sent (the privacy page offers this):

```sh
python3 scripts/enquiries.py delete --email person@example.com
```

It shows every stored enquiry from that address and deletes them only after you type
`delete`. This cannot be undone. Then delete any copy in your notification service and
mailbox, and tell the person it is done.

**Do not skip this test.** It is the only proof that a real customer's message reaches
you. A form that looks fine and quietly drops enquiries is worse than no form.

---

## Step 9 — Put your real domain on it

In the Cloudflare dashboard:
1. Go to **Workers & Pages** → click **258webco**.
2. Along the top tabs, click **Custom domains**.
3. Click the blue **Set up a custom domain** button.
4. Type `258webco.com` and click **Continue** → **Activate domain**.
5. *(Optional)* Click **Set up a custom domain** again and add `www.258webco.com`.

Because the domain is already in this same Cloudflare account, the DNS record is added
for you and the certificate is issued automatically. It usually takes a minute or two.

**You should see:** `258webco.com` listed as Active.

Then visit https://258webco.com and send one more test enquiry through the real
address, because that is the address customers will actually use.

---

## Deploying from GitHub

A push to `main` runs the checks only. It never deploys.

1. Once: in the repository, **Settings → Secrets and variables → Actions**, add
   `CLOUDFLARE_API_TOKEN` (with **Cloudflare Pages: Edit**) and `CLOUDFLARE_ACCOUNT_ID`.
2. Open **Actions → CI Quality Gates & Pages Deployment → Run workflow**.
3. Tick **Authorize production release**.
4. Tick **Accept enquiries** to publish with the contact form on. The workflow switches
   the form and the endpoint on together, checks they agree, and fails if they do not.
   Leave it ticked: an indexable release with the form off is refused by the build, because
   visitors would see a disabled form and no other way to get in touch.

**You should see:** all jobs green (including the final release identity check confirming `factory-release.json` matches the deployed site). Then do the live test enquiry from step 8.

To share a draft without touching the live site, run **Actions → Preview Deployment →
Run workflow** and pick `site` or `workshop`. It publishes to
`https://preview-site.258webco.pages.dev` or `https://preview-workshop.258webco.pages.dev`,
always with search engines blocked and the form off. Anyone with the link can open it; add
Cloudflare Access to `*.258webco.pages.dev` if the workshop must stay private.

---

## What to do when you change the site later

1. Edit content and settings.
2. `./wf check` (or `python3 scripts/build.py && python3 scripts/check_site.py`) and look at it locally.
3. Read `./wf review`, record your approval with `./wf approve --by YOUR_NAME`, and commit
   `data/content-review.json`. `./wf launch-check` names anything still in the way.
4. Push to `main`, then run the workflow as in **Deploying from GitHub**.

That is the whole loop. You never touch the Cloudflare dashboard again unless you are
adding a domain or changing how you get notified.

---

## If something goes wrong

| What you see | What it means | What to do |
|---|---|---|
| `Refusing to write generated output` | The `public/` folder contains files the build does not own | `rm -rf public` and build again |
| `hugo: expected 0.166.0` | Wrong Hugo version installed (often a Homebrew upgrade) | Run `python3 scripts/setup.py`; it installs the pinned Hugo in `.tools/hugo` |
| `Configuration file for Pages projects does not support "send_email"` | Pages configuration does not support `send_email` in `wrangler.toml` (Workers-only) | Remove any `[[send_email]]` block; enquiries are stored in KV |
| Every live form submission fails with 503 | The form was built on, but `ENQUIRY_ENABLED` was `"false"` at deploy time, or nobody would be told about a message | Deploy with the workflow's **Accept enquiries** ticked and set the email settings (step 5b), a webhook, or `STORE_ONLY`; see step 4 |
| Smoke check fails on "the contact endpoint takes enquiries" | The form is on but the endpoint refuses messages | Same fix as the row above; `scripts/smoke.py` reads the endpoint's `x-intake` answer |
| Form says "could not confirm delivery" | The endpoint refused the message | Run `sh scripts/check_contact.sh` to find out which check failed |
| Form works but no email received | Email is off unless all four email settings are set, or the token is a placeholder | Check step 5b; the function logs "Enquiry email is off" or "An enquiry notification failed". The enquiry is still in KV (step 8) |
| Every enquiry fails with "The spam check did not finish" | The site key and secret do not match, one is missing, or the domain is not on the widget | Check step 5c; the function logs Cloudflare's reason, such as `invalid-input-secret` |
| `Content review is missing or stale` | The words changed since you last approved them | `./wf review`, then `./wf approve --by YOUR_NAME`, and commit `data/content-review.json` |
| `Authentication error` from wrangler | Login expired | `npx wrangler login` again |

---

## What this setup does not do

- It does not make backups of your enquiries anywhere except Cloudflare KV.
- Until step 5c is done, only a hidden-field honeypot trap and IP rate limiting (5 requests per 10 minutes) stop spam.
  Turnstile stops most bots, not a person who pastes in a sales pitch.
- It does not send a confirmation email to the person who filled in the form.
- Nothing here commits or pushes your code. Git is still yours to drive.
