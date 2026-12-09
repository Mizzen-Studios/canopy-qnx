# Shared QNX host guard — deployment draft, not installed

CANopy's tools/qnx_host_guard.py is the source of truth. Stage one reviewed
standalone executable at **/home/ubuntu/qnx-host/bin/qnx-host-guard**
(mode 0755, Linux with procfs and pidfds, Python 3.10+). All three projects
call this exact path; missing executable or journal is failure, not a reason
to fall back to raw flock.

## Adapter contract

- Wrap the complete transaction:
  `/home/ubuntu/qnx-host/bin/qnx-host-guard run --seconds N --log NEW_PRIVATE_LOG -- COMMAND ARG...`.
  N is 1–1800. The log must not exist; it is created mode 0600. Stdin is
  closed. No inherited lease fd. 75 means refusal, 76 guardian loss or no
  terminal proof, 124 deadline, 125 interruption/exec failure/residual children.
  Avoid colliding payload statuses and verify the durable terminal verdict.
- Each direct worker calls the same executable with `require` immediately
  before launch or SDK enqueue. Do not overwrite QNX_HOST_GUARD_ATTEMPT.
  A matching journal token AND live guardian ancestry are mandatory. Replace
  inherited-fd checks and remove nested raw flock acquisition. Check that
  the host and target queues have no conflicting work under this owner.
  Check-idle is instantaneous diagnosis, not authorization.
- Keep all launching descendants inside the tree. Setsid and double fork
  are tracked; systemd services started via a manager, SSH and other
  out-of-tree dispatch are forbidden. Put resource caps around the complete
  guarded transaction, not between the guardian and worker; preserve exact
  cgroup receipts and existing deadlines. Setsid does not escape cgroup-wide
  kill; if the guardian dies, the durable journal blocks later admissions.
  A process census does not account for persistent jobs. Verify or quarantine
  on-disk queue material before handoff and never retry ambiguous dispatch.
- Guard acquires the existing /home/ubuntu/qnx-host/native-test.lock inode
  and fsyncs an unresolved record in
  /home/ubuntu/qnx-host/lease-guard-v1/guard.json **before** fork.
  A launcher pidfd watches caller death. During teardown a detached subreaper
  gives 0.6 s TERM grace, then escalates within a 5 s absolute reap window.
  Except a known no-dispatch path, only kernel ECHILD after reaping permits
  writing the durable verdict and returning the journal to idle. Uncertainty
  leaves the claim intact. Never unlink/replace the lock.
- The gate protects cooperating trusted same-UID code, not an adversarial
  process or historical raw flock users. Missing, wrong-inode, invalid or
  unresolved journal refuses. No automatic recovery by age, empty PID list,
  successful raw flock, or reboot.

## Coordinated review and installation

1. Freeze all projects; inventory and disable/replace raw admissions,
   historical/copy launchers, operator routes, scheduled jobs, queues and
   active QEMU/SDK/manager processes. Start with the [custody inventory](bbox-lease-custody.md).
2. Hash-verify the one staged executable. Test all three adapters against
   the same disposable lock/journal with inert payloads. Exercise contested
   entry and refusal after guardian death even when raw flock succeeds.
3. Only under approved independently verified quiescence, provision the
   private mode-0700 state directory on durable storage. Open the existing
   canonical inode with no-create/no-follow and take exclusive flock.
   Confirm no process, manager job or queue can start while provisioning.
   Write the mode-0600 initial journal exactly once as
   `{"version":1,"lock":[st_dev,st_ino],"state":"idle"}`; fsync file and
   directory. Never overwrite existing state. The built-in bootstrap command
   is for disposable fixtures only.
4. Verify hash, shared inode and journal, adapter coverage and stale-copy
   retirement before lifting the freeze. Rollback means freeze, not
   reopening raw routes. This draft authorizes no native or SDK launch.

For unresolved state, preserve the claim/logs and keep all entrants frozen.
Same-boot operator PID scans cannot replace the lost authoritative descendant
census. Conservative manual recovery requires a separately authorized cold
reboot, matching the original claim to the old boot and lock inode, positively
reconciling processes, enabled launch paths, manager jobs, queues, sockets
and attempt artifacts across the three projects, and durably archiving the
original claim and reviewed cleanup verdict before replacing the journal
under the original flock. Do not infer cleanup from reboot alone or recreate
missing state. No online recovery command is provided.

## CANopy F1 adapter placement

Current stock F1 is a plan and host rehearsal, not an admitted native runner.
Keep stock argv in tools/bbox_stock_plan.py:launch_argv; perform stock/ELF
pin checks, host and queue census, live serial staging/observation, and owned
cleanup within the guarded tree. The latest local stock admission workspace
contains plans and mock fixtures only. The latest offline SDK chain is
run-after-handoff.sh → owner.sh → launcher.py run; it is past SDK evidence,
not the stock runner. In a reviewed replacement, wrap **before attempt
creation or shared staging** in the outer script; remove fd 9 acquisition
from owner.sh; require ancestry at owner entry and in launcher.py run;
disable launcher.py start and remove nested systemd dispatch. Preserve
caps in the enclosing transaction. The final raw flock probe remains
diagnostic only. Do not route prospective F1 through the SDK builder, the
historical native incident collector, or the bounded_runner.launch transient
service (its manager-spawned worker is outside the guardian tree). This
draft changes neither the native trigger nor C6.

## Host-only evidence

