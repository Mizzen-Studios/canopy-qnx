# Detached lease custody: host-only admission review

**Reviewable as a protocol and executable rehearsal; not admitted for a stock boot.**
The native budget remains unused. Prior receipts remain unchanged.

## Protocol

The submitter starts a separate custodian service, not a new process group in
the payload service. Only that custodian invokes the leased
`bounded_runner.launch` path. It acquires the pre-existing flock inode before
launch, reads the journal under flock, then fsyncs an unresolved journal
containing the attempt, boot and exact transient unit before dispatch. The
descriptor is non-inheritable. The raw bounded runner remains unchanged for
historical host fixtures; it is **not** a guarded production entry point.

Only the custodian or an explicit recovery of that same attempt may publish
idle, while still holding flock. Release requires a durable launch
acknowledgment, positive stop observer, absence of the specifically bound
payload cgroup, and a complete host-side PID/birth census with no tracked
identity left (including zombies). A local pre-exec failure recorded as
NOT_DISPATCHED is a separate terminal path. The verdict is fsynced before
the journal becomes idle; a restart between those writes rechecks evidence
before accepting the existing verdict. A fresh submitter never redispatches
a pending claim. A timed-out or missing dispatch acknowledgment is not
proof of non-launch; no age, PID alone, boot change, journal absence or
empty process listing clears it. The live custodian waits if evidence is
pending. On custodian death or an error that exits it, only the durable
guard remains. No automated uncertain-dispatch or cross-boot reset exists.

The journal and receipts must be on durable local storage, in directories
protected against replacement and writable only by trusted host components.
Never recreate a missing journal as idle after deployment, or unlink or
rotate the lock inode. This is crash isolation for trusted host code, not
a defence against a malicious same-UID process. The fixture uses a complete
two-role census. A native adapter must supply its own trusted census with
complete payload/descendant role and PID/start-time identities, plus an
independent final host process and queue census. This package does not
install such an adapter or claim that cgroup removal alone proves it.

## Read-only participant inventory and adoption gap

Source inspection found these routes; this is not an exhaustive runtime
census or authorization to edit any of them.

- CANopy: historical acceptance controllers and auxiliary native incident
  collector take a raw flock. Local stock/offline owner and after-handoff
  scripts also reference the same canonical lease.
- HostShare: native suite, native/mount/read-only and F0 drivers and wave
  finalizers reference the canonical lock. The R2 driver uses an
  `acquire()` helper with a verified inherited descriptor in its SDK owner;
  neither that helper nor the older raw flock routes check this journal.
  An inspection-only flock probe cannot authorize entry.
- EDU: `learner_lab.py` and the stock console/SDK owner route through native
  lock paths or `stock_lease.py`. Its inherited descriptor check validates
  flock custody, not a shared unresolved-attempt guard. Historical exported
  and standalone drivers also carry raw flock paths.

After custodian SIGKILL, a plain flock caller can acquire the lock while
the original payload still lives. This was reproduced **only on a fixture
inode**. Before admission, inventory all actual native/SDK entry points,
including operator and old copied wrappers, and either route every launch
through one guarded broker or make every admission path consult the same
guard under the same stable canonical flock. Retire or block raw/direct
launch paths, and make inherited-owner routes verify a matching attempt
capability, not merely a locked descriptor. Bootstrap only under an
approved quiescent cutover with an independent process and queue census;
verify contested entry and custodian/manager-loss recovery across
participants with disposable payloads before considering the stock slot.
Define operator recovery for an ambiguous dispatch or changed boot without
resubmitting or deleting pending work. None of this shared adoption was
performed or proven here.

## Reproduce

Run `python3 -m tests.lease_custody_rehearsal` from the repository root on
Linux with a working systemd user manager and cgroup v2. It provisions
only temporary fixture state and starts a disposable two-process service.
Both loss paths passed locally: killing the submitter left the outer
custodian and flock in place; killing the custodian left the payload alive
but a fresh cooperating attempt refused despite raw flock being available.
Recovery refused while live, after stop with incomplete census, and
accepted the original only after positive stop and removal. CI unit tests
also cover missing/invalid journal, replacement inode, pre-exec failure,
ambiguous dispatch, boot change and verdict/idle write ordering. No
canonical lock, SDK, QEMU, CAN traffic, native trigger or C6 was used.
