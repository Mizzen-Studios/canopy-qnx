# Current evidence and limits — 8 December 2026

CANopy answers a bounded incident question: **after a QNX CAN-driver restart, what did the recorder and independent traffic check actually see?** The offline desk compares saved observations and keeps raw citations within reach. It does not connect to a running vehicle.

| Area | State |
|---|---|
| December QNX recording | [8 December take 2](docs/acceptance/recording-20261208/RESULT.md): old/new SLM PID, 5 RX / 5 TX in order and byte-exact, finite slog2 and separate-recorder control in QEMU on the previously built image. |
| Offline desk | [Two sealed November originals](README.md#five-minute-host-only-judge-path): 100 RX / 100 TX each. Historical analysis is explicit; unsupported or corrupt evidence remains UNKNOWN. |
| New native measurements | **Pending / NOT RUN**: new native recorder delivery, restart latency, sustained traffic/loss, and recorder overhead. No measured claim for these metrics. |
| Other native limits | Guest query NOT RUN (earlier compile-only); SSH and QNX SocketCAN UNVERIFIED; pathname policy BLOCKED; C6 FAIL / STOPPED. |

**Demo in QEMU; not a safety or latency claim.** Saved evidence is not live health, current-tip native acceptance, proof of continuous availability, or physical-hardware validation. The QEMU-side host CAN bridge does not establish QNX SocketCAN.

F1 black-box model and offline importer are host-tested; target compile, staging and one-kill acceptance are **NOT RUN**. See the [F1 gate](docs/bbox-f1.md).

See the [dated ledger](docs/HISTORY.md) for previous checkpoints and [capabilities](docs/capabilities.md) for claim scope.
