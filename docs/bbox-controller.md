# F1 bounded controller rehearsal — HOST ONLY

Run `python3 -m unittest discover -s tests -p test_bbox_controller.py -v`.
The CI host discovery runs the same suite. The controller in
`tools/bbox_controller.py` consumes ordered events and produces typed
requests; it has no QEMU, CAN, subprocess, serial, signal or lease backend.
Do not substitute the older five-frame collector.

The synthetic full run uses 2,000 stimulus frames and 1,989 echoes. Twenty
contiguous matching echoes qualify warmup by sequence 399 and before two
host-monotonic seconds. A fresh response must corroborate the same driver
path, driver PID, active SLM PID and io-sock PID. While both streams remain
healthy and before sequence 800 and four seconds, exactly one trigger request
can be issued. Delivery or acknowledgment ambiguity is terminal, never a
retry. Recovery allows five guest seconds plus one second for the serial
response; require a distinct replacement PID, matching SLM PID and unchanged
io-sock PID. Sender exit and completion receipt, all 2,000 ordered stimulus
rows, clean capture shutdown and zero drop/diagnostic evidence are required.
Do not interpret simulator counts or clocks as native measurements.

For a future separately approved transport: deliver each complete capture
row exactly once in observation order, preserve raw stdout and stderr, and
drive idle deadlines with monotonic ticks. Bound capture/initial identity
setup outside the controller; stamp sender start immediately before spawn.
Bind identity replies to the just-issued token and a complete serial
response. Drain pending capture rows and check process/stream health before
delivering a trigger; do not send if sequence 800 was seen, the action deadline
expired, any diagnostic appeared or the controller rejected. Never replay a
trigger after ambiguity. Timeouts and invalid status reject; no hang
escalation or C6 operation. No action is a command string.

## Local fake-stream rehearsal

Run `python3 -m unittest discover -s tests -p test_bbox_rehearsal.py -v`.
The adapter consumes fake timestamped serial/capture byte chunks and
process lifecycle events. It strictly frames serial replies, matches
outstanding tokens, drains each capture batch before dispatch, defers the
trigger while a capture row is incomplete, bounds setup/overall time and
stream sizes, and attempts every resource reap even after failure. A trigger
write exception is treated as ambiguous delivery. Cleanup failure invalidates
a nominal pass. The fake serial reply format is not a QNX shell protocol.

To regenerate raw byte receipts and SHA-256 manifests in a **new** local
directory: `PYTHONPATH=. python3 tests/test_bbox_rehearsal.py --receipts .openclaw/bbox-rehearsal-receipts`.
The success path contains 2,000 stimulus rows and 1,989 echoes. Rejections
cover failed warmup, identity drift, stale serial tokens, capture diagnostics,
a partial sequence-800 row, ambiguous write, lost acknowledgment, stalled
setup and unconfirmed cleanup. No SDK, QEMU, lease, live serial or CAN traffic
is used by this rehearsal.

**Remaining gates:** implement and review the admitted live port (bounded
nonblocking I/O, observable process readiness/exits, capture drain/drop
detection and real teardown), stock pin and ABI checks, and lease ownership
before separately requesting target admission. Guest `00 ff` and
executable-overlay probes, staged ELF hash readbacks, actual FIFO, slog2 and
process-event delivery, one authorized trigger with genuine recovery,
byte-identical incident extraction, independent loss verification and
same-byte browser import remain target gates. Controller or fake adapter
success is not native acceptance and does not authorize a target boot.

## POSIX child-pipe rehearsal (still HOST_SYNTHETIC)

`tools/bbox_pipe_port.py` now connects the same controller and byte adapter
to owned child processes over real nonblocking pipes. The caller supplies
bounded launchers, a dedicated capture-readiness pipe (one byte only after
actual readiness), and an encoder. The repository does not yet supply an
admitted target launcher or QNX serial encoder. The offline fixture uses
Python children, not shell commands, QEMU or SocketCAN.

The trigger boundary checks all watched streams and child liveness again,
vetoing any newly visible I/O rather than sending against a stale snapshot.
The actual write checks the monotonic deadline and attempts one bounded pipe
write; backpressure never spins or retries. This cannot atomically rule out
new capture activity between the final check and the write, or prove guest
delivery. A clean capture stop requires SIGINT, both stream EOFs, zero exit
status, no partial row and no diagnostics. Teardown attempts all directly
owned children, with bounded TERM then KILL for unresponsive host children;
this is not a guest operation. Bounded tail bytes are retained separately
from controller decisions. Descendant cleanup and valid observations of
actual candump/kernel drop counts are not demonstrated by the fixture.
In particular the adapter's zero-drop assumption after silent stderr is not
evidence that the real capture path reports every relevant drop.

