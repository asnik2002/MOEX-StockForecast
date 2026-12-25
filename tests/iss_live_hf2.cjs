/* Real ISS parser probe: read-only public endpoint, no database/token, no fallback to fixtures. */
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const html=fs.readFileSync(path.join(__dirname,'../dist/MOEX_StockForecast_040_4_78.html'),'utf8');
const code=html.match(/<script id="sf4-iss-source">([\s\S]*?)<\/script>/)[1];
const c=vm.createContext({module:{exports:{}},URL,TextEncoder,TextDecoder,AbortController,setTimeout,clearTimeout,console,Response,fetch});
vm.runInContext(code,c);const a=c.module.exports;
(async()=>{let failure=0;for(const [name,fn] of [
 ['dividends',()=>a.fetchMoexDividendHistory('SBER',{timeoutMs:10000},fetch)],
 ['calendar',()=>a.fetchMoexStockCalendar('2024-01-01','2024-01-02',{timeoutMs:10000},fetch)],
 ['settlement',()=>a.fetchMoexSettlementCodes(null,{timeoutMs:10000},fetch)]
 ]){try{const r=await fn();const rows=r.events??r.calendarDays??r.codes;if(!r.originVerified||!Array.isArray(rows)||!rows.length)throw Error('No origin-verified nonempty rows');console.log(name,'PASS live parser:',rows.length,'rows');if(name==='calendar'&&!r.coverageComplete)throw Error('Calendar coverage incomplete')}catch(e){failure++;console.error(name,'FAIL/BLOCKED',a.clean(e.message,180))}}
 process.exitCode=failure?1:0;
})().catch(e=>{console.error(a.clean(e.message,180));process.exitCode=1});
