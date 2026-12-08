#!/bin/bash
# Run only after coordinated admission to the existing licensed SDK.
set -eo pipefail
: "${CAN_SDP_ENV:?set the trusted installed SDP environment script}" "${CAN_OUT:?set a new external output directory}"
root=$(cd "$(dirname "$0")/.." && pwd -P)
out="$(realpath -m -- "$CAN_OUT")"
case "$out/" in "$root/"*) echo 'output must be outside checkout' >&2; exit 2;; esac
git -C "$root" diff --quiet HEAD -- native/bbox tools/build_bbox.sh
source "$CAN_SDP_ENV"
mkdir -- "$out" # must not already exist
git -C "$root" rev-parse HEAD
qcc -Vgcc_ntox86_64 -std=gnu11 -Wall -Wextra -Werror=incompatible-pointer-types -o "$out/canopy-bbox" \
    "$root/native/bbox/main.c" "$root/native/bbox/bbox.c" -lslog2
qcc -Vgcc_ntox86_64 -std=gnu11 -Wall -Wextra -Werror=incompatible-pointer-types -o "$out/canopy-bbox-ctl" "$root/native/bbox/ctl.c"
sha256sum "$root"/native/bbox/* "$root/tools/build_bbox.sh" "$out"/canopy-bbox*
wc -c "$out"/canopy-bbox*
