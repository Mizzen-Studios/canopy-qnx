# CANopy F1 guarded stock acceptance — preflight stopped

2026-12-09 UTC · reviewed source `87d07d4f78b170e53a81d5e62b1a0fc3868232c9` ·
[exact host CI passed](https://github.com/Mizzen-Studios/canopy-qnx/actions/runs/48258763026).

- Verified both stock image pins, both ELF byte-count/hash and ABI pins, and
  the installed guard's byte match to reviewed source. The local vcan capture
  probe opened with no drops and transmitted nothing.
- The exact-payload host rehearsal stopped before starting its inert worker.
  The guard refused fixture bootstrap (exit 2) because the fixture state was
  placed inside the production host tree. No payload-ready receipt was
  produced. The configured production limits were not measured in a
  populated production scope.
- The two deployed shared guest wrappers reject the retired launch modes.
  The SDK queue contained only retained terminal receipts and no emulator or
  user-manager job was seen. The runner's reviewed queue inventory file was
  absent; full cross-project launch-route freeze was not attested.
- After stopping, the installed guard reported idle and an exclusive
  diagnostic probe verified that the canonical lock inode matched the idle
  journal. No one-use admission was issued and no target child ran, so there
  is no production reap verdict to report.

**Native F1: not run. Stock boots: 0. Triggers: 0. No retry.** This is a
preflight receipt, not stage proof or native acceptance.
