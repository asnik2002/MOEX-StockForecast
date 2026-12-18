// Non-release candidate: base currency FX invariance in stressPortfolio.
import {readFileSync,writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {fileURLToPath,pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';
const sha=(s,e='hex')=>createHash('sha256').update(s).digest(e);
const once=(s,a,b)=>{assert.equal(s.split(a).length,2,'Unique anchor: '+a);return s.replace(a,()=>b)};
export function patchPortfolio(s){
 return once(s,'const xs=Object.hasOwn(maps.currencyFxShocks,p.currency)?maps.currencyFxShocks[p.currency]:fxShock;',
  'const xs=p.currency===base?0:(Object.hasOwn(maps.currencyFxShocks,p.currency)?maps.currencyFxShocks[p.currency]:fxShock);');
}
export function build(){
 if(process.argv.includes('--rebuild-parent'))execFileSync(process.execPath,[fileURLToPath(new URL('./build-040-4-3.mjs',import.meta.url)),'--rebuild-parent'],{stdio:'inherit'});
 const parent=readFileSync(new URL('../dist/MOEX_StockForecast_040_4_3.html',import.meta.url),'utf8');
 assert.equal(sha(parent),'0fc69dde1a93e80d221910ab14164c29fa98c2fe7a9ff3be752667c7e6f93dbf');
 const m=parent.match(/<script id="sf4-portfolio-source">([\s\S]*?)<\/script>/);assert.ok(m);
 const patched=patchPortfolio(m[1]);
 let html=once(parent,m[0],'<script id="sf4-portfolio-source">'+patched+'</script>');
 html=once(html,"'sha256-"+sha(m[1],'base64')+"'","'sha256-"+sha(patched,'base64')+"'");
 html=once(html,'<title>MOEX StockForecast 4.0 Professional · Candidate 040.4.3 · NON-RELEASE · Numerical direction metrics</title>','<title>MOEX StockForecast 4.0 Professional · Candidate 040.4.4 · NON-RELEASE · Base currency FX stress</title>');
 writeFileSync(new URL('../dist/MOEX_StockForecast_040_4_4.html',import.meta.url),html,'utf8');
 console.log(JSON.stringify({candidate:'040.4.4',release:false,sha256:sha(html),bytes:Buffer.byteLength(html),changedScripts:1}));
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href)build();
