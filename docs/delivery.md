# Choosing a delivery mode

One table for deciding how to preview, host, or hand over a client site.

| Mode | Command | Where it runs | Contact form | Who edits it later | Best when |
| --- | --- | --- | --- | --- | --- |
| **Staging preview** | `./wf stage [../client]` (`--list`, `--unstage`) | Static Cloudflare Worker on `https://<client>.258webco.com/` | Always **off** (`noindex`) | You (in the client copy) | Sharing a draft or review link during a build. Remove with `./wf stage --unstage <client>` after launch. |
| **Managed site (Cloudflare Pages)** | From the client copy, `npx wrangler pages deploy public --project-name <slug>` ([steps](guide-to-hosting-on-cloudflare-on-the-cheap.md#8-deploying-updates-later)). A copy gets a checks-only workflow, not a deploy one | Cloudflare Pages + Pages Function (`/api/contact`) + KV | Optional (`ENQUIRY_ENABLED = "true"` + notifier or `STORE_ONLY`) | You (keep in step with `./wf upgrade ../client` and `./wf care`) | Client is on a monthly care plan and wants you to handle updates and fixes. |
| **Client-owned HTML + Worker** | `./wf package ../client ../site --domain example.com` | Cloudflare Worker (static assets + `contact.js` + KV + optional `send_email`) in the client's own account | Optional (configured in the packaged `wrangler.toml`) | Client edits plain HTML directly (one-way handoff; no Hugo needed) | One-time build where the client wants full ownership and simple HTML edits without learning Hugo or the factory. |
| **Plain Hugo handoff** | Inside the client copy: `./wf eject ../plain-hugo` | Any static host (Cloudflare Pages, Netlify, GitHub Pages, etc.) | Optional (Pages Function or `params.formAction`) | Another developer using plain `hugo --minify` (one-way handoff) | Client has an in-house developer or agency who wants standard Hugo templates with zero factory scripts attached. |

## Quick rules

- **Never run `./wf upgrade` on an ejected or packaged folder.** Upgrades apply only to managed client copies made with `./wf new`.
- **Always run `./wf launch-check`** before switching a site from `noindex` to live.
- **A packaged site gets form fixes by hand.** `./wf package --list` says which ones need it; the steps are in the [operator guide](operator-guide.md#send-a-fix-to-a-packaged-site).
- **Keep staging links temporary.** List active staging links with `./wf stage --list` and remove finished ones with `./wf stage --unstage <name>`.
