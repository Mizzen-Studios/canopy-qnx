# CANopy F1 offline SDK slot — readiness timeout, compiler NOT RUN

- Date: 8 December 2026 UTC. Source: `81ccba475b6e694e293169d400d9ff59b804d2db`.
- Source tar SHA-256 (native/bbox and tools/build_bbox.sh): `9b9b8b536fb71d4bfc11960adb8556bad921bd3f7f56dbc8b3719a478a92a5fb`.
- Private raw SDK serial SHA-256: `880997345654cabb21271a714cb11b5804b0756c7f68db3017ba8d1b250e5f23`. Raw serial, source tar, task-private launcher and console records retained outside Git.
- Lease acquired with no QEMU running. Prelaunch scope verified: host memory 2 GiB, swap 0, CPU 100%, nice 15. One 512 MiB TCG SDK guest, `-nic none`, existing 9P queue, shared controller unchanged.
- The 240-second readiness gate expired without a fresh marker; the marker appeared about 261 seconds after launch preparation began, during cleanup. Serial shows the host-queue service starting; that line alone does not prove the 9P queue was ready. No compile job was submitted, no qcc exit status, no ELFs and no ABI result.
- Shutdown escalation stopped the scope; wrapper wait status 143. Post-cleanup QEMU census empty and nonblocking lease probe succeeded.
- No retry, target boot, IFS relink, licence login or install. F1 native acceptance remains NOT RUN. This is a failed SDK readiness attempt, not a compiler failure.

[Passing host CI on the exact source](https://github.com/Mizzen-Studios/canopy-qnx/actions/runs/48152042587).
