# CANopy F1 offline SDK retry — stopped before VM launch

- Date: 8 December 2026 UTC. Pinned source: `81ccba475b6e694e293169d400d9ff59b804d2db`. [SDK-independent host CI passed on this exact pin](https://github.com/Mizzen-Studios/canopy-qnx/actions/runs/48152042587).
- Source archive matched a fresh Git archive of the pinned inputs byte for byte. SHA-256: `9b9b8b536fb71d4bfc11960adb8556bad921bd3f7f56dbc8b3719a478a92a5fb`.
- The prepared single-use entrypoint recorded its attempt and staged the source, then exited 1 before entering the lease-owning launcher. The double-quoted sed expression expanded Bash's special parameter `$@` at the end-anchor/delimiter boundary; sed reported “unterminated s command.” Shell syntax checks did not catch this runtime expansion. The marker was retained and the entrypoint was not rerun.
- No QEMU launch, so no runtime cap or NIC measurement, monotonic readiness time, guest shutdown, compilation, ELF hashes, or ABI evidence. The 600-second readiness gate was never reached. F1 native acceptance remains NOT RUN.
- Verified no job was queued and moved the staged input back to private storage. The canonical lock was independently acquired nonblocking for the cleanup probe and released; the QEMU census was empty while holding it. No SDK install or login, target launch, or IFS relink.
