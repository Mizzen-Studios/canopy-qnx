# Host-only launch inventory reconciliation — 2026-12-09

The two source censuses agreed on 496 shared file and queue paths, 12
shared link aliases, and 32 queue directories. The private reconciliation
classified all 2,259 one-sided paths, retaining launch, guard, and queue
routes and recording why other paths are inert. Four previously observed
hashes had changed; this static reconciliation is not a live freeze verdict.

Three older recorder copies now refuse execution. Their original bytes
were retained privately and their replacement SHA-256 is recorded with the
three original hashes. One unresolved EDU F2 R2 transfer request was
archived intact and marked abandoned; it was not replayed or marked done.

Three OpenClaw QNX worker runs (0092a0ff, e763a49e, ac38ac4a), each previously
waiting for external continuation, were confirmed cancelled without resume.
No production inventory was installed, no payload-ready receipt was issued,
and no stock boot was used during these changes.

| Change | Before SHA-256 | After |
|---|---|---|
| Legacy recorder refusal | `5c230737de996272a262f1f1607fa7ad4f2e76fb86a3488b602787bcf1bc7753` | `f4f9e2310825193602c9618d7df749b1852f9356c57a4ae87e37490dc433ff38` |
| Legacy recorder refusal | `7599d0440e46d0555d46af14cecebde4be5a0ce5b44f63ac892a5bb0fb85ddf3` | `f4f9e2310825193602c9618d7df749b1852f9356c57a4ae87e37490dc433ff38` |
| Legacy recorder refusal | `99e8b785fa85e20cfd7650e2e869c401bf14bca3997a1bf470c4fa7a3ad1ccaf` | `f4f9e2310825193602c9618d7df749b1852f9356c57a4ae87e37490dc433ff38` |
| EDU transfer abandonment | `d79f3a5f22235fc4e4bba4d2fa9117dfe91c6e6dc2ef4086d6f30f0c4417e789` | Original archived intact; inactive queue path removed |

## Follow-up worker census

A fourth legacy run, `d1a94b14` (SLM restart and codelab follow-through),
was waiting for external continuation. OpenClaw confirmed cancellation
without resuming it. A subsequent visible active-session census found
only the coordinator and the authorized HostShare F2 worker in scope.
This is worker-state evidence, not a live route freeze verdict.
