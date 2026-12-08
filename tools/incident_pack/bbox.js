/* Closed v3 bbox profile, separate from the historical diagnostic v3 profile. */
(function (root) {
'use strict';
const core = typeof module !== 'undefined' && module.exports ? require('./core') : root.IncidentPack;
function need(ok, reason) { if (!ok) throw new Error(reason); }
function fields(o, names) {
    need(o && Object.keys(o).sort().join(' ') === names.split(' ').sort().join(' '), 'unexpected fields');
}
function uint(n, max) { return Number.isSafeInteger(n) && n >= 0 && n <= max; }
function seq(bytes) { return parseInt(bytes.match(/../g).reverse().join(''), 16); }
function validate(raw, origin) {
    need(typeof raw === 'string' && raw.length <= 262144, 'bbox JSON size');
    const p = core.parse(raw);
    fields(p, 'schema profile origin incident dead_pid new_pid t_kill t_respawn t_first_frame_after blackout_us last_seq first_seq missing_seq frames');
    need(p.schema === 'canopy.incident/3' && p.profile === 'bbox/1' &&
        ['QNX', 'HOST_SYNTHETIC'].includes(origin) && p.origin === origin, 'bbox profile/origin');
    for (const n of [p.incident, p.dead_pid, p.new_pid]) need(uint(n, 2147483647) && n > 0, 'identity');
    need(p.dead_pid !== p.new_pid, 'same PID');
    for (const n of [p.t_kill, p.t_respawn, p.t_first_frame_after, p.blackout_us])
        need(uint(n, Number.MAX_SAFE_INTEGER), 'microseconds');
    need(p.t_kill > 0 && p.t_kill <= p.t_respawn && p.t_respawn <= p.t_first_frame_after, 'phase order');
    need(uint(p.last_seq, 0xffffffff) && uint(p.first_seq, 0xffffffff) &&
        p.first_seq > p.last_seq && p.first_seq - p.last_seq <= 2048, 'sequence bounds');
    need(Array.isArray(p.frames) && p.frames.length >= 4 && p.frames.length <= 2050, 'frame bounds');
    let previous = 0;
    let lastBefore, firstAfter, rx;
    let lastRx = -1;
    for (const f of p.frames) {
        fields(f, 'direction us data');
        need(uint(f.us, p.t_first_frame_after + 1000000) && f.us >= previous &&
            typeof f.data === 'string' && /^[a-f0-9]{8}$/.test(f.data), 'frame time/data');
        previous = f.us;
        if (f.direction === 'RX') {
            need(seq(f.data) > lastRx, 'ambiguous RX sequence');
            lastRx = seq(f.data);
            rx = f;
        } else {
            need(f.direction === 'TX' && rx && rx.data === f.data, 'unpaired echo');
            if (f.us < p.t_kill) lastBefore = rx;
            else {
                need(!firstAfter && rx.us >= p.t_respawn && f === p.frames.at(-1), 'unexpected post-trigger echo');
                firstAfter = rx;
            }
            rx = null;
        }
    }
    need(lastBefore && firstAfter && firstAfter.us === p.t_first_frame_after &&
        seq(lastBefore.data) === p.last_seq && seq(firstAfter.data) === p.first_seq &&
        p.blackout_us === firstAfter.us - lastBefore.us, 'frame anchors or blackout mismatch');
    need(Array.isArray(p.missing_seq) && p.missing_seq.length === p.first_seq - p.last_seq - 1 &&
        p.missing_seq.every((n, i) => n === p.last_seq + i + 1), 'missing sequence mismatch');
    return p;
}
const api = {validate, seq};
if (typeof module !== 'undefined' && module.exports) module.exports = api;
else root.CanopyBbox = api;
})(typeof globalThis !== 'undefined' ? globalThis : this);
