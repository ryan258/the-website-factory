# NEXT

**Finish line:** To be confirmed by Ryan (who gets it · the number · by when)
**Next:** Set the four email settings or a webhook on the `258webco` Pages project (or `STORE_ONLY = "true"`), then approve the content and redeploy. The form refuses messages when nobody would be told, and the live site is behind `main`.
**Done when:** the live site matches `main` and a test message reaches Ryan. *(proposed 2026-12-26; Ryan confirms)*
**Updated:** 2026-12-26

Decided 2026-12-26 (Ryan): no replies needed for any of the 66 messages in `enquiries.csv`. 52 came from four lead-generation sellers, 3 were form tests, and 11 were pitches, job seekers and empty messages (`enquiries-to-read.md`). No customer has written through the form since it opened on 2026-09-22. All 32 messages since 2026-12-22 came from the four sellers, so email notices will carry that noise unless those senders are blocked first. `enquiries-2026-12-21.csv` is the old export and can be deleted; that is Ryan's to do.

Added 2026-12-26 (committed locally): `./wf inbox triage` flagged possible repeats on the December 25 export (11 to read and 55 set aside). The matching totals alone do not confirm individual classifications. The December 27 revision keeps uncertain senders in review. Check shared addresses against the original export.

Committed 2026-12-23 (`ece6506`): `./wf package` makes a site a client can own and edit. Try it with the first real client.

Done 2026-12-24: Batch L (lead safety), Batch A items A1–A6 + A7/A8/A10–A13 (honest AI drafts, staging gate, `WF_DRAFT_MODEL`, prompt-injection tagging, usage log), Batch F (F1–F17, factory correctness), CI/pin/doc harmony (`.wrangler-version`, `check_package.sh` in CI, `docs/delivery.md`), and Tier 1 solo-pro CLI tools (`./wf review`, `./wf approve --page`, `./wf questions`, `./wf launch-check`, `./wf open --watch`, `./wf stage --list/--unstage`, `./wf inbox ack`, `./wf cost`). All gates pass.

Done 2026-12-25: Batch W (W1–W14, front end and accessibility), Batch S (S1–S8, security and delivery, including the `contact/received` release blocker fix), review fixes (see the changelog, "Review Fixes"), and documentation alignment. All gates pass.

Open owner calls from Batch W & S: the default wording in `data/strings.json`, the 49 look-alike layouts (W15), whether inner-page heroes show their button, and a personal email address in old public commits.

After that: one approved live draft run (3 paid calls) to see the new plan fields with a real model. Then Batch D (docs) or A9 (eval rubric).