Offline commands:

- `python3 -m unittest discover -s tests -p 'test_bbox*.py' -v`
- `PYTHONPATH=. python3 tests/test_bbox_pipe_port.py --receipts <new-local-directory>`

The POSIX tests cover fragmented replies/capture, one trigger on success and
lost ACK, stop-time drop diagnostics, absent readiness, host-child kill/reap,
pipe backpressure and the final drain veto. Preserve the new raw stream,
fixture commands and per-file hash receipts locally, alongside (not replacing)
the fake-stream and preflight evidence.

**Target blockers:** verify the actual serial protocol on the pinned guest,
including session-fresh reply correlation, prompt/echo framing and exact
identity/status parsing; integrate a trusted ready-after-bind capture source,
verify candump output/flush/exit and kernel drop reporting, and prove
capture-drain/trigger timing at 200 Hz. Integrate and review teardown of
the capped target process tree plus lease release/verification. Before any
target use, obtain separate admission and reconfirm image/disk pins, staged ELF
ABI and lease. Guest transfer probes, FIFO/slog2/process events, one separately
authorized trigger, genuine SLM replacement, byte-identical incident extraction,
independent loss verification and same-byte browser import remain unrun.
C6 remains stopped and detection-only.

## Stock observation and teardown preflight — HOST ONLY

`tools/bbox_stock_observe.py` has read-only identity-query and capture
primitives, not a live runner. The identity parser consumes one bounded
envelope with an exact command echo, fresh 128-bit nonce markers, exact
`canopy-can /proc/boot/dev-can-linux ACTIVE INITIALIZED PID` SLM row, a
single matching driver PID and a single io-sock PID in `pidin ar`, and the
terminal prompt. The test wraps actual historical process rows in a
**synthetic** nonce envelope; the current stock guest has not produced that
envelope. SLM supplies the configured absolute path; a bare `pidin` name
does not independently establish the executable image. Require real
process-image corroboration and verify the prompt/echo/line discipline on
the exact stock guest before relying on the parser.

The Linux capture primitive configures exact SFF filters for 123/124,
switches to nonblocking operation, binds vcan1, and checks the Linux
`SO_MEMINFO/SK_MEMINFO_DROPS` value before returning. Passive host bind
succeeded, with zero initial socket drops and no CAN TX. A loopback UDP
overflow test detected dropped datagrams **without receiving a later
datagram**. This is not proof of PF_CAN under-load drop accounting, zero
interface/QEMU drops, or candump exit semantics. A separate disposable
host scope contained two synthetic processes, then the scope stop joined
its launcher (143), the scope became inactive/dead, and its cgroup path
disappeared. The parser requires a positive recursive `populated 0` if a
cgroup event file is available; missing data alone is not a pass. The
synthetic scope test is not evidence for the actual capped target tree or
the shared lease.

**Still blocked before target admission:** an integrated live port with
bounded serial framing/command acknowledgments and actual recorder status
parsing; a verified ready-after-bind capture reader, ordered drain and
verified final socket-drop count with quiescence, plus independent loss
checking under the actual 200 Hz route; and scoped launcher/descendant
teardown with explicit QEMU exit, process census, and canonical lease
release receipts. No fallback to pipe-fixture readiness, silent stderr as
drop evidence, or a second trigger after ambiguity.

**Still blocked on the authorized boot itself:** reconfirm exact
IFS/disk/overlay, source a73d658d ELF pins and ABI under coordination;
prove executable overlay, guest `00 ff` transfer/readback and both ELF
digests; check actual FIFO, slog2 and process-event delivery; confirm
baseline and trigger-boundary identities, one authorized trigger and real
SLM replacement with unchanged io-sock snapshot PID; extract byte-identical
incident data, verify loss independently, and import the same bytes in the
browser. No stock boot, SDK start or lease action was taken during this
host wave. Prior receipts stand unchanged. Hung guest policy stays
detection-only; C6 remains stopped.

## Opt-in deterministic campaign — HOST_SYNTHETIC

