const p=require('/tmp/node_modules/puppeteer-core');const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const U=process.argv[2],S=process.argv[3],OUT=process.argv[4]||'/downloads';
(async()=>{const b=await p.launch({executablePath:'/usr/bin/google-chrome',args:['--no-sandbox'],headless:'new'});
const res={};const errs=[];
async function open(url,w,h){const pg=await b.newPage();pg.on('pageerror',x=>errs.push(url+' '+x.message));pg.on('dialog',d=>d.accept('likes mountains'));await pg.setViewport({width:w,height:h});await pg.goto(url,{waitUntil:'load'});await sleep(2500);return pg}
// companion mode
let pg=await open(U+'/',1280,800);
const closeAI=()=>pg.evaluate(()=>{const e=document.getElementById('aiconnect');if(e&&!e.hidden)document.getElementById('aiclose').click()});

res.chip=await pg.evaluate(()=>{const f=document.querySelector('#dside .foot'),c=document.getElementById('companionchip'),t=f.firstElementChild;const a=t.getBoundingClientRect(),d=c.getBoundingClientRect();return{text:c.textContent,overlap:!(d.top>=a.bottom-1||d.bottom<=a.top+1),insideSidebar:d.right<=document.getElementById('dside').getBoundingClientRect().right+1,footBottom:Math.round(f.getBoundingClientRect().bottom),vh:innerHeight}});
res.bar=await pg.evaluate(()=>{const bar=document.querySelector('#dmain .bar');const tops=[...bar.children].map(e=>Math.round(e.getBoundingClientRect().top));const r=bar.getBoundingClientRect();return{height:Math.round(r.height),tops:[...new Set(tops)],overflowX:bar.scrollWidth>bar.clientWidth+1,right:Math.round(r.right),mainRight:Math.round(document.getElementById('dmain').getBoundingClientRect().right)}});
await closeAI();await sleep(200);await pg.screenshot({path:OUT+'/merge-home-1280.png'});
const nav=async n=>{await sleep(300);await closeAI();await pg.evaluate(n=>[...document.querySelectorAll('#dside a')].find(a=>a.dataset.n===n).click(),n);await sleep(1200)};
const click=async t=>{await pg.evaluate(t=>[...document.querySelectorAll('#cpg button')].find(b=>b.textContent.startsWith(t)).click(),t);await sleep(900)};
await nav('Memory');await pg.evaluate(()=>{const i=document.querySelector('#cpg input');i.value='likes mountains';});await click('Add');
res.memory=await pg.evaluate(()=>document.getElementById('cpg').innerText.includes('likes mountains'));await pg.screenshot({path:OUT+'/merge-memory.png'});
await nav('Skills');await pg.evaluate(()=>{const[i,j]=document.querySelectorAll('#cpg input');const t=document.querySelector('#cpg textarea');i.value='Summarise';j.value='short';t.value='Summarise the text in three lines.'});await click('Add skill');
res.skills=await pg.evaluate(()=>document.getElementById('cpg').innerText.includes('Summarise'));
await nav('Files');await pg.evaluate(()=>{});await click('New file');await pg.evaluate(()=>{document.querySelectorAll('#cpg textarea')[0].value='hello from the panel'});await click('Save file');
res.files=await pg.evaluate(()=>document.getElementById('cpg').innerText.includes('likes mountains'));await pg.screenshot({path:OUT+'/merge-files.png'});
await nav('Models');res.models=await pg.evaluate(()=>/Key saved: (yes|no)/.test(document.getElementById('cpg').innerText)&&!/gsk_|sk-/.test(document.body.innerText));await pg.screenshot({path:OUT+'/merge-models.png'});
await nav('Security');res.security=await pg.evaluate(()=>/KILL ALL/.test(document.getElementById('cpg').innerText));await click('KILL ALL');await sleep(500);
res.killed=await pg.evaluate(()=>/Kill switch is ON/.test(document.getElementById('cpg').innerText));await closeAI();await pg.screenshot({path:OUT+'/merge-security.png'});
await nav('Activity');res.activity=await pg.evaluate(()=>document.querySelectorAll('#cpg .it').length>0);
await pg.goto(U+'/safe',{waitUntil:'load'});await pg.screenshot({path:OUT+'/merge-safe.png'});
res.safeNoJs=await pg.evaluate(()=>document.scripts.length===0);
// phone mode: same file, no meta
for(const [w,h] of [[1280,800],[390,800]]){const q=await open(S+'/index.html',w,h);res['phone'+w]=await q.evaluate(()=>({meta:!!document.querySelector('meta[name="companion-token"]'),companion:typeof window.__companion,chip:!!document.getElementById('companionchip'),side:!!document.getElementById('dside')}));
 if(w===1280){for(const n of ['Memory','Skills','Files','Models','Activity','Home']){await q.evaluate(n=>{const a=[...document.querySelectorAll('#dside a')].find(a=>a.dataset.n===n);a&&a.click()},n);await sleep(700)}res.phoneCpg=await q.evaluate(()=>!!document.getElementById('cpg'));await q.screenshot({path:OUT+'/merge-phone-1280.png'})}else await q.screenshot({path:OUT+'/merge-phone-390.png'})}
res.errors=errs;console.log(JSON.stringify(res,null,1));await b.close()})();
