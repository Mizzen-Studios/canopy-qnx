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