From the repo root, use an unused local tape path:

```sh
PYTHONPATH=. python3 tests/bbox_campaign.py record <new-tape.json> > record.json
PYTHONPATH=. python3 tests/bbox_campaign.py replay <tape.json> > replay.json
cmp record.json replay.json
```

Record runs the ten bounded fake-stream cases and captures all poll/effect
calls, results, raw stream data and final receipt digests. Replay performs no
effects and rejects divergent call arguments, unused records, or changed
final receipts. A second recording was byte-identical to the first, and a
mutated poll deadline failed replay. Reports label fixture outcomes only;
this is neither a live CAN campaign nor the default F1 flow. It does not
change the native incident retention policy.

Host-wave receipts: `.openclaw/bbox-stock-host-wave-20261208/` (local,
untracked). Tape SHA-256:
`6d5bde2fcd74249c9dcde6fb7d02748eed7accc0d3fbaf550a36508440907d0f`.
The two reports have SHA-256
`fabe9c5175e1b746802f6b70570d78c5e59582b8cd471b7f172b42087764c472`.

## Bounded socket capture and stock gate rehearsal — HOST ONLY

The socket port owns a receive-only capture socket; readiness follows filter,
timestamp setup, bind and a zero-drop check. It rejects malformed CAN datagrams
and timestamp metadata. It preserves receive order and checks
`SO_MEMINFO/SK_MEMINFO_DROPS` even if no new datagram arrives. Stop requires
a 50 ms quiet interval within a hard 500 ms bound, a final counter sample and
socket close. A nonzero or unavailable final count cannot pass. This does
not measure loss upstream of the socket or close the final-check/write race.

Run `python3 -m unittest discover -s tests -p 'test_bbox*.py' -v`. The
socket fixture uses local AF_UNIX datagrams with real kernel timestamps, a
nominal 200 Hz stimulus, synthetic serial and 2,000 stimulus / 1,989 echo
rows. These are not PF_CAN or QNX measurements. The stock preflight stub
covers launch arguments, caps, socket path, ELF and image pins, lease and
census ordering, overlay/readback/recorder gates, and teardown verdicts.
Fault injections cover every gate and cleanup observation. Stubs supply
simulated receipts; a pass means gate order and failure handling worked, not
that a real target or lease was exercised. The historical five-frame
collector is not a fallback F1 runner.

### Launch and cleanup review (not an admission)

The exact stock QEMU argument list is rendered, not executed, by
`tools/bbox_stock_plan.py:launch_argv`. Bind it to the Dec 8 take 2 IFS/disk
SHA-256 pins in that module and the two private ELF pins in the
[SDK receipt](acceptance/bbox-sdk-a73d658d-20261208/RESULT.md). Use the
existing raw IDE snapshot overlay, one vCPU, 512 MiB guest, capped TCG,
isolated vcan1 and a new private qtest socket path of at most 107 bytes.
No stock guest, SDK or shared lease was used in this rehearsal.

Before admission, put the launcher and every owned child in one separately
named, capped, time-limited user systemd unit; retain the unit and cgroup
identities in the private attempt receipt so an operator can stop the exact
unit after a caller disconnect. Verify caps, lease and empty census before
spawn; handoff is forbidden until the launcher and children are joined,
recursive cgroup emptiness and the final QEMU census are verified, and the
canonical lock release is confirmed. Make the final empty observation
before cgroup removal or capture a separate positive supervisory receipt;
missing cgroup files alone are not proof. Stop the specific owned unit, not
all QEMU processes, and never unlink the shared lock file. Guest hang is
detection-only for the F1 controller (no follow-up guest action). Review the
durable supervisor and live serial bridge before spending the boot slot.

Remaining host work: wire bounded serial commands and status acknowledgments
to the controller, rehearse the integrated supervisor/cleanup via disposable
host children, and test independent loss checking against the exact capture
format. The approved boot would still need the overlay and byte probes, ELF
readbacks, real FIFO/slog2/process events, genuine identity and recovery,
incident verification and same-byte browser import. C6 is unchanged.

## Live host pipe and capped service rehearsal — HOST SYNTHETIC

`tools/bbox_serial.py` adds the bounded read-only shell bridge. It keeps
raw shell stdout separately from normalized adapter replies, waits for the
initial prompt and capture readiness, and permits only the fixed identity
and status queries. It does not encode a target trigger. Run
`python3 -m unittest discover -s tests -p test_bbox_serial.py -v`. The
socket-port test also passes its exact raw capture to the independent
Node verifier when Node is installed.

