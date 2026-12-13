const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../src/indicator-engine.js'),'utf8');
const html=fs.readFileSync(path.join(__dirname,'../MOEX_StockForecast.html'),'utf8');
const match=html.match(/<script id="sf4-engine-source">([\s\S]*?)<\/script>/);
if(!match)throw new Error('Embedded indicator engine script not found');
const sandbox={};sandbox.globalThis=sandbox;vm.runInNewContext(match[1],sandbox,{timeout:10000});
const sourceEngine=require('../src/indicator-engine.js');
const embeddedEngine=sandbox.SF4IndicatorEngine;
const rows=Array.from({length:180},(_,i)=>{const close=100+i*.04+Math.sin(i*.19)*4,open=close+Math.sin(i*.43)*.5;return{date:new Date(Date.UTC(2025,0,1+i)).toISOString().slice(0,10),open,high:Math.max(open,close)+.8,low:Math.min(open,close)-.8,close,volume:1000+i*2+Math.round(100*Math.cos(i*.23))}});
let compared=0;
test('STAGE65.6 embedded indicator engine is byte-identical to source module',()=>{
 assert.equal(match[1],source);
});
test('STAGE65.6 all indicator IDs and default outputs match across source and embedded runtime',()=>{
 const a=sourceEngine.list(),b=embeddedEngine.list();
 assert.equal(a.length,300);assert.deepEqual(JSON.parse(JSON.stringify(b)),JSON.parse(JSON.stringify(a)));
 assert.equal(new Set(a.map(x=>x.id)).size,a.length);
 for(const d of a){const left=sourceEngine.calculate(d.id,rows),right=embeddedEngine.calculate(d.id,rows);assert.deepEqual(JSON.parse(JSON.stringify(right)),JSON.parse(JSON.stringify(left)),d.id);compared++}
});
test('STAGE65.6 source and embedded engines preserve prefix causality for representative families',()=>{
 for(const id of ['SMA','EMA','RSI','MACD','ATR','OBV','BBANDS','DONCHIAN','VWMA','MFI','DMI','MAXDD_WINDOW','EWMA_VOL']){
  const full=sourceEngine.calculate(id,rows),prefix=embeddedEngine.calculate(id,rows.slice(0,120));
  for(const key of Object.keys(full.series))assert.deepEqual(full.series[key].slice(0,120),prefix.series[key],id+' '+key);
 }
});
const report={sourceBytes:Buffer.byteLength(source),embeddedBytes:Buffer.byteLength(match[1]),indicatorCount:sourceEngine.list().length,comparedIndicators:sourceEngine.list().length,fixtures:1,bars:rows.length,byteIdentical:match[1]===source,scope:'Source/embedded build parity and deterministic default calculation parity for every registered indicator. This is not third-party mathematical certification.'};
fs.writeFileSync(path.join(__dirname,'../reports/INDICATOR_PARITY_033.json'),JSON.stringify(report,null,2));
