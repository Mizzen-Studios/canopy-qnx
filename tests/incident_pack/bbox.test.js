'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {validate} = require('../../tools/incident_pack/bbox');
const {verify} = require('../../tools/incident_pack/verify_bbox');
const origin = 'HOST_SYNTHETIC';
const p = {
    schema:'canopy.incident/3', profile:'bbox/1', origin, incident:1, dead_pid:123, new_pid:124,
    t_kill:15, t_respawn:21, t_first_frame_after:28, blackout_us:26,
    last_seq:8, first_seq:11, missing_seq:[9,10],
    frames:[['RX',2,'08000000'],['TX',3,'08000000'],['RX',28,'0b000000'],['TX',30,'0b000000']]
        .map(([direction,us,data]) => ({direction,us,data}))
};
const raw = JSON.stringify(p);
const host = '(1.000000) vcan0 123#08000000\n(1.000001) vcan0 124#08000000\n' +
    '(1.005000) vcan0 123#09000000\n(1.010000) vcan0 123#0A000000\n' +
    '(1.015000) vcan0 123#0B000000\n(1.015001) vcan0 124#0B000000\n';
test('bounded synthetic incident and independent host agreement', () => {
    assert.deepEqual(validate(raw, origin), p);
    assert.deepEqual(verify(raw, host, 'vcan0', origin).missing_seq, [9,10]);
});
test('reject false measurement, PIDs, loss, echo mutation and unsupported claims', () => {
    for (const mutation of [{new_pid:123}, {t_respawn:14}, {blackout_us:20}, {missing_seq:[10,9]},
        {missing_seq:[9]}, {first_seq:0}, {seal:'fake'}, {frames:p.frames.slice(1)},
        {frames:p.frames.map(f=>({...f,data:'1'+f.data.slice(1)}))}]) {
        assert.throws(()=>validate(JSON.stringify({...p,...mutation}),origin));
    }
    assert.throws(()=>validate(raw,'QNX'));
    assert.throws(()=>validate(raw.replace('"incident":1','"incident":1,"incident":1'),origin));
});
test('reject capture-side mutation, missing sends, wrong interface and replay', () => {
    for (const mutation of [
        host.replace('(1.010000)', '(1.010000) vcan0 124#09000000\n(1.010000)'),
        host.replace(/^.*123#0A000000\n/m,''),
        host.replace('vcan0','vcan1'), host + '(1.016000) vcan0 124#0B000000\n',
        host.replace('124#0B','124#0C'),
    ]) assert.throws(()=>verify(raw,mutation,'vcan0',origin));
});
