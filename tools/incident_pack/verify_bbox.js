'use strict';
const fs = require('node:fs');
const {validate, seq} = require('./bbox');
function verify(raw, capture, iface, origin = 'QNX') {
    const p = validate(raw, origin);
    if (!/^[a-zA-Z0-9_-]{1,15}$/.test(iface) || capture.length > 2 * 1024 * 1024)
        throw Error('capture bounds');
    const sent = new Map(), echoed = new Map();
    const latest = [ -1, -1 ];
    let lastTime = 0n;
    for (const line of capture.trimEnd().split('\n')) {
        const m = /^\((\d{1,12})\.(\d{6})\) ([A-Za-z0-9_-]+) (123|124)#([0-9A-Fa-f]{8})$/.exec(line);
        if (!m || m[3] !== iface) throw Error('unexpected candump row/interface');
        const time = BigInt(m[1]) * 1000000n + BigInt(m[2]);
        if (time < lastTime) throw Error('host capture time order');
        lastTime = time;
        const n = seq(m[5]), tx = m[4] === '123';
        const lane = tx ? 0 : 1;
        if (n <= latest[lane] || (!tx && !sent.has(n))) throw Error('ambiguous host sequence order');
        latest[lane] = n;
        (tx ? sent : echoed).set(n, time);
    }
    if (!echoed.has(p.last_seq) || !echoed.has(p.first_seq)) throw Error('host echo anchor missing');
    const missing = [];
    for (let n = p.last_seq + 1; n < p.first_seq; n++) {
        if (!sent.has(n)) throw Error('host send not captured for sequence ' + n);
        if (!echoed.has(n)) missing.push(n);
    }
    if (JSON.stringify(missing) !== JSON.stringify(p.missing_seq)) throw Error('independent host loss mismatch');
    return {status: 'PASS', origin, incident: p.incident, missing_seq: missing,
        scope: 'Finite isolated test echo window; not host/guest clock sync or native attestation'};
}
function boundedRead(path, limit) {
    const fd = fs.openSync(path, 'r');
    try {
        const stat = fs.fstatSync(fd);
        if (!stat.isFile() || stat.size > limit) throw Error('input size/type');
        const buffer = Buffer.alloc(limit + 1);
        let size = 0, count;
        while (size < buffer.length && (count = fs.readSync(fd, buffer, size, buffer.length - size, null))) size += count;
        const bytes = buffer.subarray(0, size);
        if (bytes.length > limit) throw Error('input changed');
        return new TextDecoder('utf-8', {fatal:true}).decode(bytes);
    } finally { fs.closeSync(fd); }
}
if (require.main === module) {
    try {
        const [incident, log, iface, mode, ...extra] = process.argv.slice(2);
        if (!iface || extra.length || (mode && mode !== '--synthetic'))
            throw Error('usage: node verify_bbox.js INCIDENT CANDUMP IFACE [--synthetic]');
        console.log(JSON.stringify(verify(boundedRead(incident, 262144), boundedRead(log, 2097152), iface,
            mode ? 'HOST_SYNTHETIC' : 'QNX')));
    } catch (e) { console.error('FAIL: ' + e.message); process.exitCode = 2; }
}
module.exports = {verify};
