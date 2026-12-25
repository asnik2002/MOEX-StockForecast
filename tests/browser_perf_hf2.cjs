/* Real Chrome layout benchmark. Run with optional HF1 baseline path, no DB/network. */
const fs=require('node:fs'),path=require('node:path'),http=require('node:http'),assert=require('node:assert/strict'),{chromium}=require('playwright');
const current=path.join(__dirname,'../dist/MOEX_StockForecast_040_4_78.html'),prior=process.argv[2];
if(!prior||!fs.existsSync(prior))throw Error('Usage: node tests/browser_perf_hf2.cjs <HF1 autonomous HTML path>');
(async()=>{
 const server=http.createServer((q,r)=>{const f=q.url==='/hf1'?prior:q.url==='/hf2'?current:null;if(!f){r.writeHead(404);r.end();return}r.writeHead(200,{'Content-Type':'text/html; charset=utf-8'});r.end(fs.readFileSync(f))});
 await new Promise(r=>server.listen(0,'127.0.0.1',r));let browser;
 const results=[];
 try{browser=await chromium.launch({headless:true,...(process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH}:{})});
 for(const version of ['hf1','hf2']){
 const c=await browser.newContext({viewport:{width:1366,height:900}});await c.route('https://**/*',r=>r.abort());
 const p=await c.newPage();await p.goto('http://127.0.0.1:'+server.address().port+'/'+version);await p.waitForFunction(()=>document.querySelector('#view'));
 const m=await p.evaluate(()=>{const view=document.querySelector('#view'),table=document.createElement('table');table.className='sf-custom-provider-table';const tb=table.createTBody();for(let i=0;i<10000;i++){const tr=tb.insertRow();const td=tr.insertCell();td.textContent='Ticker '+i;const value=tr.insertCell();value.textContent=String(i);if(i===0){const input=document.createElement('input');input.id='customAuthQuery';value.append(input)}}
 const start=performance.now();view.replaceChildren(table);void table.offsetWidth;const initial=performance.now()-start,samples=[];for(let i=0;i<60;i++){const t=performance.now();tb.rows[i*137].cells[1].textContent=String(i+777);table.classList.toggle('audit-variant');void table.offsetHeight;samples.push(performance.now()-t)}samples.sort((a,b)=>a-b);
 return {rows:tb.rows.length,initialMs:initial,p50Ms:samples[30],p95Ms:samples[57],width:table.getBoundingClientRect().width};
 });assert.equal(m.rows,10000);results.push({version,...m});await c.close()
 }console.table(results);console.log('Measured synthetic table layout, not production workload. Compare same machine; no automatic production promotion.');
 }finally{if(browser)await browser.close();server.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
