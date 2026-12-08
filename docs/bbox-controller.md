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

**Remaining gates:** integrate and rehearse a reviewed transport using local
fake serial/capture streams before requesting admission. That adapter must
also own an overall time cap, stock pin/ABI checks, lease and cleanup. Guest
00 ff and executable-overlay probes, staged ELF hash readbacks, actual FIFO
and slog2 delivery, byte-identical incident extraction, independent loss
verification and same-byte browser import remain target gates. Controller
fixture success is not native acceptance and does not authorize a target boot.
