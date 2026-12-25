# NEXT

**Finish line:** To be confirmed by Ryan (who gets it · the number · by when)
**Next:** Read the 66 saved messages in `enquiries.csv` (saved again 2026-12-25). 34 are the earlier ones. 32 arrived since Dec 22 from few senders, day and night, so they are likely automated; none read yet. Stored copies on Cloudflare started expiring on 2026-12-22. `enquiries-2026-12-21.csv` is the old file; delete it once the new one looks right.
**Done when:** every real person in that file has had a reply, or a decision not to reply.
**Updated:** 2026-12-25

Committed 2026-12-23 (`ece6506`): `./wf package` makes a site a client can own and edit. Try it with the first real client.

Done 2026-12-24: Batch L (lead safety), Batch A items A1–A6 + A7/A8/A10–A13 (honest AI drafts, staging gate, `WF_DRAFT_MODEL`, prompt-injection tagging, usage log), Batch F (F1–F17, factory correctness), CI/pin/doc harmony (`.wrangler-version`, `check_package.sh` in CI, `docs/delivery.md`), and Tier 1 solo-pro CLI tools (`./wf review`, `./wf approve --page`, `./wf questions`, `./wf launch-check`, `./wf open --watch`, `./wf stage --list/--unstage`, `./wf inbox ack`, `./wf cost`). All gates pass.

Done 2026-12-25: Batch W (W1–W14, front end and accessibility), Batch S (S1–S8, security and delivery, including the `contact/received` release blocker fix), review fixes (see the changelog, "Review Fixes"), and documentation alignment. All gates pass.

Open owner calls from Batch W & S: the default wording in `data/strings.json`, the 49 look-alike layouts (W15), whether inner-page heroes show their button, and a personal email address in old public commits.

Before the next release: set the four email settings or a webhook on the `258webco` Pages project (or `STORE_ONLY = "true"`). The form now refuses messages when nobody would be told. Then approve the content and redeploy. The live site is behind `main`.

After that: one approved live draft run (3 paid calls) to see the new plan fields with a real model. Then Batch D (docs) or A9 (eval rubric).
