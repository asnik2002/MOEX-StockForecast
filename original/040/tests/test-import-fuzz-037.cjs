const test=require('node:test');const assert=require('node:assert/strict');const M=require('../src/multicurrency-engine.js');
function random(seed){let x=seed>>>0;return()=>((x=(Math.imul(x,1103515245)+12345)>>>0)/4294967296)}
test('QA-037 bounded deterministic fuzz of CBR XML parser rejects malformed payloads safely',()=>{
 const rand=random(370037);for(let i=0;i<500;i++){const n=1+Math.floor(rand()*300),s=Array.from({length:n},()=>String.fromCharCode(32+Math.floor(rand()*90))).join('');assert.throws(()=>M.parseCbrDailyXml(s,['USD'],'2026-12-12T12:00:00Z'));}
});
test('QA-037 bounded deterministic fuzz of saved Backtesting envelope fails closed',()=>{
 const rand=random(370038);for(let i=0;i<500;i++){const id='FUZZ-'+i,rows=Array.from({length:3+Math.floor(rand()*5)},(_,j)=>({date:`2026-01-0${j+1}`,value:1+rand()*100}));if(rand()<.5)rows[1].date=rows[0].date;else rows[2].value=0;const run={id,strategyId:'FUZZ',equity:rows};if(rand()<.5)run.result={equity:rows};assert.throws(()=>M.importSavedBacktestRun(run,{baseCurrency:'RUB',flowConvention:'END_OF_PERIOD',accounting:{feesIncluded:true,taxesIncluded:true,dividendsIncluded:true}}));}
});
