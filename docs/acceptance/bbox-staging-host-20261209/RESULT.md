# CANopy serial staging and detached cleanup — host only

**No stock boot, lease operation, SDK job, CAN TX, ELF execution, or C6 work.**

The stock IFS and raw disk matched their expected SHA-256 pins before any
launch was considered. Both retained ELF files matched the
[offline SDK pins](../bbox-sdk-a73d658d-20261208/RESULT.md). The same bytes
were inspected as ELF64 x86-64 PIE with the expected QNX interpreter and
dependencies. This does not establish loader compatibility on the guest.

On a Linux PTY with a POSIX shell, echo verification and each full 896-byte
line probe passed. Actual `od` output was parsed and compared to the complete
inputs; the observed bytes produced the expected hashes. An independent
direct read of each temporary file matched the respective digest.

| Data | Bytes | ACKs including line probe and init |
| --- | ---: | ---: |
| `00 ff` byte probe | 2 | 3 |
| `canopy-bbox` | 24,384 | 129 |
| `canopy-bbox-ctl` | 9,544 | 52 |

The pair staged in about 23 seconds on this host. The shell exited zero
and was joined, private temporary files were removed, and external
collection confirmed successful detached-service exit and removal of the
previously populated cgroup. Host timing does not predict stock timing.

A separate synthetic service survived SIGKILL of the submitting controller.
The manager still enforced live caps and the 6-second test runtime. The
main process joined its TERM-terminated child; after the 10-second stop
grace the manager recorded timeout/SIGKILL of the TERM-ignoring main.
Both PIDs were gone and the captured cgroup was removed. This was a
verified cleanup **failure exit**, not a clean target exit. Raw receipts
and file paths are private.

Before target admission: integrate and independently review the complete
target controller in one owned unit, including actual QEMU join, final
census, same-unit canonical lease ownership/release, and independently
observed teardown. Verify serial ownership handoff and the non-retry action
boundary; these are not supplied by the staging channel or generic runner.
On a separately coordinated boot, still prove the exact pins under lease,
guest PTY and executable-overlay support, actual guest probe and ELF
readbacks, ABI load, FIFO/slog2/process events, process-image identity,
genuine replacement and independent loss/incident verification with
same-byte desk import. No target pass or admission is implied.
