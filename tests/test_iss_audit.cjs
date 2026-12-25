const fs=require('node:fs'), path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict'),{test}=require('node:test');
const html=fs.readFileSync(path.join(__dirname,'../dist/MOEX_StockForecast_040_4_78.html'),'utf8');
const code=html.match(/<script id="sf4-iss-source">([\s\S]*?)<\/script>/)[1];
const ctx={module:{exports:{}},URL,TextEncoder,TextDecoder,AbortController,setTimeout,clearTimeout,console,Response};
vm.createContext(ctx);vm.runInContext(code,ctx,{filename:path.join(__dirname,"sf4-iss-extracted.cjs")});const a=ctx.module.exports;
const block=(name,columns,rows)=>({[name]:{columns,data:rows}});
const cal=(rows)=>block('off_days',['tradedate','is_traded','trade_session_date','reason','updatetime'],rows);
const settle=(rows)=>block('settlecodes',['tradedate','settlecode','title','settledate','settledate2','updatetime'],rows);
const range={from:'2024-01-01',through:'2024-01-02'};
const mock=p=>async url=>({ok:true,url,headers:{get:()=>null},json:async()=>p});
test('day strict ISO / leap / invalid rollover',()=>{for(const x of ['2024-02-29','2000-02-29'])assert.equal(a.validDate(x),true);for(const x of ['2023-02-29','1900-02-29','2024-13-01','2024-04-31','x',null])assert.equal(a.validDate(x),false)});
test('blockRows structure, duplicate columns and limits',()=>{assert.equal(a.blockRows(block('x',['a'],[[1]]),'x')[0].a,1);assert.throws(()=>a.blockRows(block('x',['a','A'],[[1,2]]),'x'));assert.throws(()=>a.blockRows(block('x',['a'],[[1,2]]),'x'));assert.throws(()=>a.blockRows(block('x',['a'],[[1]]),'x',{maxRows:0}));assert.throws(()=>a.blockRows({},'x',{required:true}));});
test('calendar nullable optional fields and ISO format',()=>{const r=a.parseMoexStockCalendar(cal([['2024-01-01',0,'','',''],['2024-01-02',1,'2024-01-02',null,'2024-01-02T12:34']]),range);assert.equal(r[0].updatedAt,null);assert.equal(r[0].sessionDate,null);assert.equal(r[1].updatedAt,'2024-01-02 12:34:00');});
test('calendar invalid dates and duplicate rows fail closed',()=>{assert.throws(()=>a.parseMoexStockCalendar(cal([['2024-01-01',1,null,null,'2024-02-30 00:00:00']]),range));assert.throws(()=>a.parseMoexStockCalendar(cal([['2024-01-01',1,null,null,null],['2024-01-01',1,null,null,null]]),range));});
test('calendar snapshot time normalization does not produce false change',()=>{const current={schema:'moex-stockforecast.official-trading-calendar',schemaVersion:1,coverageComplete:true,from:range.from,through:range.from,calendarDays:[{date:range.from,isTradingDay:true,sessionDate:null,reason:null,updatedAt:'2024-01-01T00:00:00'}]};const v1=a.diffOfficialCalendarSnapshots(null,current,'2024-01-02T00:00:00Z');const v2=a.diffOfficialCalendarSnapshots(v1,{...current,calendarDays:[{...current.calendarDays[0],updatedAt:'2024-01-01 00:00:00'}]},'2024-01-03T00:00:00Z');assert.equal(v2.changes.length,0);assert.throws(()=>a.diffOfficialCalendarSnapshots(null,{...current,schemaVersion:99},'2024-01-02T00:00:00Z'),/version/i);});
test('settlement optional fields and strict dates',async()=>{const r=await a.fetchMoexSettlementCodes('2024-01-01',{},mock(settle([['2024-01-01','T1','T1','2024-01-02','','2024-01-01T00:00:00']])));assert.equal(r.codes[0].settlementDate2,null);assert.equal(r.codes[0].updatedAt,'2024-01-01 00:00:00');await assert.rejects(a.fetchMoexSettlementCodes(null,{},mock(settle([['2024-01-01','T1','T1','2024-01-02',null,'garbage']]))));});
test('settlement no securityType: unique row only, explicit mismatches refused',()=>{const t={tradeDate:'2024-01-01',ticker:'SBER',market:'stock',board:'TQBR',currency:'RUB',settleCode:'T1'};const s={...t,securityType:'stock',settlementDate:'2024-01-02'};const c={schema:'moex-stockforecast.instrument-settlement-calendar',schemaVersion:1,complete:true,source:'fixture',sessions:[s]};assert.equal(a.resolveInstrumentSettlement(t,c).securityType,'stock');assert.throws(()=>a.resolveInstrumentSettlement({...t,securityType:'bond'},c));assert.throws(()=>a.resolveInstrumentSettlement(t,{...c,sessions:[s,{...s,securityType:'bond'}]}),/Ambiguous/);});
test('redact URL queries before truncation; bidi/zero-width stripped',()=>{const url='https://iss.moex.com/path?%74oken=secret123&api_key=secret456';const safe=a.safeRequestPath(url);assert.ok(!safe.includes('secret123')&&!safe.includes('secret456'));assert.throws(()=>a.validateEnvelope(null,url),e=>!e.message.includes('secret123')&&!e.message.includes('secret456'));assert.equal(a.safeRequestPath('foo\u202Ebar\u200B\uFEFF'),'foobar');});
test('dividend fixture and reject null/blank amount',()=>{const d=v=>block('dividends',['secid','registryclosedate','value','currencyid'],[['SBER','2024-01-01',v,'RUB']]);assert.equal(a.parseMoexDividendHistory(d('12.5'),'SBER')[0].amount,12.5);assert.throws(()=>a.parseMoexDividendHistory(d(null),'SBER'));assert.throws(()=>a.parseMoexDividendHistory(d(''),'SBER'));});
test('calendar fetch exact one-day, leap days and cross-year segments',async()=>{for(const [from,through,n] of [['2024-02-29','2024-02-29',1],['2024-02-28','2024-03-01',3],['2023-12-31','2024-01-02',3]]){const r=await a.fetchMoexStockCalendar(from,through,{},async url=>{const u=new URL(url),rows=[];for(let d=Date.parse(u.searchParams.get('from'));d<=Date.parse(u.searchParams.get('till'));d+=86400000)rows.push([new Date(d).toISOString().slice(0,10),1,null,null,null]);return {ok:true,url,headers:{get:()=>null},json:async()=>cal(rows)}});assert.equal(r.calendarDays.length,n);assert.equal(r.coverageComplete,true);}});
test('calendar incomplete and duplicate pagination reject',async()=>{await assert.rejects(a.fetchMoexStockCalendar(range.from,range.through,{},mock(cal([['2024-01-01',1,null,null,null]]))),/missing date/);await assert.rejects(a.fetchMoexStockCalendar(range.from,range.through,{limit:1},mock(cal([['2024-01-01',1,null,null,null]]))),/Duplicate/);});
test('dayCount inclusive deterministic 1000 calendar ranges',()=>{const base=Date.UTC(1999,0,1),day=86400000;for(let i=0;i<1000;i++){const d=base+i*13*day,span=i%400;const from=new Date(d).toISOString().slice(0,10),through=new Date(d+span*day).toISOString().slice(0,10);assert.equal(a.dayCount(from,through),span+1)}});
test('strict calendar versions and initial snapshot null only at caller',()=>{
 for(const bad of [null,undefined,[],1,{}, {schemaVersion:2}])assert.throws(()=>a.requireCalendarVersion(bad,'fixture'),/version/i);
 assert.equal(a.requireCalendarVersion({schemaVersion:1},'fixture').schemaVersion,1);
 assert.throws(()=>a.diffOfficialCalendarSnapshots(null,null,'2024-01-01T00:00:00Z'),/version/i);
});
test('explicit timezone preserved, no timezone invention, malformed offsets rejected',()=>{
 assert.equal(a.normalizeISSUpdated('2024-01-01T00:00:00Z'),'2024-01-01T00:00:00.000Z');
 assert.equal(a.normalizeISSUpdated('2024-01-01T03:00:00+03:00'),'2024-01-01T00:00:00.000Z');
 assert.equal(a.normalizeISSUpdated('2024-01-01T00:00:00.123-03:00'),'2024-01-01T03:00:00.123Z');
 assert.equal(a.normalizeISSUpdated('2024-01-01T00:00'),'2024-01-01 00:00:00');
 assert.equal(a.normalizeISSUpdated('2024-01-01T00:00:00.123'),'2024-01-01 00:00:00.123');
 for(const bad of [1,'2024-02-30T00:00Z','2024-01-01T24:00Z','2024-01-01T00:61Z','2024-01-01T00:00+24:00','2024-01-01T00:00+03:60'])assert.throws(()=>a.normalizeISSUpdated(bad));
 const r=a.parseMoexStockCalendar(cal([['2024-01-01',1,null,null,'2024-01-01T03:00+03:00']]),range);
 assert.equal(r[0].updatedAt,'2024-01-01T00:00:00.000Z');
});
test('safeRequestPath authority, query, fragment, invalid endpoint',()=>{
 for(const u of ['https://name:password@iss.moex.com/iss/index.json?token=secret#fragment','https://name%40host:password@iss.moex.com/iss/index.json?abc=secret#fragment','//name:password@iss.moex.com/iss/index.json?token=secret#fragment']){
   const out=a.safeRequestPath(u);assert.ok(out.endsWith('/iss/index.json'));for(const x of ['name','password','secret','fragment','@'])assert.ok(!out.includes(x),out);
 }
 assert.equal(a.safeRequestPath('https://[invalid?token=secret'),'[invalid endpoint]');
});
test('transport handles HTTP, cross-origin, invalid JSON, cancellation and real streaming Response',async()=>{
 const d=block('dividends',['secid','registryclosedate','value','currencyid'],[['SBER','2024-01-01',2,'RUB']]);
 const url='https://iss.moex.com/iss/securities/SBER/dividends.json';
 const f=(payload,u=url)=>async()=>{const r=new Response(JSON.stringify(payload),{status:200});Object.defineProperty(r,'url',{value:u});return r};
 const good=await a.fetchMoexDividendHistory('SBER',{},f(d));assert.equal(good.rows?.length??good.events?.length??good.dividends?.length,1);
 await assert.rejects(a.fetchMoexDividendHistory('SBER',{},async()=>({ok:false,status:503})),/HTTP 503/);
 await assert.rejects(a.fetchMoexDividendHistory('SBER',{},f(d,'https://example.org/')),/redirected outside/);
 await assert.rejects(a.fetchMoexDividendHistory('SBER',{},async()=>new Response('bad json')),/JSON/);
 const controller=new AbortController();controller.abort();await assert.rejects(a.fetchMoexDividendHistory('SBER',{signal:controller.signal},f(d)),/cancelled/);
});
test('block validation additional failure and optional paths',()=>{
 assert.equal(a.blockRows({},'missing').length,0);for(const name of ['','__proto__','a.b'])assert.throws(()=>a.blockRows({},name));
 for(const b of [{x:{}},{x:{columns:[],data:[[1]]}},{x:{columns:['a','A'],data:[]}},{x:{columns:['a'],data:[[1,2]]}}])assert.throws(()=>a.blockRows(b,'x',{required:true}));
 assert.throws(()=>a.blockRows(block('x',['a'],[[1]]),'x',{requiredColumns:['b']}));
 assert.equal(a.blockRows(block('x',['A'],[[1]]),'x',{requiredColumns:['a']}).length,1);
 assert.throws(()=>a.validateEnvelope({errors:[{message:'password=secret'}]},'https://iss.moex.com?x=secret'),e=>!e.message.includes('secret'));
});
test('calendar and dividend invalid options / pagination boundaries',async()=>{
 for(const opts of [null,{foo:1},{limit:0},{maxPages:0},{retrievedAt:'invalid'}]){
  await assert.rejects(a.fetchMoexDividendHistory('SBER',opts,mock({})));
  await assert.rejects(a.fetchMoexStockCalendar(range.from,range.through,opts,mock({})));
 }
 await assert.rejects(a.fetchMoexDividendHistory('??',{},mock({})));
 const d=block('dividends',['secid','registryclosedate','value','currencyid'],[['SBER','2024-01-01',2,'RUB']]);
 await assert.rejects(a.fetchMoexDividendHistory('SBER',{limit:1,maxPages:1},mock(d)),/pagination limit/);
 let pages=0;await assert.rejects(a.fetchMoexDividendHistory('SBER',{limit:1,maxPages:3},async url=>mock(pages++<2?d:block('dividends',d.dividends.columns,[]))(url)),/Duplicate/);
 await assert.rejects(a.fetchMoexStockCalendar(range.from,range.through,{limit:1,maxPages:1},mock(cal([['2024-01-01',1,null,null,null]]))),/pagination limit/);
 const unknown=a.parseMoexStockCalendar(cal([['2024-01-01','',null,' ',null]]),range)[0];assert.equal(unknown.isTradingDay,null);assert.equal(unknown.tradingStatus,'unconfirmed');
 assert.throws(()=>a.parseMoexStockCalendar(cal([]),null));
 assert.throws(()=>a.validateEnvelope({errors:{message:'secret'}}),e=>!e.message.includes('secret'));
});
test('settlement rejected options, missing rows, mixed dates and earlier date',async()=>{
 const row=['2024-01-01','T1','T1','2024-01-02',null,null];
 await assert.rejects(a.fetchMoexSettlementCodes('bad',{},mock(settle([row]))));
 await assert.rejects(a.fetchMoexSettlementCodes(null,{unknown:1},mock(settle([row]))));
 await assert.rejects(a.fetchMoexSettlementCodes(null,{},mock(settle([]))),/no settlement codes/);
 await assert.rejects(a.fetchMoexSettlementCodes(null,{},mock(settle([row,['2024-01-02','T2','T2','2024-01-03',null,null]]))),/multiple trading dates/);
 const t={tradeDate:'2024-01-01',ticker:'SBER',market:'stock',board:'TQBR',currency:'RUB',settleCode:'T1'};
 const c={schema:'moex-stockforecast.instrument-settlement-calendar',schemaVersion:1,complete:true,source:'fixture',sessions:[{...t,securityType:'stock',settlementDate:'2023-12-30'}]};
 assert.throws(()=>a.resolveInstrumentSettlement(t,c),/Invalid exact/);assert.throws(()=>a.resolveInstrumentSettlement(null,c));assert.throws(()=>a.resolveInstrumentSettlement(t,null));
});
test('ISS transport bounds and invalid response metadata',async()=>{
 const src=()=>a.fetchMoexDividendHistory('SBER',{timeoutMs:1},mock({}));await assert.rejects(src,/timeout/);
 await assert.rejects(a.fetchMoexDividendHistory('SBER',{},null),/Fetch implementation/);
 const run=f=>a.fetchMoexDividendHistory('SBER',{},f);
 await assert.rejects(run(async()=>({ok:true,url:'bad',headers:{get:()=>null},json:async()=>({})})),/Invalid final/);
 await assert.rejects(run(async()=>({ok:true,headers:{get:()=>4000001},json:async()=>({})})),/size limit/);
 await assert.rejects(run(async()=>({ok:true,headers:{get:()=>null},json:async()=>{throw Error('bad')}})),/valid JSON/);
 await assert.rejects(run(async()=>new Response('x'.repeat(4000001))),/size limit/);
 await assert.rejects(run(async()=>new Response(new Uint8Array([255,254,255]))),/UTF-8 JSON/);
});
test('non-streaming text fallback caps before JSON parse',async()=>{
 const d=block('dividends',['secid','registryclosedate','value','currencyid'],[['SBER','2024-01-01',2,'RUB']]);
 const r=await a.fetchMoexDividendHistory('SBER',{},async()=>({ok:true,headers:{get:()=>null},text:async()=>JSON.stringify(d)}));assert.equal(r.events.length,1);
 await assert.rejects(a.fetchMoexDividendHistory('SBER',{},async()=>({ok:true,headers:{get:()=>null},text:async()=>'x'.repeat(4000001)})),/size limit/);
});
