'use strict';
(()=>{const $=id=>document.getElementById(id);let token=0,raws=null,result=null;
function clear(files=false){token++;raws=null;result=null;$('comparison').textContent='UNKNOWN — choose two captures. No shared verdict.';for(const side of ['left','right']){$('compare-export-'+side).disabled=true;if(files)$('compare-'+side).value='';}}
function download(side){if(!raws||!result)return;const i=side==='left'?0:1;if(!result.runs[i].scope?.runId)return;const url=URL.createObjectURL(new Blob([raws[i]],{type:'application/json'})),a=document.createElement('a');a.href=url;a.download=side+'-'+result.runs[i].scope.runId+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
function renderVerdicts(box,result){
  const wrap=document.createElement('div'),table=document.createElement('table'),caption=table.createCaption();
  wrap.className='comparison-table';wrap.tabIndex=0;wrap.setAttribute('role','region');wrap.setAttribute('aria-label','Traffic verdicts');
  caption.textContent='Recorded traffic verdicts — expected → observed';
  const header=table.createTHead().insertRow();
  for(const label of ['Direction','Left','Right','Comparison']){
    const th=document.createElement('th');th.scope='col';th.textContent=label;header.append(th);
  }
  const count=frames=>(frames||[]).reduce((n,frame)=>n+frame.count,0);
  const traffic=(run,direction)=>{
    const t=run.traffic.find(t=>t.direction===direction);
    if(t?.status!=='OBSERVED')return 'UNKNOWN';
    const faults=[['missing',count(t.missing)],['duplicate',count(t.duplicate)],['unexpected',count(t.unexpected)],['reordered',t.reordered]].filter(([,n])=>n);
    return t.expected+' → '+t.observed+' — '+(faults.length?faults.map(([label,n])=>n===true?label:n+' '+label).join(', '):'No missing frames observed');
  };
  const body=table.createTBody();
  for(const direction of ['RX','TX']){
    const d=result.differences.find(d=>d.direction===direction),row=body.insertRow(),label=document.createElement('th');
    label.scope='row';label.textContent=direction;row.append(label);
    for(const value of [...result.runs.map(run=>traffic(run,direction)),d?.status==='OBSERVED'?(d.changed?'Different outcomes':'Same finite-list outcomes'):'UNKNOWN — no shared verdict']){
      row.insertCell().textContent=value;
    }
  }
  wrap.append(table);box.append(wrap);
}
async function run(){clear();const n=token;try{const inputs=await Promise.all(['left','right'].map(async side=>{const f=$('compare-'+side).files[0];if(!f||f.size>IncidentPack.LIMIT)throw Error('Two original files <= 2 MiB required');return new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(await f.arrayBuffer());}));
const mode=$('analysis-mode').value,r=await IncidentCompare.compare(...inputs,{mode});if(n!==token)return;
for(let i=0;i<2;i++){const s=r.runs[i].scope;if(s?.runId&&(($('compare-'+(i?'right':'left')+'-origin').value==='host')!==(s.originalEnvironment==='HOST_SIMULATION')))throw Error('Wrong expected origin for '+(i?'right':'left')+'; select the explicit HOST route for HOST tests.');}
raws=inputs;result=r;const box=$('comparison');box.replaceChildren();const p=document.createElement('p');p.textContent=r.status+' — '+r.relationship+'. '+r.outside;box.append(p);renderVerdicts(box,r);
for(let i=0;i<2;i++){const run=r.runs[i],s=run.scope,heading=document.createElement('h3');heading.textContent=(i?'Right':'Left')+' — '+run.status;box.append(heading);const scope=document.createElement('p');scope.textContent=s?.runId? s.runId+' / '+s.originalEnvironment+' / '+s.mode+' / captured '+s.capturedAt+' / expires '+s.expiresAt+' / '+(s.expired?'EXPIRED':'within recorded window')+' / NOT CURRENT / seal '+s.seal:'UNKNOWN — original not accepted';box.append(scope);
const detail=document.createElement('details'),summary=document.createElement('summary'),pre=document.createElement('pre');summary.textContent='Run-local bindings, frame differences and raw-line citations';detail.append(summary);for(const t of run.traffic){const p=document.createElement('p');p.textContent=t.direction+' '+t.status+' — '+(t.text||t.issues.join('; '))+(t.status==='OBSERVED'?' '+t.origin+'; expected '+t.expected+', observed '+t.observed:'');detail.append(p);}
pre.textContent=JSON.stringify(run,null,2);detail.append(pre);box.append(detail);$('compare-export-'+(i?'right':'left')).disabled=!s?.runId;}
if(r.issues.length){const p=document.createElement('p');p.textContent=r.issues.join(' ');box.append(p);}
}catch(e){if(n===token){clear();$('comparison').textContent='UNKNOWN — '+e.message;}}}
$('compare-run').addEventListener('click',run);$('compare-clear').addEventListener('click',()=>clear(true));for(const side of ['left','right']){$('compare-'+side).addEventListener('change',()=>clear());$('compare-'+side+'-origin').addEventListener('change',()=>clear());$('compare-export-'+side).addEventListener('click',()=>download(side));}
$('analysis-mode').addEventListener('change',()=>clear());$('reset').addEventListener('click',()=>clear(true));
setInterval(()=>{if(result&&$('analysis-mode').value==='strict'&&result.runs.some(r=>r.scope?.expiresAt&&Date.now()>Date.parse(r.scope.expiresAt))){clear();$('comparison').textContent='UNKNOWN — comparison expired. Select historical analysis and compare again explicitly.';}},1000);
})();
