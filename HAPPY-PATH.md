# Happy Path: Putting 258webco.com Live

A short checklist. Each step links to the full instructions in
[docs/cloudflare-setup.md](docs/cloudflare-setup.md), which is the single deploy guide.

**A push to `main` does not deploy.** It only runs the checks. Deploying is a manual,
owner-only step (step 5).

---

## One-time setup

1. **Log Wrangler in** — `npx wrangler login` ([guide step 2](docs/cloudflare-setup.md#step-2--log-the-deploy-tool-in)).
2. **Create the Pages project** — `npx wrangler pages project create 258webco --production-branch main` ([guide step 3](docs/cloudflare-setup.md#step-3--make-the-website-project)).
3. **Check the enquiry store** — the `ENQUIRY` KV namespace id is already in `wrangler.toml`. Do not add it in the dashboard: `wrangler.toml` is the only place Cloudflare reads it from ([guide step 4](docs/cloudflare-setup.md#step-4--make-the-box-that-enquiries-get-stored-in)).
4. **Set up domain email forwarding** (optional, for mail sent to `@258webco.com`) ([guide step 5](docs/cloudflare-setup.md#step-5--set-up-mail-on-the-domain)). This is separate from the contact form.
5. **Set the rate-limit secret** — `npx wrangler pages secret put RATE_LIMIT_SALT --project-name 258webco`, and paste any long random string. Without it the stored IP hashes use a public default salt and can be reversed.
6. **Decide how you hear about an enquiry** — set the four email settings ([guide step 5b](docs/cloudflare-setup.md#step-5b--email-each-enquiry-to-your-inbox)) or a `NOTIFICATION_WEBHOOK` secret. Without one the form refuses every message. To store with no notice on purpose, add `STORE_ONLY = "true"` under `[vars]` in `wrangler.toml`.
7. **Add GitHub secrets** — in the repository, **Settings → Secrets and variables → Actions**, add `CLOUDFLARE_API_TOKEN` (with **Cloudflare Pages: Edit**) and `CLOUDFLARE_ACCOUNT_ID`.

## Every release

1. **Run the checks locally** — `sh scripts/check_contact.sh` should end with `Contact endpoint checks passed`.
2. **Record the content review** (owner decision) — `./wf review` shows every changed field, old text and new (`./wf status` lists only the first few). Read them, then `./wf approve --by YOUR_NAME`. `./wf launch-check` then names anything still in the way. Commit `data/content-review.json`. Without it the production build is refused ("Content review is missing or stale"), and so is any edit to reviewed content after it.
3. **Push to `main`.** The **Verify Quality Gates** job must pass.
4. **Deploy** — in GitHub, open **Actions → CI Quality Gates & Pages Deployment → Run workflow**:
   - Tick **Authorize production release**.
   - Tick **Accept enquiries** to switch the contact form on. This turns on both the form and the endpoint together. An indexable release with the form off is refused by the build, because visitors would see a disabled form and no other way to get in touch.
5. **Check the live site** — `python3 scripts/smoke.py https://258webco.com --form on`. It only reads (it never sends the form) and fails loudly if the live site is not healthy. The workflow has already checked that what is live is the release it built.
6. **Attach the domain** (first release only) ([guide step 9](docs/cloudflare-setup.md#step-9--put-your-real-domain-on-it)).
7. **Send a real test inquiry** from `https://258webco.com` (not the `pages.dev` address, which Turnstile refuses) and confirm it is stored:
   ```sh
   npx wrangler kv key list --binding ENQUIRY --remote --prefix enquiry:
   ```

## Every client job

Tested end to end on a throwaway copy (2026-11-30): new → facts → approve → handover → eject.

1. **Make the copy** — `./wf new` (lettered questions). It lands next to this folder.
2. **Business details** — in the copy, `./wf facts`. Type only what the client confirmed.
3. **Page copy** — edit `data/presets/<preset>.json` in the copy. Or replace step 1 with
   `python3 scripts/factory_run.py brief.md ../client` here, which drafts the copy from a brief (paid Claude call).
4. **See what's left** — `./wf status`. Repeat 2–3 until "To be confirmed: 0".
5. **Preview** — `./wf open`, then walk it on a phone-width window.
6. **Owner review** — the client reads it; you record it with `./wf approve --by NAME`.
7. **Contact choice** (owner) — form on (needs the client's own KV, see the copy's
   `wrangler.toml`), or set `contact_mode` to `email` or `link` in the preset.
8. **Hand over** — `./wf handover`, then choose a delivery mode in [docs/delivery.md](docs/delivery.md) (managed Pages, `./wf package` for client-owned HTML, or `./wf eject` for plain Hugo). Run `./wf package` from this folder. Run `./wf eject` inside the client's copy: it ejects the folder it is run in.
9. **Go live** (owner only) — follow the copy's `docs/cloudflare-setup.md`, then add the
   live URL to `care-sites.txt` so `./wf care` watches it.
10. **Keep it current** — after a factory change is committed, from this folder:
    `./wf upgrade ../client` (dry run), then `--write`. In the copy: `./wf check`, review, deploy.
    The client never gets the factory: only the built site is uploaded.

## Good to know

- The contact form stores enquiries in Cloudflare KV for 90 days and tells you about each one by email or webhook (one-time setup, step 6). `./wf inbox` shows how many are stored, how old the oldest is, and any that nobody was told about.
- The release's own check now fails if the form is on but the endpoint refuses messages.
- Optional Cloudflare Turnstile spam protection stays off until both `TURNSTILE_SECRET` and `turnstileSiteKey` are set ([guide step 5c](docs/cloudflare-setup.md#step-5c--turn-on-the-spam-check-turnstile)).
- The privacy notice at `/privacy/` must match what is switched on. It says Turnstile checks visitors, so turn Turnstile on or reword the notice before you approve; `./wf launch-check` stops on the difference. If you change what the form collects or where it goes, update that page too.
