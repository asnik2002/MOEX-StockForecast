// Non-release 040.4.2 performance candidate. Immutable original and 040.4.1.
import {readFileSync,writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {fileURLToPath,pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';
const sha=(x,enc='hex')=>createHash('sha256').update(x).digest(enc);
function once(s,a,b){assert.equal(s.split(a).length,2,'Unique anchor: '+a.slice(0,160));return s.replace(a,()=>b)}
export function optimizeLedgerSource(source){
 let s=source;
 // Validate at public entry points, replay once in chronological order. No journal
 // allocation for value() because it consumes only balances, positions and totals.
 s=once(s,"function reconcile(rows,asOf='9999-12-31'){validateRows(rows);if(!date(asOf))throw Error('Invalid cutoff');const cash=new Map(),positions=new Map(),totals=new Map(),journal=[];",
 "function createLedgerReplay(rows,recordJournal){let cursor=0,previous='';const cash=new Map(),positions=new Map(),totals=new Map(),journal=[];");
 s=once(s,"for(const r of rows){if(r.date>asOf)break;let flow=0,delta=0,realized=0,k=key(r)",
 "return {advance(asOf){if(!date(asOf)||asOf<previous)throw Error('Invalid cutoff');previous=asOf;while(cursor<rows.length&&rows[cursor].date<=asOf){const r=rows[cursor++];let flow=0,delta=0,realized=0,k=key(r)");
 s=once(s,"change(r.currency,delta);journal.push({...r,delta,externalFlow:flow,realized});}",
 "change(r.currency,delta);if(recordJournal)journal.push({...r,delta,externalFlow:flow,realized});}");
 s=once(s,"no automatic tax calculation.'}}\nfunction value(",
 "no automatic tax calculation.'}}};}\nfunction reconcile(rows,asOf='9999-12-31'){validateRows(rows);return createLedgerReplay(rows,true).advance(asOf)}\nfunction value(");
 s=once(s,"let valuations=[],i=0;\n for(const m of marks){",
 "let valuations=[],i=0;const ledgerReplay=createLedgerReplay(rows,false);\n for(const m of marks){");
 s=once(s,"const b=reconcile(rows,m.date),flowByCurrency={}",
 "const b=ledgerReplay.advance(m.date),flowByCurrency={}");
 s=once(s,"const accounting=reconcile(rows,last).totals,economicAttribution=attributeLedgerEvents(rows,periods);",
 "const accounting=ledgerReplay.advance(last).totals,economicAttribution=attributeLedgerEvents(rows,periods);");
 return s;
}
export function build(){
 execFileSync(process.execPath,[fileURLToPath(new URL('./build-040-4-1.mjs',import.meta.url))],{stdio:'inherit'});
 const parent=readFileSync(new URL('../dist/MOEX_StockForecast_040_4_1.html',import.meta.url),'utf8');
 const expected='0ce2046a616b659cbfb4cdfdd324023c853071ae11a1fb33aaadbb041e820487';assert.equal(sha(parent),expected);
 let html=once(parent,'<title>MOEX StockForecast 4.0 Professional · Candidate 040.4.1 · NON-RELEASE</title>','<title>MOEX StockForecast 4.0 Professional · Candidate 040.4.2 · NON-RELEASE · Ledger replay</title>');
 const hashes=[];
 html=html.replace(/<script\b([^>]*)>([\s\S]*?)<\/script\s*>/gi,(whole,attrs,body)=>{
  if(!body.includes("function reconcile(rows,asOf='9999-12-31')")||!body.includes("root.SF4Multi=Object.freeze"))return whole;
  const s=optimizeLedgerSource(body);hashes.push([sha(body,'base64'),sha(s,'base64')]);return '<script'+attrs+'>'+s+'</script>';
 });
 assert.equal(hashes.length,1);
 for(const [a,b] of hashes)html=once(html,"'sha256-"+a+"'","'sha256-"+b+"'");
 writeFileSync(new URL('../dist/MOEX_StockForecast_040_4_2.html',import.meta.url),html,'utf8');
 console.log(JSON.stringify({candidate:'040.4.2',release:false,parentSha256:expected,sha256:sha(html),bytes:Buffer.byteLength(html),changedScripts:hashes.length}));
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href)build();
