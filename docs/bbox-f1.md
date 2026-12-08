# F1 — bounded CAN black-box gate (native NOT RUN)

F1 source and its host model implement one retained incident per ARM/CLEAR cycle.
There is no automatic kill, restart, escalation, vehicle output or C6 change.
The only TX is the test echo on the isolated QEMU CAN bench; never use this on
a physical or shared CAN bus. SLM owns recovery; an operator controls the test.

## Contract

`canopy.incident/3`, profile `bbox/1`, is an explicit distinct profile, not a
substitute for the historical sealed diagnostic v3. Its closed schema lives in
`tools/incident_pack/bbox.js`. The browser has a separate import control; it
does not check candump or authenticate QNX. The host test uses HOST_SYNTHETIC.
Existing sealed pack age rules and embedded originals are unchanged. This raw
recorder observation has no expiry/current-health assertion; retain it in a
separately hash-bound acceptance receipt, not as a replacement for an old pack.

The ring holds up to 2048 frames (successful test RX/TX echo pairs). On a
watched PID death notification the recorder freezes the ring, drops stale
CAN descriptors and records the first successful test echo after it identifies
the replacement executable. A missing anchor, reused PID, second death of
the replacement before recovery, out-of-order sequence, or 5 s replacement/
recovery timeout cannot produce a valid completed incident. `/dev/canopy/status`
is the control node; latest and /1 hold the same saved observation until CLEAR.
Do not CLEAR while reading. More retained numbered incidents are a campaign task.

Nanosecond CLOCK_MONOTONIC observations are serialized as integer microsecond
offsets from the first retained frame. Despite the field names, `t_kill` and
`t_respawn` are pulse **receipt** times, not the signal syscall or kernel
timestamps. `blackout_us` measures the interval between the receiver's last
successfully echoed pre-trigger RX and first successfully echoed recovery RX.
It includes scheduling, polling and sampling effects. TX is devctl completion;
independent candump must corroborate the actual on-bus echo anchors and every
missing sequence in between. Do not subtract times across host/guest clocks.
No guarantee about other traffic or time outside that finite window.

## Admission and exact build inputs

1. Obtain coordinator admission to the single SDK build slot and shared lease.
   Use the existing licensed SDP 8.0 environment, QNX x86-64 `qcc` variant
   `gcc_ntox86_64`, stock QNX procfs/neutrino/dispatch/iofunc/resmgr/libcan
   headers, slog2 headers/library, and a clean committed checkout. No new SDK,
   login, image build, extra memory/swap or procnto/IFS relink.
2. Set `CAN_SDP_ENV` to the trusted installed `qnxsdp-env.sh` and `CAN_OUT` to a
   nonexistent directory outside the checkout whose parent exists. Run
   `bash tools/build_bbox.sh > "$BUILD_LOG" 2>&1` (log outside Git). This
   builds only canopy-bbox and canopy-bbox-ctl, prints source SHA, SHA-256 and
   lengths, and treats incompatible pointer types as errors. Any offline queue
   recipe invoking qcc directly must retain the same diagnostic flag. Record ELF class, machine, interpreter and NEEDED with readelf;
   compare with libraries in the exact target IFS. Keep binaries private.
3. Reap the SDK VM, release its slot, and obtain separate target admission.
   Use the existing hash-pinned SLM/libcan IFS and disk with a disposable
   snapshot overlay, isolated vcan/Kvaser route, procfs, slogger2, serial shell,
   permissions for process event subscription, target PID inspection, pathname
   attach, CAN devices and FIFO priority 20. Proven baseline: the existing
   Dec 8 recording route used capped TCG. Keep host ~2 GiB, guest 512 MiB /
   one vCPU and the existing caps; no concurrent SDK/target. None of these
   prerequisites have been exercised by F1 yet.

## No-relink transfer / one-boot acceptance

- Start from the bound IFS and disk unchanged. On serial, verify an executable
  writable guest directory on the disposable overlay. Probe the on-image
  receiver and readback on a tiny known byte sequence (including NUL, 0xff)
  before staging either ELF. Prefer existing base64 decoding if proven;
  otherwise verify shell builtin `printf '%b' '\0000\0377'` yields exactly
  `00 ff` before using short, individually acknowledged octal chunks. Never
  paste arbitrary shell text or use new guest tools. Check `wc -c` and
  SHA-256 for each ELF. If no guest hash tool, read back via existing `od -An
  -v -tx1`, strictly decode the complete bounded hex transcript on the host
  and compare byte count/hash there before `chmod` or execution. Stop on any
  transfer, ABI or mount mismatch; do not fall back to mkifs.
- Start bbox with the exact absolute driver image path confirmed via procfs.
  Check READY, status, slog2, registered event delivery and actual FIFO setup;
  arm against the SLM-owned PID with `canopy-bbox-ctl arm PID`. Do not run
  competing guest candump/cansend on those endpoints.
- On the dedicated Linux vcan interface start `candump -L -d IFACE,123:7FF,124:7FF`
  to a raw log before `python3 tools/bbox_send.py IFACE --count 2000`. Keep
  stderr separately and reject capture drops. Require uninterrupted stimulus
  completion and verified pre-kill echo warmup. Trigger exactly one authorized
  SLM driver SIGKILL, then wait for incident status ready. Save original /1
  bytes, raw serial/slog2, host candump and sender receipts. Never splice logs.
- Run `node tools/incident_pack/verify_bbox.js INCIDENT CANDUMP IFACE`. The
  verifier rejects absent sends inside the window, reordered/duplicate rows,
  missing anchors and any disagreement with the exact missing sequence list.
  Import those same incident bytes via the desk's bbox control.
- Preserve source/ELF/IFS/disk, serial, candump, sender, verifier and incident
  digests in the acceptance record with actual commands and any failure.
  A host JSON PASS alone is not native acceptance. Stop/reap guest, capture
  process and sender; release shared lease. No second run without coordination.
