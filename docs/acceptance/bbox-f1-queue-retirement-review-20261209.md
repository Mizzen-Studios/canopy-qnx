# Queue retirement review — 2026-12-09

The archive recorded in f6a29392 has SHA-256
`d79f3a5f22235fc4e4bba4d2fa9117dfe91c6e6dc2ef4086d6f30f0c4417e789`.
Queue 28's failed `edu_async-transfer.done` has SHA-256
`eeb8761e45e662bc2db2588e1a843a220c5879e32b0082074662f666ee2cf993`.
These are different jobs. The failed entry is not eligible for the
abandonment exception.

The f6a29392 and b11381b8 receipts establish recorder retirement and
worker cancellation, not retirement of the SDK guest's queue consumer.
The retained guest provisioning enables `host-queue.service`, which
consumes `/mnt/host/queue/*.sh` whenever that share is mounted. An idle
process census alone cannot establish retirement. The production
predicate continues to refuse all 199 shell records in queue 32; the
listing validator is fixture-tested but not enabled for that queue.
The earlier classification table lists every refusing record.
