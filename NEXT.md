# NEXT

**Finish line:** To be confirmed by Ryan (who gets it · the number · by when)
**Next:** Commit, push and redeploy. The words are approved (Ryan, 2026-12-28). `./wf launch-check` says READY. Any edit to the words needs a new `./wf approve`. After that deploy the subject reads "Website inquiry:". Turnstile is set up (widget, secret and site key, 2026-12-28) and starts with that deploy. Send the test message from 258webco.com, not the `pages.dev` address.
**Done when:** the live site matches `main` and a test message reaches Ryan. *(proposed 2026-12-26; Ryan confirms)*
**Updated:** 2026-12-29

Done 2026-12-29 (finishing pass, not committed): the eval rubric grades page copy only (A9), four tests stopped writing to the real `hugo.toml` and presets (R8), and one stale Python version in the docs. Every gate passed, browser checks included. `npm ci` was run first: this checkout had no `node_modules`, so the browser checks had not run here since December 4. Nothing visitors read was changed, so the approval of 2026-12-28 still stands.

Decided 2026-12-26 (Ryan): no replies needed for any of the 66 messages exported on December 25. 52 came from four lead-generation sellers, 3 were form tests, and 11 were pitches, job seekers and empty messages. No customer has written through the form since it opened on 2026-09-22. All 32 messages since 2026-12-22 came from the four sellers, so email notices will carry that noise unless those senders are blocked first. The three export files were deleted 2026-12-28 at his request.

Found 2026-12-28 (project review): the live store held 92 messages, 29 of them newer than the December 25 export and not sorted yet. One from 2026-09-22 has no expiry date, so it stays until you delete it. Six bugs and the release docs are fixed (see the changelog, "Project Review Fixes"). The form's error message no longer points to contact details the site does not list. Still open: the site has no email or phone to fall back on, the price is hard to find, no page says what $450 includes, and "Handcrafted" still appears in the site description and on Services.

Settled 2026-12-28: the live form does email Ryan, but Gmail was filing it as spam (67 messages). A Gmail filter on `website@forms.258webco.com` now says "Never send it to Spam". The 37 spam messages since December 25 were read by Ryan's browser assistant: all were sales pitches from the same four sellers, about nine a day. They will reach the inbox until Turnstile is live, and maybe after.

Check in Cloudflare (found 2026-12-28 from the live pages; the settings themselves were not read): Email Address Obfuscation hides the example address under the form's email box, so turn it off. Browser Cache TTL lets visitors see old pages for up to four hours after a deploy, so set it to "Respect Existing Headers".

Added 2026-12-26: `./wf inbox triage` flagged possible repeats on the December 25 export (11 to read and 55 set aside). The matching totals alone do not confirm individual classifications. The December 27 revision keeps uncertain senders in review. That export is gone, so run `./wf inbox export` again to check shared addresses.

Committed 2026-12-23 (`ece6506`): `./wf package` makes a site a client can own and edit. Try it with the first real client.

Done 2026-12-24: Batch L (lead safety), Batch A items A1–A6 + A7/A8/A10–A13 (honest AI drafts, staging gate, `WF_DRAFT_MODEL`, prompt-injection tagging, usage log), Batch F (F1–F17, factory correctness), CI/pin/doc harmony (`.wrangler-version`, `check_package.sh` in CI, `docs/delivery.md`), and Tier 1 solo-pro CLI tools (`./wf review`, `./wf approve --page`, `./wf questions`, `./wf launch-check`, `./wf open --watch`, `./wf stage --list/--unstage`, `./wf inbox ack`, `./wf cost`). All gates pass.

Done 2026-12-25: Batch W (W1–W14, front end and accessibility), Batch S (S1–S8, security and delivery, including the `contact/received` release blocker fix), review fixes (see the changelog, "Review Fixes"), and documentation alignment. All gates pass.

Open owner calls from Batch W & S: the default wording in `data/strings.json`, the 49 look-alike layouts (W15), whether inner-page heroes show their button, and a personal email address in old public commits.

After that: one approved live draft run (3 paid calls) to see the new plan fields with a real model. Then Batch D (docs) or A9 (eval rubric).
