# Dated project history

Archived README narrative through 20 November 2026. Historical counts, private-state instructions and native outcomes describe their own checkpoints, not current status. See [current judge entry](../README.md). No raw receipts were rewritten.

# CANopy — reusable QNX incident recorder and workbench

**Watch the [15 November live demo](https://youtu.be/f0yBRgMJvfk) (narrated, 2:42).** The [accepted live run and evidence](../docs/acceptance/recording-20261115d/RESULT.md) show QNX 8, SLM-managed driver start, kill/restart with a new PID, independent ordered byte-exact **100 RX / 100 TX**, and the fresh incident pack inspected in the host-side desk.

**Demo in QEMU; not a safety or latency claim.** The narrated video is public; the source, guides and evidence are linked here. Repository visibility is managed separately by the owner.

## Start here

- **Watch:** [public narrated video](https://youtu.be/f0yBRgMJvfk); [publication note](../docs/acceptance/recording-20261115d/PUBLICATION.md).
- **Inspect:** [local incident desk](../web/incident-pack/index.html). It opens a bundled example pack; import the fresh 15 November pack to inspect that run. The desk is a host-side viewer, not a live QNX connection.
- **Evidence:** [15 November result](../docs/acceptance/recording-20261115d/RESULT.md) and [verified silent draft replacement](../docs/acceptance/recording-20261115d/draft-replacement.json). The published narrated video is a separate owner-supplied artifact; its 2:42 duration does not replace the silent recording's 161-second hash/size record.
- **Collect your own:** [native recorder guide](../docs/native-recorder.md) and [pack contract / CLI](../docs/incident-pack.md). Existing licensed SDP/BSP and external images are required; no SDK, licence or image is shipped.

## Current scope and limits

The bounded QNX libcan/SLM recording and fresh-pack host viewer journey completed on 15 November using the frozen guest binaries/image. That run does not promote the newer **guest_query native runtime: NOT_RUN** gate: qcc ELF build passed, but the new image route remains blocked by the recorded mkifs kernel-relink OOM. [Guest-query blocker](../docs/acceptance/query-retry-20261110/NOTES.md).

**C6 FAIL / STOPPED. SSH and SocketCAN UNVERIFIED for current recorder packs.** Pathname policy remains BLOCKED. There is no safety, timing, continuous-availability, full-platform-health or physical-hardware claim. The separate historical SSH receipt does not transfer to the 15 November pack. Collector origin labels and hashes provide cooperative integrity, not attestation.

Supported build topology remains licensed SDK guest → STOP/REAP → sole capped host QEMU; no concurrent guests. The [15 November result](../docs/acceptance/recording-20261115d/RESULT.md) records that run's exact caps, frozen bindings and cleanup, not a guarantee of current host readiness. This documentation change runs no QEMU and authorizes no new native work.

## Capture → import → query → inspect evidence

Use the [native recorder](../docs/native-recorder.md) for a bounded QNX SLM/libcan incident, then import that exact pack in the [local incident desk](../web/incident-pack/index.html). Query interruption/recovery and inspect raw evidence. No server, upload or browser command execution. Default strict validation rejects stale packs. Explicit historical analysis keeps expired, otherwise valid saved observations inspectable as HISTORICAL / NOT CURRENT; missing/corrupt/mixed/incompatible packs remain UNKNOWN in every mode. Original pack bytes, dates and seals are never refreshed. [Historical-analysis acceptance](../docs/acceptance/historical-analysis-20261119/RESULT.md).

The [8 November source-bound recorder capture](../docs/acceptance/native-recorder-20261108/NOTES.md) retains its finite slog2 and co-located observer-control evidence. The [15 November live recording](../docs/acceptance/recording-20261115d/RESULT.md) is the later restart/traffic/fresh-pack journey; neither receipt silently expands the other's scope. [Earlier dry script](../docs/proof-capture/SCRIPT.md) is historical preparation, not the completed screencast.

## History — November 12 admission gate

**Nov12 admission BLOCKED:** requested SDK768MiB was not admitted under unchanged1GiB host cap: full-RAM reserve plus measured overhead left52.71MiB, below64MiB safety reserve; later shutdown sample projected1363.03MiB before reserve (cache included, not an irreducible minimum). No build queued or new native run. [Measured receipt](../docs/acceptance/admission-20261112/receipt.json). SSH UNVERIFIED; lease free, no guest. No cap raise/swap/media; stop pending review.

## History — 10 November guest_query native gate BLOCKED

The new explicit Neutrino ChannelCreate/MsgSend/MsgReceive guest query face has **qcc ELF build PASS** at source2879bf8848daffca66fabb4a6a7d5e96d2141a5a, not native runtime PASS. The one low-memory retry reached **BLOCKED_MKIFS_PROCNT0_LINK_OOM**: mkifs relinking existing procnto-smp-instr exhausted the unchanged512MiB guest; IFS stayed empty. [Precise measured receipt](../docs/acceptance/query-retry-20261110/receipt.json), [commands, resident census and logs](../docs/acceptance/query-retry-20261110/NOTES.md); [first preserved failure](../docs/acceptance/query-20261110/receipt.json).

At this 10 November checkpoint, the new query/recorder/SSH native journey was **NOT_RUN**; **SSH UNVERIFIED**. Same-pack guest-query/slog2 adapter and desk changes have host tests only (Python132PASS/8SKIP; Node70PASS), including corrupt/mixed/missing/wrong-origin UNKNOWN cases; no new native pack or browser runtime acceptance at that checkpoint. **native_rerun:false**. Original Nov8 native source/ELF/IFS/disk bindings and recorded scoped PASS remain unchanged and do not transfer to the new source. Historical host-sim/doctor/C6 are out of scope; C6 STOPPED, SocketCAN UNVERIFIED, pathname policy BLOCKED. No APS, safety, timing or continuous-availability claim.

Split-host remains the only supported topology: licensed SDK guest build → STOP/REAP → sole capped HOST QEMU. New-source route is blocked before that barrier; no native retry or repair is scheduled. Canonical caps and no-swap limit unchanged. At that checkpoint the repository was private, recorded:false, with no media or public action authorized. These were dated freeze instructions, superseded by the separately authorized 15 November recording.


**Historical desk milestone: [native-first incident desk](../web/incident-pack/index.html).** It opens the original recorded QNX v2 pack locally. Query killed/recovery/survivors/isolation, inspect raw/control evidence, export/reset or import your own QNX pack. HOST simulation is a secondary NOT QNX route. This saved capture is not native PASS at the current tip, a live connection, or new SSH continuity.

## Historical private product freeze — 9 November 2026

The native recorder has **scoped recorded PASS** for the bound Nov8 SLM/libcan capture: driver kill/restart, independent ordered byte-exact100RX/100TX, finite slog2 and the co-located control. [Original capture and bindings](../docs/acceptance/native-recorder-20261108/NOTES.md). **SSH UNVERIFIED for current recorder packs**; the separate historical SSH receipt does not transfer. The native-first desk is host/browser evidence against that saved capture: **native_rerun:false**, not current-tip native PASS. [Desk receipt](../docs/acceptance/native-first-20261108/receipt.json).

The 9 November freeze was documentation-only; no new recorder/collector/desk feature or QEMU run. C6 STOPPED, SocketCAN UNVERIFIED; at that checkpoint no recording, publication, deployment or spend was authorized. Independent review was the next gate.

## Historical recorded experiment — separate from new capture

Historical [claim-to-receipt review](../REVIEW.md): historical source/build gaps remain UNVERIFIED.

Actual [desktop/mobile Chromium validation](../docs/acceptance/browser-20261107/NOTES.md): missing/corrupt/mixed → UNKNOWN; recorded native labels remain separate from simulation. That browser milestone records host suite **126 passed / 8 skipped** at its own pinned revision; later host receipts are chronological, not new native acceptance.

Historical evidence workbench for a bounded **native QNX libcan + SLM experiment**.
The historical recorded journey is: positively identified CAN PID killed → new CAN PID →
100 RX + 100 TX ordered byte-exact post-restart traffic, while the **same
authenticated SSH connection** continued and main io-sock PID stayed unchanged.
See the canonical [capability ledger](../docs/capabilities.md) and
[raw run receipt](../docs/acceptance/slm-continuity-20261107/receipt.json).

**observed in this QEMU run · app budget, not a QNX benchmark**.
The recorded windows include a fixed3-second settle; they are not restart latency.
No continuous CAN availability, physical-safety, certification, QNX benchmark,
production isolation or clock-aligned causal timing claim is made.

**Native C6 FAIL / STOPPED.** Its FIFO20/timer-pulse execution did not establish
functional acceptance:850 TX attempts versus one captured heartbeat.
[Failure evidence](../docs/acceptance/safestop-focused-failure-20261107/README.md)
is retained. No retry or new heartbeat/safety work is authorized.
**SocketCAN remains BLOCKED / UNVERIFIED** on matching module/board ABI;
libcan receipts are not SocketCAN acceptance. QPP remains unverified.

## Separate evidence journeys

- **Bring your own pack:** open the local [interactive incident desk](../web/incident-pack/index.html); import, validate, query, reset and export without a server or SDK. [Schema, CLI and native adapter contract](../docs/incident-pack.md). HOST fixtures are synthetic; QNX labels are collector declarations, not attestation. The pinned viewer below is unchanged.

- Recorded native incident: [SLM/SSH receipt](../docs/acceptance/slm-continuity-20261107/receipt.json),
  [read-only workbench](../docs/workbench/index.html),
  [strict viewer verifier](../tools/incident_workbench.py). See [workflow and limits](../docs/incident-workbench.md).
- Host simulation: [offline replay](../docs/replay/index.html), deterministic
  director, Linux vcan actuator models, DBC/VSS mapping and pilot/C export.
  These never become QNX proof and are not the product's safety claim.
- [Experimental SocketCAN demo](../docs/socketcan-demo.md): cross-build and host
  Linux tests only; does not resolve the native ABI gate.

## Historical host regression / simulation — out of scope

Host simulation, doctor/preflight and stopped C6 material below is historical supporting context, not the current incident-recorder product or an instruction to resume it. Host unit tests remain regression checks, not QNX proof.

### Host regression commands

Python 3.10+, Git, and Node.js 22+ for JavaScript replay contract tests;
no pip/npm packages, SDK, root or network needed:

~~~sh
python3 -m unittest discover -s tests -v
./scripts/check-no-sdk.sh
python3 -m canopy_host.sim --scenario drop --seed 7
~~~

Other scenarios: bad-crc, frozen, obstacle, stale, pilot. JSONL goes to stdout;
each row explicitly identifies host deterministic simulation, NOT QNX. Time is
logical integer milliseconds, never measured latency. Seed controls initial
speed; same seed/scenario produces identical records. CI runs host models,
replay contracts and artifact negative tests only.

## Offline replay dashboard

Open docs/replay/index.html directly in a browser; no server, ports, network,
fonts or dependencies. It includes the deterministic hero/seed-7 fixture from
docs/replay/run.jsonl. Play/pause, reset, scrub, event-jump, inspect and keyboard
controls work offline. Record and export a validated host hero:

~~~sh
./canopy record --script hero --seed 7 --host-sim --output run.jsonl
./canopy replay run.jsonl --output replay.html
~~~

The older single-fault sim JSONL is a different model schema, not a replay import.
See [record/replay workflow](../docs/replay/workflow.md) for provenance and validation.

A-E panels preserve the imported source: HOST SIMULATION or HOST VCAN, always
NOT QNX. Guest SSH/PIDs/driver stats remain explicitly unavailable. The timeline
shows logical or measured host watchdog states, never QNX restart duration.
Files must match the separate strict simulation/live schema, have increasing
time, and stay below 2 MB / 10000 rows.
Invalid files leave the previous replay intact. No data is uploaded.
See docs/dashboard-design.md and docs/replay/verification.md.

## Historical host-only two-layer model (not native safety)

- Classic CAN ID 0x200, four bytes: state, brake percentage, low-nibble
  alive counter (upper nibble must be zero), CRC. CRC-8/SAE-J1850
  (poly 0x1d, init/xorout 0xff, no reflection) covers ID bytes 02 00 then
  state/brake/counter. Known-answer check: 123456789 -> 0x4b.
  E2E-style detection only; **not AUTOSAR conformance or authentication**.
- Actuator independently asserts 100% brake and hazards at >=100 ms since
  last accepted frame. Constant model deceleration is 4 m/s² at full brake;
  this is an illustrative controlled-stop model, not validated vehicle physics.
  Integration splits at the timeout even if the next scheduler call is late.
- Bad CRC, malformed fields, wrong ID, frozen, backward and skipped counters
  never refresh that deadline. Exact +1 modulo 16 is required while active.
  Timeout recovery requires ten consecutive SAFE_STOP frames with fresh counters;
  the first may establish a new counter baseline but cannot repeat the last one.
  DRIVE cannot re-arm a timed-out actuator. Restart and wrap ambiguity remains:
  a four-bit counter is not replay protection against an adversary.
- Safestop starts latched. Signal ages >30 ms, obstacle <=5 m, nonfinite values,
  pilot request outside 0..20 m/s, or cycle gap >20 ms latch stop. These are
  **application model parameters**, not measurements or validated limits.
  Only ten fresh healthy cycles release the latch. Cycle ten still emits full
  SAFE_STOP for actuator synchronization; subsequent fresh cycles reduce brake
  by 10 percentage points per cycle. Pilot has no latch-clear API.
- Pure model tests run in one process. The [live host runtime](../docs/host-runtime.md)
  separately schedules the actuator and sender on Linux vcan; exact owned-child
  SIGSTOP/SIGKILL tests verify independent timeout behavior. This is not a QNX
  driver-kill, microkernel isolation, scheduling guarantee or physical watchdog.

### Evidence map

| Model behavior | Implementation | Verification |
| --- | --- | --- |
| CRC, ctr4, strict fields | canopy_host/protocol.py | tests/test_safety.py |
| Actuator timeout and stop integration | canopy_host/safety.py:Actuator | boundary, delayed tick, corruption/freeze tests |
| Latch, pilot veto, recovery | canopy_host/safety.py:Safestop | ten-cycle, faults, ramp tests |
| Deterministic faults | canopy_host/sim.py | six scenarios; assert active before fault and stopped after |
| Classic SocketCAN + independent processes | canopy_host/socketcan.py, runtime.py | seven actual Linux vcan fault scenarios; docs/host-runtime.md |
| DBC/VSS signal mapping | canopy_host/vss.py | golden vectors and exhaustive host codec inputs |
| Learned pilot + C export | canopy_host/pilot.py, ai/ | held-out synthetic data and C/Python parity; docs/pilot.md |
| Hero director and offline record | canopy_host/director.py, record.py | deterministic bytes and Chromium interaction tests |
| No-SDK hygiene | scripts/check-no-sdk.sh | staged/deleted blob, binary, path, symlink negative tests |

## Historical optional Linux vcan transport — out of scope

SocketCAN(interface='vcan0') is a standard-library transport adapter for an
**already configured** Linux CAN interface. It never loads modules, creates
interfaces or requires python-can. send/receive use classic standard CAN only;
extended, RTR, error and invalid-length frames reject. Callers must schedule
Actuator.advance from a monotonic clock even when receive returns None.
The integrated live actuator fault runner is available:

~~~sh
sudo ./scripts/setup-vcan.sh vcan0
python3 -m canopy_host.runtime_runner --output /path/outside/repo/new-run
~~~

The dated host setup records can-utils and vcan0 UP (not current readiness). Three 100-frame host runs
were byte-exact; seven live fault scenarios passed. These are HOST VCAN results,
not QNX CAN acceptance. See [host setup](../docs/host-vcan-setup.md),
[fail-safe runtime](../docs/host-runtime.md), [VSS mapping](../docs/vss-mapping.md),
[QPP integration boundary](../docs/vss-qpp-integration.md) and [pilot](../docs/pilot.md).

## Environment and unverified gates

Owner-approved platform: **the existing Ubuntu 24.04 ARM64 VM running an
x86_64 QNX guest under QEMU TCG, explicitly without KVM**. An x86_64 KVM host
is not a prerequisite. This supersedes the original plan's KVM-only preflight.
Developed with Python 3.12.3. The recorded host QEMU was 8.2.2; doctor queries the
installed binary rather than assuming its devices. Licensed SDP8 is installed in
an external private x86 Linux guest; actual qcc builds and native QNX libcan/SLM
experiments are recorded. QSTI provenance, SocketCAN module/board ABI, secpol
and QPP runtime remain unverified. No SDK, licence, binary or image is distributed.
The [capability ledger](../docs/capabilities.md), not host doctor output, records
observed capability scope. No QNX evaluation/performance result is published.

## Historical doctor/preflight — out of scope

~~~sh
./canopy doctor          # historical diagnostic example; current readiness not asserted
./canopy doctor --json   # historical schema example; not native acceptance
./canopy up              # explicit blocked result; no guest started
~~~

Doctor probes QEMU version and help for TCG, edu, edu.dma_mask, kvaser_pci and
can-host-socketcan; x86_64 Linux user-emulator version and binfmt registration;
ip/candump/cansend/cangen; existing vcan interfaces and optional module metadata.
No /dev/kvm is fine. Binfmt is advisory because explicit qemu-x86_64-static
invocation is possible; neither route is SDK execution evidence. Probes have a
five-second timeout each. No modules/interfaces, packages or system settings are
changed, and no guest starts. Help-advertised support is not device execution.

For future external SDK setup, supply these environment variables:

- QNX_HOST and QNX_TARGET: existing external SDK directories.
- CANOPY_QNX_ENV: external nonempty qnxsdp-env.sh file (never sourced by doctor).
- CANOPY_QSTI_IMAGE: external nonempty guest image (never opened or booted).

Paths resolving inside this repository are rejected, including symlinks into it.
Only presence/type is checked; no SDK files are read, downloaded or executed.
An arbitrary nonempty file does **not** prove a valid QSTI/SDP version.

JSON separates host_ready, qnx_prerequisites_ready, qnx_accepted and overall_ready.
Host readiness includes configured vcan and can-utils for the planned CAN path;
QEMU availability alone is not a ready CAN lab. For this legacy host doctor, live acceptance
is always NOT RUN and overall_ready is always false, even with all external
paths present. Exit 1 is intentional, not a crash; invalid CLI usage exits 2.
The SDK-independent host tests and offline dashboard remain usable independently.
This doctor does not consume historical native receipts or launch target acceptance.

## Repository hygiene and licence

Apache-2.0; original host implementation, no GPL code copied. No SDK files,
images, archives or compiled artifacts belong here. .gitignore prevents common
accidents, while check-no-sdk.sh inspects Git index blobs AND the entire current
worktree, including ignored artifacts. It rejects recognized paths, signatures,
symlinks, binary/archive contents and oversized files. Python cache directories
are ignored only in the worktree; tracked bytecode still fails. This heuristic
is not proof of provenance, an arbitrary SDK detector, or a substitute for review.
Keep SDK installations outside the repository. CI requires no SDK access.

Prior art we learned from: Deniz-Eren/dev-can-linux (GPL-2.0, libcan ports incl. kvaser_pci), stappdev/qnxCAN1000, NikhilGogu/qnx-ctucanfd (libcan CAN FD driver for ctucan_pci with supervised restart). CANopy is an evidence-bound recorded libcan/SLM incident workbench. SocketCAN remains blocked/unverified; the historical vehicle fail-safe lane is C6 FAIL/stopped, not current positioning or a validated capability.

That credit describes design intent, not implemented target support. This
milestone was written from the supplied plan without copying rival source.
The earlier milestone did not authorize Pages, publication, upstream PRs, video, submission or contact. The 15 November video was separately authorized and is now public; no Pages deployment, submission or upstream PR is part of this documentation update.


---

## Archived STATUS ledger through 20 November 2026

# Current evidence and limits — 20 November 2026

## Status — 20 November 2026

| Area | Evidence-backed state |
|---|---|
| Repository | PUBLIC; older private/visibility-pending wording is stale. No visibility change performed here. |
| HOST regression | Python: 166 tests, 158 passed / 8 skipped; Node: 182 passed. Not native acceptance. |
| Items 1+2 | Original freeze 4c9413e8 retained; later explicitly authorized shared transport, [timeline/viewer](acceptance/timeline-20261120/RESULT.md) and [CLI display exceptions](CLI-HELP-EXCEPTION.md) are separate HOST changes, not a native reacceptance. |
| New recording | HOLD; latest attempts failed, no new success/video. Later shared transport work is HOST-only; append2 does not change that helper or authorize another recording. |
| Native limits | C6 FAIL / STOPPED; guest_query native NOT_RUN; SSH / SocketCAN UNVERIFIED. |


Earlier status narrative follows; dated receipts retain their original scope.

# Current status — 15 November 2026

**Live recording complete and accepted. [Narrated video public](https://youtu.be/f0yBRgMJvfk) (2:42).** [15 November evidence](acceptance/recording-20261115d/RESULT.md): QNX uname, SLM start and driver restart368658→421906, independent ordered byte-exact100RX/100TX PASS, fresh-pack host Incident desk with four OBSERVED answers and corrupt-pack UNKNOWN. The silent 161-second source video was verified and replaced on the draft release; [unchanged replacement record](acceptance/recording-20261115d/draft-replacement.json) and [publication note](acceptance/recording-20261115d/PUBLICATION.md).

**Public repository handoff:** documentation is ready for the owner-managed public release. The video is already public; this commit does not change repository visibility.

**Limits unchanged:** guest_query native **NOT_RUN** (compile-only PASS; image build blocked), **C6 FAIL / STOPPED**, SSH and SocketCAN **UNVERIFIED**, pathname policy BLOCKED. Frozen guest product binaries/image unchanged. **Demo in QEMU; not a safety or latency claim.** No continuous availability or platform-health claim.

This commit is documentation/text only: no QEMU, SDK, licence work, new recording or C6 changes. Prior failures, raw captures, source/ELF/image pins and draft-replacement.json remain intact.

## Historical chronology — 7–12 November, not current freeze instructions

Everything below is preserved as dated history. Old private/recorded:false/no-publication gates describe those checkpoints and were superseded only for the separately authorized 15 November recording and owner publication. They do not prohibit viewing the public video, grant new execution permission or promote guest_query/C6/SSH/SocketCAN acceptance.

**Nov12 admission BLOCKED:** requested SDK768MiB was not admitted under unchanged1GiB host cap: full-RAM reserve plus measured overhead left52.71MiB, below64MiB safety reserve; later shutdown sample projected1363.03MiB before reserve (cache included, not an irreducible minimum). No build queued or new native run. [Measured receipt](acceptance/admission-20261112/receipt.json). SSH UNVERIFIED; lease free, no guest. No cap raise/swap/media; stop pending review.


## Historical 10 November features wave — native gate BLOCKED

The new explicit Neutrino ChannelCreate/MsgSend/MsgReceive guest query face has **qcc ELF build PASS** at source2879bf8848daffca66fabb4a6a7d5e96d2141a5a, not native runtime PASS. The one low-memory retry reached **BLOCKED_MKIFS_PROCNT0_LINK_OOM**: mkifs relinking existing procnto-smp-instr exhausted the unchanged512MiB guest; IFS stayed empty. [Precise measured receipt](acceptance/query-retry-20261110/receipt.json), [commands, resident census and logs](acceptance/query-retry-20261110/NOTES.md); [first preserved failure](acceptance/query-20261110/receipt.json).

New query/recorder/SSH native journey **NOT_RUN**; **SSH UNVERIFIED**. Same-pack guest-query/slog2 adapter and desk changes have host tests only (Python132PASS/8SKIP; Node70PASS), including corrupt/mixed/missing/wrong-origin UNKNOWN cases; no new native pack or browser runtime acceptance. **native_rerun:false**. Original Nov8 native source/ELF/IFS/disk bindings and recorded scoped PASS remain unchanged and do not transfer to the new source. Historical host-sim/doctor/C6 are out of scope; C6 STOPPED, SocketCAN UNVERIFIED, pathname policy BLOCKED. No APS, safety, timing or continuous-availability claim.

Split-host remains the only supported topology: licensed SDK guest build → STOP/REAP → sole capped HOST QEMU. New-source route is blocked before that barrier; no native retry or repair is scheduled. Canonical caps and no-swap limit unchanged. Private £0; recorded:false; no media or public action. Stop for independent review.


## Historical Nov9 freeze — scoped evidence, no new execution

Native recorder: **scoped recorded PASS** at the original [Nov8 capture bindings](acceptance/native-recorder-20261108/NOTES.md), covering SLM driver restart, independent ordered byte-exact100RX/100TX, finite slog2 and co-located death control. **SSH UNVERIFIED for these recorder packs**; the separate historical authenticated-stream receipt below is not new-pack proof. Native-first desk: host/browser PASS against saved native evidence, **native_rerun:false**, with [original host receipt](acceptance/native-first-20261108/receipt.json). No tip-native acceptance or current live connection claim.

Nov9 changes are docs-only. Recorder, collector, desk code and original capture bytes unchanged. C6 STOPPED; SocketCAN UNVERIFIED; no recording, publication, deployment or spend. Freeze and wait for independent review; no further work scheduled.

## Historical council gap closure — 8 November 2026, host-only native-first desk

The cold desk now opens the unchanged [recorded native v2 pack](acceptance/control-fix-20261108/incident.json), not a HOST simulation. Four bounded queries link actual CAN observations, explicit co-located control, full raw serial/traffic and original source/build/image/disk bindings. Original FRESH_QNX means fresh at collection, not current-tip native acceptance. Shared serial is multi-product: EDU entries do not substitute for CAN observations. No new native run or new SSH continuity claim.

Native import is primary; HOST simulation requires an explicit secondary origin route. Missing/corrupt/mixed/stale/v1/incompatible or wrong-origin inputs fail UNKNOWN; known HOST/native collector contradictions are rejected. Compatible producer declarations can still be forged: cooperative hash binding is not attestation. Native recorder/collector executable components and original raw captures are unchanged; native_rerun:false.

Council reported its own browser attempt BLOCKED before any journeys executed. It was not a product failure or a parent-browser result. Our actual host Chromium journeys and negative fixtures are separate receipts. No effort spent diagnosing the council machine. C6 STOPPED, SocketCAN UNVERIFIED, recorded:false; all private.

## Historical upgrade — 8 November 2026, implemented; scoped verification complete, council gate pending

Olly approved the substantive [upgrade package](upgrade-acceptance-20261108.md); the earlier feature-freeze statements below are preserved history, not the current instruction. Previous independent acceptance remains conditional and does not transfer to these new features.

[Fresh prerequisite receipts](acceptance/prereq-20261108/NOTES.md): same-ELF IO ability deny/allow in separate runs, bounded structured slog2 capture and actual co-located observer death/separate recorder survival were observed in the bound QEMU run. **Pathname policy BLOCKED**: installed tools alone do not establish attach/connect enforcement or loaded policy identities. Ability control is not /dev path policy or least-privilege proof.

The [BYO incident desk](incident-pack.md) imports, validates and queries new bounded packs locally. Functional fixtures remain HOST_SIMULATION. The [reusable native recorder](native-recorder.md) now has a [fresh source-bound capture](acceptance/native-recorder-20261108/NOTES.md): SLM-managed driver kill/restart and independent ordered byte-exact100RX100TX plus finite slog2 capture and actual co-located death control. [Control integrity fixes](acceptance/control-fix-20261108/NOTES.md) now require schema v2, two distinct co-located members, shared process/generation, bound termination observations and a separate survivor. The preserved v1 pack now returns UNKNOWN; the separately derived v2 pack binds the unchanged raw native evidence. Independent focused recheck PASS for all four assigned integrity findings; [final host verification and chronology](acceptance/final-upgrade-20261108/NOTES.md) records exact tested revisions. This is not new council acceptance or a full audit. Imported origin labels remain collector declarations, not attestation. Historical viewer and native evidence are separate. SSH verdict is unsupported in the current v2 importer.

C6/native safety STOPPED; SocketCAN UNVERIFIED. No heartbeat, actuation, recording, publication or deployment. recorded:false. Videos remain deferred until all features and final verification, with the separate recording gate preserved. sshd internal cause UNVERIFIED; no platform-health, safety, timing or continuous-availability claim.

## Preserved prior review and milestone history

**Historical / out of scope:** host-simulation, doctor/readiness diagnostics, vehicle-model and C6 material below is archive context, not the current incident-recorder product or an instruction to resume it. C6 FAIL / STOPPED. Current recorder SSH UNVERIFIED. No native execution or recording is authorized by this page.


## Historical 9 November priority — 17:28 UTC timing correction

Finish supported onboarding and product/evidence consistency, then verify completed revisions and return for independent gate. Videos are deferred to the end after final freeze+finalverification+independentgate and separate Olly OK; capture is not the next blocker. Existing dry checklist parked without script polishing. Native scope remains frozen; C6STOPPED. [Gate order](readiness-gate.md).

## Preserved scoped evidence chronology

Private [claim-to-receipt review](../REVIEW.md): this is historical evidence, not a fresh native run.

Actual [desktop/mobile Chromium validation](acceptance/browser-20261107/NOTES.md): missing/corrupt/mixed → UNKNOWN; recorded native labels remain separate from simulation. Host suite **126 passed / 8 skipped**. No fresh native acceptance.

## Historical direction — council approval, 7 November 2026

Canonical [capability ledger](capabilities.md) separates host simulation,
recorded native libcan/SLM PASS, SocketCAN UNVERIFIED and C6 FAIL/stopped.
Recorded incident receipts are the hero; no native vehicle-safety positioning.
C6 remains STOPPED: no automatic retries, heartbeat work or renamed safety lane.
Read-only evidence-bound incident viewer implemented at f3b4fb0; parent verifier
and six corruption/HTML tests PASS. This is generation-time recorded evidence,
not fresh QNX execution or historical driver source attestation. Historical receipts below remain preserved, not fresh runs.


**Historical capture PASS (not rerun in this review): three native libcan byte-exact runs and three native SLM managed-process restarts.**

- CAN runs1–3:100/100RX and100/100TX each, ordered ID/DLC/eight-byte exact with independently captured host traffic. Preserved in [native CAN evidence](acceptance/native-can-20261106/summary.json); parent offline recheckPASS. This is the libcan fallback, NOT an accepted io-sock SocketCAN ABI/C2 gate.
- Fresh dedicated SLM image parsed the original config and started the managed libcan CAN service. Exact observed PIDs were checked before each kill:278546→323602→434194→520210. All three restarted and /dev/can0/rx0 was present afterward. Mainio-sock PID163853 stayed unchanged in each before/after snapshot.
- Observation windows3.3863/3.3168/3.4429seconds include a fixed3-second settle. These are **observed in this QEMU run · app budget, not a QNX benchmark**; not exact restart latency or evidence of service availability at every instant.
- [Native SLM receipt](acceptance/slm-20261107/receipt.json), [serial](acceptance/slm-20261107/serial.txt), [exact VM-specific controller](acceptance/slm-20261107/controller.py). Controller refuses missing caps, takes a local exclusive lock, kills only the positively observed managed CAN PID in its own fresh image, and stops/reaps only its own QEMU.
- Effective cgroup100%CPU/1GiB,nice15; guest1vCPU/512MiB. Native guests serialized. No shared Gateway restart.

EarlyC6 host-vcan fault tests, C/Python parity and source-bound SDP x86 compile-only evidence remain recorded in [safestop](safestop-early.md). Native timer-pulse/FIFO/CAN runtime acceptance is not claimed.

## Follow-up 11: post-restart traffic and native preparation

Three additional managed-process kills now each have 100 RX + 100 TX ordered
ID/DLC/payload exact against independent host capture. Main io-sock PID163853
stayed unchanged. [Receipt](acceptance/slm-traffic-20261107/receipt.json)
and all three frame arrays are preserved; offline corruption tests reject bad
bytes/order/count/PID/cap receipts. Evidence2b9be8c; verifiera093d13.
These are **observed in this QEMU run · app budget, not a QNX benchmark**.

**C3 requested libcan close-out PASS:** a further three kills each passed
100 RX +100 TX exact AND the same authenticated SSH connection kept streaming.
[Receipt](acceptance/slm-continuity-20261107/receipt.json), client/server
authentication logs, raw serial, controller and all six frame arrays are saved;
evidence568ea6a. CAN PIDs626715→778263→2764823→4743191; main io-sock163853
unchanged; same host SSH client126654, contiguous counters0..96. Largest
observed tick gap1.385132s. Windows3.403986/3.377878/3.431113s include a fixed
3s settle, NOT pure restart latency. **Observed in this QEMU run · app budget,
not a QNX benchmark.**

Prerequisites actually discovered: missing SSH session/auth helpers were staged
from the installed SDK externally; main io-sock was attached to IRQ10 despite
PCI reporting11. Before the kills, virtio PIRQ-C and Kvaser PIRQ-D were routed
to the observed IRQ10; virtio used vectors=0, and IPv4 was configured. Earlier
network/banner failures and an unbounded remote-shell PATH mistake are NOT
counted as acceptance. The final bounded stream uses /proc/boot/sleep.

C6 strict actual qcc compile/link PASS ([receipt](acceptance/safestop-build-20261107/receipt.json));
native FIFO/pulse/actuator runtime attempt FAILED; lane stopped after the focused
attempt below. SDK/native guests stopped/reaped. Effective caps remained
CPU100%,1GiB,nice15,1vCPU/512MiB.

## Historical unverified gates at that checkpoint

Full SocketCAN C2/C3 requires matching x86_64 module/board ABI. Identity-safe production supervision, rolling-window/manual-latch limits, least privilege and robust failure injection are not established by the restart smoke. The separate authenticated stream above—not PID snapshots—proves the bounded SSH observation. No full C3 policy acceptance is claimed.

C6 lane stopped; SDK, C3 and C6 guests stopped/reaped; lease free. Both repos private. SDK/licenses/headers/libs/images/binaries/QSC/secrets remain external. No publication, contacts, paid resources or upstream PRs.

## C6 failure recovery

**Runtime gate UNVERIFIED / last execution FAIL:**850 native TX attempts versus one host0x200 heartbeat; all SAFE_STOP, no fresh sensors. Evidence:docs/acceptance/safestop-failure-20261107. **observed in this QEMU run · app budget, not a QNX benchmark**. Guest stopped/reaped; at this historical checkpoint one focused fix attempt was next (completed below; now STOPPED).

## Focused C6 attempt closed — 11:06 UTC

**BLOCKED / runtime UNVERIFIED.** Fresh100RX+100TX exact baseline passed; raising all observed10r/20r CAN helpers24r did not fix850 native TX attempts versus1 host heartbeat. Root cause remains undetermined in persistent libcan RX/TX, not an accepted scheduler fix. Evidence:docs/acceptance/safestop-focused-failure-20261107. **observed in this QEMU run · app budget, not a QNX benchmark**. Guest stopped/reaped, lease free. C6 lane STOPPED per one-attempt rule; no automatic retry. E2 host/docs polish selected; no E2 snapshot runtime PASS. Experimental XML archived with failure evidence, not production-installed.

## Conditional private-validation corrections — 7 November 2026

Recorded viewer scope unchanged; no feature breadth or native rerun. Stale SocketCAN/vehicle-safety positioning corrected. UNKNOWN now gives bounded recovery without repinning or guest execution; static PASS is generation-time only.

Disposable missing/corrupt/mixed UNKNOWN pages and command/input/outcome/digest receipt: docs/acceptance/unknown-review-20261107/. Separate from authoritative docs/workbench/index.html; host-only rejection fixtures, not browser review.

Actual source-bound host full-suite logs and pinned receipt: docs/acceptance/host-review-20261107/receipt.json. Reviewed 0c65197 rerun: 133 total / 125 PASS / 8 SKIP. Current f09f69d: 134 total / 126 PASS / 8 SKIP, including saved UNKNOWN fixture regression. These counts are host checks, never fresh native acceptance. C6 remains FAIL/stopped.


## Historical 9 November packaging source — 21:05 UTC

Current packaging/review source: 22ffcaca1269ec0402099fc06b4876a4e8d51748 (owner remote-verified at 21:05 UTC). Conditional native-completion acceptance remains at 88b1bcf5fcc1f97da03321d35b03e89c85090227, receipt-inspected, not re-run. No CANopy native rerun. Historical native labels mean observed in this QEMU run, not benchmarks. recorded:false. C6 FAIL / STOPPED; SocketCAN UNVERIFIED. No capture, audio, publication, deployment, submission or outside contact. Historical frozen assets and source/build/image pins remain unchanged; packet_source_commit is separate from frozen_commit.


## 25 November — D host recorded signal interpretation

Separate sample timeline shipped in incident desk + reproducible portable download; [contract](vehicle-signals.md), [dated host acceptance](acceptance/vehicle-signals-20261125/RESULT.md). Explicit local mappings only; recorded public bytes have no vehicle meaning. Frame ordinal, not invented elapsed time. No native speed/RPM/DBC proof, no current-tip native acceptance. Full HOST166 Python (158 passed/8 skipped),189 Node passed; actual Chromium360/520/768/1280, keyboard/unsafe labels/expiry/corruption/no outbound. Core/native/packs/pins unchanged, C6 STOPPED, recording HOLD until features plus after8 December and separate owner release. No SDK/guest/lease/queue execution or private Nov15d access.
