'use strict';
(() => {
    const input = document.getElementById('bbox-file');
    const origin = document.getElementById('bbox-origin');
    const status = document.getElementById('bbox-result');
    let attempt = 0;
    origin.addEventListener('change', () => {
        ++attempt;
        input.value = '';
        status.textContent = 'No bbox incident loaded.';
    });
    input.addEventListener('change', async () => {
        const current = ++attempt;
        const file = input.files[0];
        status.textContent = 'No bbox incident loaded.';
        if (!file) return;
        try {
            if (file.size > 262144) throw Error('bbox JSON size');
            const raw = new TextDecoder('utf-8', {fatal:true}).decode(await file.arrayBuffer());
            if (attempt !== current) return;
            const p = CanopyBbox.validate(raw, origin.value);
            const label = p.origin === 'QNX' ? 'QNX label — not independently verified' : 'HOST / SYNTHETIC — NOT QNX';
            status.textContent = `${label}. Incident ${p.incident}: PID ${p.dead_pid} → ${p.new_pid}; ` +
                `death notification +${p.t_kill} µs, replacement notification +${p.t_respawn} µs, ` +
                `first recovered RX +${p.t_first_frame_after} µs. Observed RX gap: ${p.blackout_us} µs. ` +
                `Missing sequences: ${p.missing_seq.join(', ') || 'none'}. Check independent capture with the CLI verifier.`;
        } catch (e) {
            if (attempt === current) status.textContent = 'UNKNOWN — ' + e.message;
        }
    });
})();
