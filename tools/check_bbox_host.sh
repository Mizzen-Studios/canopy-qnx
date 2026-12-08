#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'unlink "$tmp/model"; unlink "$tmp/incident.json"; rmdir "$tmp"' EXIT
"${CC:-cc}" -std=c11 -pedantic -Wall -Wextra -Werror -Inative/bbox \
    native/bbox/bbox.c tests/incident_pack/bbox_model.c -o "$tmp/model"
"$tmp/model" > "$tmp/incident.json"
node - "$tmp/incident.json" <<'JS'
const assert = require('node:assert/strict');
const bbox = require('./tools/incident_pack/bbox');
const p = bbox.validate(require('node:fs').readFileSync(process.argv[2],'utf8'),'HOST_SYNTHETIC');
assert.deepEqual(p.missing_seq, [1100, 1101, 1102]);
assert.equal(p.blackout_us, 24);
assert.equal(p.frames.length, 2050);
assert.equal(bbox.seq(p.frames[0].data), 76);
JS
