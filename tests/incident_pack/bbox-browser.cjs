'use strict';
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const p = {schema:'canopy.incident/3',profile:'bbox/1',origin:'HOST_SYNTHETIC',incident:1,
    dead_pid:100,new_pid:101,t_kill:10,t_respawn:15,t_first_frame_after:20,blackout_us:19,
    last_seq:0,first_seq:2,missing_seq:[1],
    frames:[['RX',1,'00000000'],['TX',2,'00000000'],['RX',20,'02000000'],['TX',21,'02000000']]
        .map(([direction,us,data])=>({direction,us,data}))};
(async () => {
    const browser = await chromium.launch();
    try {
        for (const file of ['web/incident-pack/index.html','docs/downloads/canopy-incident-desk.html']) {
            const page = await browser.newPage({viewport:{width:360,height:800}});
            const external = [], errors = [];
            page.on('request',r=>{if (!r.url().startsWith('file:')) external.push(r.url());});
            page.on('pageerror',e=>errors.push(e.message));
            await page.goto('file://' + path.resolve(file));
            const load = value => page.locator('#bbox-file').setInputFiles({
                name:'host.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(value))
            });
            await load(p);
            await page.waitForFunction(()=>document.querySelector('#bbox-result').textContent.includes('UNKNOWN'));
            await page.locator('#bbox-origin').selectOption('HOST_SYNTHETIC');
            await load(p);
            await page.waitForFunction(()=>document.querySelector('#bbox-result').textContent.includes('Missing sequences: 1'));
            assert.match(await page.locator('#bbox-result').innerText(), /HOST \/ SYNTHETIC — NOT QNX.*19 µs/);
            await load({...p,blackout_us:123});
            await page.waitForFunction(()=>document.querySelector('#bbox-result').textContent.includes('UNKNOWN'));
            assert.deepEqual(errors, []);
            assert.deepEqual(external, []);
            await page.close();
        }
    } finally { await browser.close(); }
    console.log('PASS: offline bbox import, explicit synthetic origin, mutation rejection (source + portable Chromium)');
})().catch(e=>{ console.error(e); process.exitCode = 1; });
