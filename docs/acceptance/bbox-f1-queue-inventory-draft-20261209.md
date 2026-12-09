# CANopy F1 queue inventory — coordinator review required

Host-only follow-up to the [stopped preflight](bbox-f1-corrected-preflight-20261209.md).
The private draft covers observed CANopy, HostShare and EDU checkout
launchers and guards, deployed/copy routes, discovered queues and retained
entries. It records SHA-256 of regular files and a detached SHA-256 of the
draft itself. Neither the draft nor private route details are published.
The original preflight and queue receipts were preserved.

The draft is evidence for review, not valid input to the production gate.
The existing gate was not changed or provisioned. The coordinator must
independently establish the cross-project freeze, reconcile attempt-local
control entries and historical copies, verify coverage of alternate paths
and scheduled/operator routes, and retain a verified digest separately.
The snapshot cannot establish a freeze or authorize a native dispatch.

Run the isolated contract tests:

```sh
python3 -m unittest discover -s tests -p test_bbox_queue_freeze.py -v
```

The tests exercise the existing check against temporary directories and a
fake process census. A valid private inventory passes and leaves terminal
receipts unchanged; missing, nonprivate, structurally corrupted, aliased
or active queue inputs are refused. A well-formed list with an omitted
queue can still pass the production structural check; the offline digest
comparison detects that edit only when checked against an independently
retained digest of the reviewed bytes.

No VM boot, lease operation, SDK job, or trigger was performed.