For the opt-in host supervisor check on a Linux system with a user systemd
manager and cgroup v2, run
`python3 tests/bbox_supervisor_rehearsal.py NEW_PRIVATE_DIR`. It runs
fixed synthetic children only, checks live caps, and records timeout and
controller-loss cleanup to private files opened exclusively before service
launch. It does not turn a failed or missing stop receipt into a pass.
See the [host result and remaining gates](acceptance/bbox-live-host-20261209/RESULT.md).

## Faster serial staging and detached reconciliation — HOST ONLY

The transfer core and service receipt protocol are adapted from
[HostShare's pinned staging contract](https://github.com/Mizzen-Studios/qnx-hostshare/blob/999ea49ea5e4fee7a936f21b5a743967ed671e8d/docs/SERIAL_STAGING.md);
the shared `recording_transport.match_lines` implementation is unchanged.
`tools/bbox_staging.py` owns exclusive nonblocking descriptors for staging
only; there is no attached guest launcher. Only a freshly isolated private
`/tmp/cb-<16-lowercase-hex>` directory and its fixed `bbox-probe`, `bbox`
and `bbox-ctl` files are supported. Treat echo or line-probe rejection,
partial transmission, missing/ambiguous ACK or readback failure as terminal:
no smaller chunks, restart, chmod or execution. Keep the disposable staging
directory isolated for the entire operation. Retain offsets and result
metadata, not raw payload, echo or readback records.

The limits are 896 wire bytes including LF, 192 data bytes per command,
96 wire bytes per burst at 10 ms spacing, 20 seconds per exchange,
120 seconds per readback, 256 KiB per file and one 900-second window for
echo, probe and both transfers. An ACK is progress evidence only; acceptance
requires successful, uniquely framed `od -An -v -tx1` and byte comparison
before computing host SHA-256 over the readback.

Reproduce from the repository root on Linux with a persistent user systemd
manager and cgroup v2. Set absolute `IFS`, `DISK`, `ELF_DIR` inputs and
choose a fresh absolute path under ignored `.local/` for `RECEIPT`:

```sh
python3 tools/bounded_runner.py launch "$RECEIPT" --seconds 1020 -- \
  /usr/bin/python3 -m tools.bbox_stage_rehearsal "$RECEIPT/pty" "$IFS" "$DISK" "$ELF_DIR"
python3 tools/bounded_runner.py collect "$RECEIPT" --wait 30
python3 tests/bbox_detached_rehearsal.py .local/NEW-detach-receipt
```

The service uses a 1 CPU quota, 2 GiB RAM, zero swap, nice 15, a whole-unit
runtime deadline and 10-second stop grace. Submission is not completion;
if ambiguous, reconcile the existing request, never launch again blindly.
Collect exits 0 for successful exit and verified empty subtree; 1 for
failure and verified emptiness; 2 while either proof is unavailable.
Require a separate lane terminal receipt before accepting clean completion.
Service failure or timeout plus teardown is not evidence of a clean job.
In any future admitted workflow, the lease owner, controller and all
descendants must remain in one service; no borrowed lease or nested QEMU unit.

See the [host-only staging result](acceptance/bbox-staging-host-20261209/RESULT.md)
for proof and outstanding target gates.

## Same-PTY and leased supervisor rehearsal — HOST ONLY

`tests/bbox_host_integration.py` runs three fixed disposable fixtures on Linux
with a user systemd manager and cgroup v2. It accepts no image, ELF, command,
serial device, CAN interface, or shared lease arguments. Its reservation is
exclusive to this checkout's rehearsal; it is not the production lock.

```sh
export PYTHONPATH=.
python3 tests/bbox_host_integration.py launch .local/NEW-OBSERVE observe
python3 tests/bbox_host_integration.py collect .local/NEW-OBSERVE
```

The same PTY stages and reads back three fixed non-executable byte fixtures
under one 7 s budget, then hands off exclusively to the read-only observer.
The adapter has its existing 1 s readiness and 14 s total deadlines; a
separate in-memory fixture campaign has a 3 s acceptance budget. The
observer must veto the existing simulated trigger before delivery; that
veto is not itself an incident pass. Only the separate deterministic
record/replay fixtures exercise the complete controller outcome matrix.

Repeat with fresh receipt directories and `timeout` or `loss` instead of
`observe`. For `loss`, wait for `descendants.json` and send SIGKILL to
**only the main process of the exact fixture unit** recorded in
`request.json`, via `systemctl --user kill --kill-whom=main --signal=SIGKILL UNIT`.
For `timeout`, do not send any signal. Both force cleanup of a disposable
child and grandchild that start in a separate session and ignore TERM. A
second launch must refuse while the reservation is held. The entire unit
has a 55 s runtime cap (12 s in `timeout`), 10 s stop grace, control-group
kill, 1 CPU, 2 GiB memory, no swap, nice 15, 16 tasks and a 1 MiB per-file
limit.

`collect` requires an independent stop-phase receipt with the verifier as
the only task, final cgroup emptiness, and disappearance of all recorded
fixture PID/start-time identities. It durably records the verdict before
releasing the reservation. Exit 0 means the host fixture passed, 1 means
failed but reaped, and 2 means unconfirmed; a missing or partial census
keeps the reservation fail-closed. Never remove the guard or resubmit an
ambiguous request; retain the original attempt and inspect its exact unit
and receipts. There is no automatic lease expiry. Prior receipts are not
overwritten.

Observed: normal host fixture passed (ten deterministic cases); forced
controller loss and timeout both rejected concurrent admission and returned
`FAILED_REAPED` with SIGKILL, positive stop proof and recorded PIDs gone
before lease release. Private receipts and raw streams were not published.

This is **not** a target runner. Before the separately reserved target slot,
the coordinator still needs to review native serial prompt/echo and overlay
behavior, image/ELF pin enforcement and ABI, a separately admitted
production lease and census/reap path, bounded native acknowledgement and
readback, actual FIFO/slog2/process-event and capture behavior, independently
verified incident bytes and the same-byte browser import. No target slot
was consumed.

## Detached end-to-end fixture — HOST_SYNTHETIC, NOT target admission

The same bounded service can run `complete`, `ack`, `identity`,
`capture`, and `attestation`. It takes only a fresh receipt directory and
a fixed fixture name. There is no option to supply an executable, bus,
target, lease, or serial path.

```sh
export PYTHONPATH=.
python3 tests/bbox_host_integration.py launch .local/NEW-COMPLETE complete
python3 tests/bbox_host_integration.py collect .local/NEW-COMPLETE --wait 1050
```

The single worker verifies fixed inert byte pins, uses a real local PTY to
stage the 2-byte probe and 24,384 / 9,544-byte payloads, checks each
`od` readback and independently checks the non-executable temporary files.
It then hands the same PTY exclusively to the stock-shaped responder.
Nonce-framed identities and status still use the strict read-only parser.
A one-shot effect is modeled **out of band**; it has no target wire encoding.
The AF_UNIX sender records application of that exact effect before withholding
11 synthetic echoes. It signals modeled recovery before the serial responder
can report ready or return a replacement PID. The fixture pauses after
warmup to make the final activity veto testable; this deliberately does not
model continuous native 200 Hz scheduling.

The staging deadline is 900 s; the observation adapter has 1 s readiness
and 14 s total limits (including its shorter action deadlines). The Node
capture verifier has 5 s; the service has a 1,020 s whole-unit cap and 10 s
stop grace. The collector requires positive stop-phase scope evidence,
recorded PID/start-time identities gone, and **removal** of the service
cgroup before it releases the test reservation. The durable verdict binds its
request and evidence digests; collection checks the saved bytes again even
after release. Proven no dispatch is distinguished from unconfirmed
submission; ambiguous dispatch or incomplete stop/census evidence cannot
release the reservation. Never resubmit an ambiguous attempt.

The complete path requires 2,000 stimulus rows, 1,989 echoes, zero final
socket drops and independent verification of missing sequences 100–110
against the exact saved capture. The incident reference is declared synthetic,
not extracted. Expected negatives exit 1 and report `REJECTED_HOST_ONLY`:
missing synthetic ACK **after proven application** (no retry); no replacement
identity; a missing capture row; and a mismatched inert payload pin before
spawn. Timeout and killed-controller tests report `FAILED_REAPED`, not a pass.

### Exact echoed commands are not receipts

EDU R3's sanitized forensic analysis (EDU commit
`9d7a2a0f31f87710821cf123c59d58e8041037e9`) found both an exact echoed
896-byte command and its independently printed standalone ACK. The old
policy rejected the command because it echoed, not because the ACK was absent.
EDU did not go on to prove stock ELF transfer or readback.

