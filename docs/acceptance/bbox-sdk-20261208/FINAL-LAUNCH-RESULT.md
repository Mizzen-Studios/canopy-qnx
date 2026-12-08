# CANopy F1 offline SDK final launch — build passed; clean shutdown failed

- 8 December 2026 UTC. One authorized builder launch. All six input files matched Git source `81ccba475b6e694e293169d400d9ff59b804d2db` byte for byte. Source archive SHA-256: `9b9b8b536fb71d4bfc11960adb8556bad921bd3f7f56dbc8b3719a478a92a5fb`. Both prior receipts and the private prelaunch-failure bindings were unchanged.
- Acquired the canonical lease with no existing QEMU process. Live QEMU configuration: one 512 MiB TCG guest, no NIC, 2 GiB host memory limit, zero swap, 100% CPU quota and nice 15.
- Fresh queue-readiness marker and QMP socket observed **255.474 seconds** after the monotonic launch timestamp, within the 600-second readiness gate. The offline guest job completed with exit 0: both `qcc -Vgcc_ntox86_64` commands linked. The recorder emitted two incompatible-pointer-type warnings for the read/devctl callback assignments in `native/bbox/main.c` (lines 294–295). No runtime behavior is inferred from compilation.
- Both outputs are ELF64 x86-64 with interpreter `/usr/lib/ldqnx-64.so.2`. The following SHA-256 and sizes were verified on retained copies:
  - `canopy-bbox`: 24,312 bytes; `b0be6a1f569e6f2dd5f4ed5ee5c4599fa819c5c2ed3ec5fa44b62c6b73f6cd84`; NEEDED: `libslog2.so.1`, `libc.so.6`, `libgcc_s.so.1`.
  - `canopy-bbox-ctl`: 9,544 bytes; `3cf1f9abb27fa313996c04eeb247528f285cc3a788e5e2ce9131ad39c11d4fe4`; NEEDED: `libc.so.6`, `libgcc_s.so.1`.
- **Clean shutdown gate failed.** The guest began shutdown but was still stopping `finalrd.service` when the 60-second stop helper timed out. Cleanup stopped the scope and waited for its owner (exit 143); no clean QEMU exit record was written. The recorded QEMU PID was gone, the QEMU census was empty, the job queue had no outstanding entry for this attempt, and a nonblocking canonical lease probe succeeded with the census still empty while holding the lease.
- Binaries and raw logs remain private. Raw SDK serial SHA-256: `d7bcdb3d9e0dc5c70120dee4a8e4eaebcb8284477f1a12e8c0aba2def30c1e43`; compiler log SHA-256: `e282f0e61e4a4ae2617a9d565a5ee0028ebba74d5dcb21ce1a94a0ebbd578fcc`.
- No retry, QNX target boot, IFS relink, SDK installation, or licence login. F1 native acceptance remains NOT RUN.

[Passing SDK-independent host CI on the exact source pin](https://github.com/Mizzen-Studios/canopy-qnx/actions/runs/48152042587).
