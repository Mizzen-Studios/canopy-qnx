# CANopy F1 corrected preflight — stopped at queue inventory gate

2026-12-09 UTC · runner `87d07d4` · HOST ONLY.
The [prior stopped receipt](bbox-f1-preflight-20261209.md) is unchanged.

- The runner and tests match the reviewed source, and the installed guard
  matches its reviewed bytes. The installed guard's read-only idle check
  passed; the process snapshot showed no emulator.
- The unmodified host-idle check stopped on the missing coordinator-reviewed
  cross-project queue inventory. No review-backed copy was available to
  restore. No substitute inventory was created, and launch freeze was not
  attested.
- Stopped before fixture bootstrap. The exact full staging commands, echo,
  896-byte probe, readback, populated runtime caps, and reap were **not run**
  in this attempt. Prior evidence does not count as a corrected pass.

**Payload-ready: not issued. Stock boots: 0. SDK jobs: 0. Triggers: 0.
No native admission or retry.**