The opt-in CANopy policy does not change tty state. An already isolated,
prompt-free channel may return one exact initial command line (LF or CRLF).
Nothing else is stripped except blank lines. Its complete ACK must be
standalone and unique with the current per-file random nonce, sequence and
offset; the ACK literal is never on the wire. No retries. Prompt prefixes,
terminal controls, extra/duplicate/stale lines and incomplete or out-of-budget
replies fail. A bounded quiet tail catches adjacent duplicates; a stale frame
in the next exchange fails there, not as its ACK. Distinct readback framing
requires begin/end, successful od status, and done, followed by host
comparison with every original byte. No chmod or execution occurs in staging;
a failure poisons the channel. Clean prompt/echo behavior and pacing are
still target gates, not inferred from EDU or Linux.

A Linux PTY with terminal echo left on staged the pinned retained CANopy
artifacts as non-executable data. Every command was observed echoed exactly,
including the production readback command. Full requested lengths (LF
included), not shortened substitute commands:

| Artifact | Bytes | ACKs | Probe | Init | Data command lengths | od |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| probe | 2 | 3 | 896 | 132 | 128 | 283 |
| bbox | 24,384 | 129 | 896 | 126 | 884–888 | 277 |
| bbox-ctl | 9,544 | 52 | 896 | 130 | 666, 888–890 | 281 |

