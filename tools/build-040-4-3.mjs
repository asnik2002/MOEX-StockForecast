// Candidate 040.4.3, numerical direction metrics only. Never modifies parent.
import {readFileSync,writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {fileURLToPath,pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';
const hash=(s,enc='hex')=>createHash('sha256').update(s).digest(enc);
const once=(s,a,b)=>{assert.equal(s.split(a).length,2,'Unique anchor: '+a);return s.replace(a,()=>b)};
export function patchEvidence(s){
 // Numerical equivalence only, not a trading threshold or configured directionBand.
 // Relative tolerance is scale independent and absorbs log/exp roundoff.
 s=once(s,'function benchmark(rows,o={},ids=registry.map(x=>x.id)){',
  'const numericalDirection=(price,base)=>Math.abs(price-base)<=1e-12*Math.max(Math.abs(price),Math.abs(base))?0:Math.sign(price-base);\nfunction benchmark(rows,o={},ids=registry.map(x=>x.id)){');
 for(const expr of ['r.predictions[id]','r[k]','fn(r)']){
  s=once(s,'Math.sign('+expr+'-r.base)===Math.sign(r.actual-r.base)','numericalDirection('+expr+',r.base)===numericalDirection(r.actual,r.base)');
 }
 return s;
}
export function build(){
 const parentPath=new URL('../dist/MOEX_StockForecast_040_4_2.html',import.meta.url);
 // When used in repository, rebuild parent from existing deterministic tools.
 if(process.argv.includes('--rebuild-parent'))execFileSync(process.execPath,[fileURLToPath(new URL('./build-040-4-2.mjs',import.meta.url))],{stdio:'inherit'});
 const parent=readFileSync(parentPath,'utf8');
 const expected='055b621e718945e28decd4df9897c8c7640f10ad2696b5ef60f46ff6b0292908';
 assert.equal(hash(parent),expected);
 const match=parent.match(/<script id="sf4-evidence-source">([\s\S]*?)<\/script>/);assert.ok(match);
 const patched=patchEvidence(match[1]);
 let html=once(parent,match[0],'<script id="sf4-evidence-source">'+patched+'</script>');
 html=once(html,"'sha256-"+hash(match[1],'base64')+"'","'sha256-"+hash(patched,'base64')+"'");
 html=once(html,'<title>MOEX StockForecast 4.0 Professional · Candidate 040.4.2 · NON-RELEASE · Ledger replay</title>','<title>MOEX StockForecast 4.0 Professional · Candidate 040.4.3 · NON-RELEASE · Numerical direction metrics</title>');
 writeFileSync(new URL('../dist/MOEX_StockForecast_040_4_3.html',import.meta.url),html,'utf8');
 console.log(JSON.stringify({candidate:'040.4.3',release:false,parentSha256:expected,sha256:hash(html),bytes:Buffer.byteLength(html),changedScripts:1}));
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href)build();
