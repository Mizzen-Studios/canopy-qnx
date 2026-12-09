# F1 live freeze check — REFUSED (2026-12-09 UTC)

The read-only check used the existing private candidate inventory without
installing it. The first refusal was `unverified queue entry: 001-prepare.done`.
That record is an EDU serial **send** job, not a transfer receipt. This
review authorizes only transfers corroborated by a matching terminal result;
a suffix alone is insufficient. The file and its siblings were left intact.
The blind census and corrected preflight were not reached. No guest or SDK
builder was launched.

The EDU queue consumer selects pending `*.json` jobs. A historical transfer
`.done` record is accepted only when its regular-file result binds the
job ID, transfer kind, source, target and source SHA-256, reports DONE and
includes a byte count. Unmatched records and pending jobs are refused.