All three full byte comparisons and independent host file checks passed
(23.045 s total); the shell was joined and scratch files removed. PTY
negatives reject echo alone, echo with stale ACK, and real od output from
corrupted bytes even after fresh ACKs. Raw serial, nonce, binaries and local
receipt paths are not published.

### Offline staging and detached custody

A disposable qcow2 over a synthetic read-only raw backing file passed
`qemu-img check` and exact logical comparison before writes. This proves
only the block overlay. A read-only inspection of the pinned stock disk
found partition types b1/b2/b3; the host probe did not positively identify
the filesystems, and no trusted host-side writable filesystem tool was
verified. Do not mount, build, or inject files into either stock artifact.
An offline candidate would need a separately reviewed writable filesystem
tool on a disposable overlay, stock hashes before and after, full independent
file readback, and subsequent separately authorized native mount and ABI proof.

The host collector now binds the positive stop observer and terminal outcome
to the exact requested unit/cgroup, requires removal (not merely
`populated 0`), and rejects incomplete or still-present PID/start-time
identities, including zombies. A real detached disposable timeout returned
`FAILED_REAPED`; a concurrent fixture reservation was refused and the
original reservation was released only after durable verdict and positive
reap proof.

The fixture reservation is not the canonical lease. Current shared users
take a plain flock; if a production worker is its sole holder, SIGKILL
releases it before external stop verification. Do not deploy that design.
Production needs a custodian outside the payload cgroup that acquires
before dispatch and holds through independent reap and final process census;
to fail closed if the custodian itself dies, all canonical participants must
also honor a durable unresolved-attempt guard under that same lock. Review
shared admission integration and test supervisor/custodian loss, uncertain
dispatch, incomplete census, reservation recovery and independent release
before installing anything. No canonical lease was touched here.

**Native candidate: HOLD.** The branch has no admitted stock target runner.
Do not infer native serial prompt/echo, line length and accepted pacing,
executable-overlay or loader/ABI behavior, process-image attestation,
recorder FIFO/slog2/process events, real restart behavior, complete CAN
capture/drop accounting at load, byte-identical extraction/browser import,
or production process-tree reaping and canonical lease ownership from this
suite. No target slot was consumed.

On the host rehearsal, all five composed outcomes matched their expected
verdicts. The collector re-read the same bound evidence successfully and
released the reservation only after cgroup removal. In the disposable
timeout/loss cases it confirmed reaping after SIGKILL and refused a concurrent
reservation during the loss case. These are sanitized outcomes; raw logs and
private receipts remain local. Run the SDK artifact scan from a clean checkout
because it intentionally scans even ignored receipt files.

The later [detached lease custody review](bbox-lease-custody.md) implements
and rehearses the host-side protocol. Shared adoption and native admission
remain blocked.