Run `python3 -m unittest tests.test_qnx_host_guard -v`. The five tests use
temporary fixture inodes/state and inert Python children only. They cover
launcher SIGKILL with a live child and adopted setsid grandchild (independent
flock probes held off through full reap), guardian SIGKILL (raw flock free,
cooperating entrant refused), deadline escalation, copied-token refusal,
ordinary status, exec failure, missing journal and inode replacement.
Existing host CI discovery includes them.

## CANopy staging adapter baseline (before recorder extension)

`tools/bbox_stock_runner.py` replaces the plan-only placement above for the
**staging and observation portion** of F1. It uses a synchronous systemd
**scope** around the guard, not a manager-executed service inside it.
The guarded worker measures the populated cgroup and its CPU (100%),
memory (2 GiB), swap (0), pids (64) and nice (at least 15); uses the one
stock argv and frozen image and ELF checks; and directly starts and joins
the serial child. The 1,020-second guard covers preflight through final
census. Exact shell echo, nonce-framed identity, the 896-byte line test,
complete staged file readback, and stability of the original SLM/driver/
io-sock identities are required. Success also requires matching guard
attempt and boot in the durable reaped verdict, the same exit status,
and disappearance of the previously populated scope. A host join is
not evidence of a clean guest shutdown.

The parent must provision the private, reviewed
`/home/ubuntu/qnx-host/canopy-f1-queues.json` queue inventory (a nonempty
JSON list of canonical absolute pending-work directories). Missing,
nonprivate, nonempty or aliased queue data fail closed. The process and
queue checks are read-only point-in-time checks; they do not prove the
freeze, inventory completeness, or that an old manager job cannot start.
The checkout, pinned input files and their parent paths must remain
trusted and frozen through dispatch. The target socket path requires a
sufficiently short receipt parent. Capture requires an already-up local
`vcan1` (not vxcan); no interface configuration or CAN transmission is
performed. Guard and target receipts are private.

The staging-only mode does not execute or arm the recorder and cannot
establish native F1 acceptance. See the recorder extension below.

The active checkout's two old cap wrappers, legacy CAN gate, collector,
and three-run native launcher refuse dispatch. The old bounded-runner
CLI cannot launch, and its library/worker allow only known inert fixture
entry points. Historical source and receipts stay available as evidence,
not operational instructions. The workbench uses an exact non-executable
text copy of its old pinned source, with the same manifest hash. Older
worktrees, local copied launchers, deployed wrappers and queue jobs still
need to be frozen or retired by the coordinator; they were not modified.

Run `python3 -m tests.bbox_guarded_shape` and
`python3 -m tests.bbox_guarded_shape deadline` on Linux with cgroup v2
and a working user manager. Both use a disposable fixture lock/journal
and a local inert serial child. The successful run read back and
independently compared 2, 24,384 and 9,544 bytes. The deadline run returned
124 after the guard reaped the tree. Both had matching durable reaped
verdicts, empty-by-removal scope evidence and a reusable fixture journal.
No QNX boot, SDK start, canonical lock or live shared files were touched.

## Recorder extension — HOST rehearsal only

The recorder adapter now continues the staged transaction when the coordinator
selects recorder mode. Both stock modes require the private one-use admission
file at the coordinator's host root. Its exact JSON keys are version (1), boot
(current boot ID), source (reviewed committed source SHA), receipt (new run
root), ifs, disk, elf_dir (exact canonical paths), and authorize_one_trigger
(true for recorder mode; false for staging only). The guarded worker verifies
the tracked checkout and pinned inputs and moves the file into the private
worker receipt before dispatch. Use the same filesystem for admission and
receipt. A consumed or ambiguous attempt is not authorization to try again.
No shared provisioning or admission file was created for the rehearsal.

The staged recorder must prove clean READY, PID and executable arguments,
FIFO 20 on worker TID 2, idle state, checked ARM against the exact driver
image (the pinned ELF's ctl does a procfs image check), and a PID-bound
arm slog2 row. The capture socket already exists before the sender is allowed.
The controller requires fresh stock SLM/io-sock identity, live streams,
contiguous echo warmup, deadlines, and a quiet handoff before its one
authorized trigger write. Intent is saved before the write; a failed write,
lost ACK or missed window never retries. Capture uses Linux per-socket
timestamps and cumulative drop counters, not guest timestamps.
Completion requires the entire sender run and ordered arm/death/replacement/
recovery slog2, independently confirmed new SLM PID with stable io-sock, and
the separate Node loss verifier on the unchanged capture and incident files.
The receipt still sets native_f1_pass=false. On a future admitted run,
import its exact private incident.json into the two offline desk builds with
tests/incident_pack/bbox-browser.cjs INCIDENT QNX and compare the byte digest
printed by the browser check with acceptance-inputs.json. Do not upload these
receipts or rewrite the JSON.

The new stock-shaped fixture uses real pipes, an AF_UNIX datagram fixture and
inert command interpretation. It observed 2,000 sends and 1,989 echoes, with
exact missing sequences 100–110. The independent verifier accepted the
unchanged readback and capture; both Chromium desk builds imported the same
HOST_SYNTHETIC bytes (SHA-256
de4e8be1506a17c6c60c0d5283371d3d6ca8afefcc4cc2765cbfa061a0646c21).
This verifies neither the target's terminal/tool output format nor actual
FIFO, slog2, process events or CAN behavior. Treat an unexpected native format
as a failed gate; do not weaken the parser or spend a second boot.
