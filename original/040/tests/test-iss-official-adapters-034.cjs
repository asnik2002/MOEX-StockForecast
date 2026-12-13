const test=require('node:test');
const assert=require('node:assert/strict');
const ISS=require('../src/iss-provider.js');
const response=(payload,url='https://iss.moex.com/iss/test.json',status=200)=>({ok:status>=200&&status<300,status,url,headers:{get:()=>null},json:async()=>payload});
const divPage=(rows)=>({dividends:{columns:['secid','isin','registryclosedate','value','currencyid'],data:rows}});
const calPage=(rows)=>({off_days:{columns:['tradedate','is_traded','trade_session_date','reason','updatetime'],data:rows}});

test('DATA-08.1 MOEX ISS dividend adapter paginates and preserves record-date limitations',async()=>{
 const pages=[divPage([['SBER','RU0009029540','2025-06-01',35,'RUB'],['SBER','RU0009029540','2026-06-01',40,'RUB']]),divPage([['SBER','RU0009029540','2027-06-01',42,'RUB']])],urls=[];
 const x=await ISS.fetchMoexDividendHistory('SBER',{limit:2,maxPages:3,retrievedAt:'2026-12-12T10:00:00.000Z'},async url=>{urls.push(url);return response(pages.shift())});
 assert.equal(x.recordCount,3);assert.equal(x.pages,2);assert.equal(x.originVerified,true);assert.match(urls[0],/start=0/);assert.match(urls[1],/start=2/);
 assert.equal(x.events[0].recordDate,'2025-06-01');assert.equal(x.events[0].exDate,null);assert.equal(x.events[0].paymentDate,null);assert.equal(x.events[0].knownAt,null);assert.equal(x.events[0].usableForTotalReturn,false);
});
test('DATA-08.1 rejects malformed ISS dividend rows, redirects and incomplete pagination',async()=>{
 await assert.rejects(ISS.fetchMoexDividendHistory('SBER',{limit:2},async()=>response({dividends:{columns:['SECID','VALUE'],data:[]}})),/отсутствуют столбцы/);
 await assert.rejects(ISS.fetchMoexDividendHistory('SBER',{},async()=>response(divPage([['SBER','ISIN','2026-01-01',10,'RUB']]),'https://evil.example/data')),/redirected outside/);
 const full=divPage([['SBER','ISIN','2026-01-01',10,'RUB']]);
 await assert.rejects(ISS.fetchMoexDividendHistory('SBER',{limit:1,maxPages:1},async()=>response(full)),/pagination limit reached/);
});
test('DATA-10.1 MOEX stock calendar adapter paginates and verifies every requested calendar date',async()=>{
 const pages=[calPage([['2026-01-01',0,null,'H','2025-12-01 10:00:00'],['2026-01-02',1,null,'N','2025-12-01 10:00:00']]),calPage([['2026-01-03',1,'2026-01-05','W','2025-12-01 10:00:00']])],urls=[];
 const x=await ISS.fetchMoexStockCalendar('2026-01-01','2026-01-03',{limit:2,maxPages:3,retrievedAt:'2025-12-01T10:00:00Z'},async url=>{urls.push(url);return response(pages.shift())});
 assert.equal(x.coverageComplete,true);assert.equal(x.calendarDays.length,3);assert.equal(x.tradingSessions.length,2);assert.equal(x.tradingSessions[1].sessionDate,'2026-01-05');assert.equal(x.settlementDatesIncluded,false);assert.equal(x.originVerified,true);assert.match(urls[0],/show_all_days=1/);assert.match(urls[0],/iss.only=off_days/);
});
test('DATA-10.1 fails closed on incomplete or ambiguous calendar responses',async()=>{
 await assert.rejects(ISS.fetchMoexStockCalendar('2026-01-01','2026-01-03',{},async()=>response(calPage([['2026-01-01',0,null,'H',null],['2026-01-03',1,null,'N',null]]))),/coverage incomplete/);
 await assert.rejects(ISS.fetchMoexStockCalendar('2026-01-01','2026-01-02',{},async()=>response({off_days:{columns:['tradedate'],data:[['2026-01-01']]}})),/отсутствуют столбцы/);
});
test('DATA-10.1 settlement codes remain explicit and are not collapsed to a generic T+1',async()=>{
 const payload={settlecodes:{columns:['tradedate','settlecode','title','settledate','settledate2','updatetime'],data:[['2026-12-12','T1','T+1','2026-12-15',null,'2026-12-11 18:00:00']]}};
 let requestedUrl='';const x=await ISS.fetchMoexSettlementCodes('2026-12-12',{},async url=>{requestedUrl=url;return response(payload)});
 assert.ok(!new URL(requestedUrl).searchParams.has('date'));assert.equal(x.codes[0].settleCode,'T1');assert.equal(x.codes[0].settlementDate,'2026-12-15');assert.equal(x.dateMatch,true);assert.match(x.provenance,/caller must select/);
});

test('DATA-10.1 multi-year MOEX calendar is fetched in documented year-scoped segments',async()=>{
 const calls=[];const x=await ISS.fetchMoexStockCalendar('2026-12-31','2027-01-02',{},async url=>{const u=new URL(url);calls.push([u.searchParams.get('from'),u.searchParams.get('till')]);const rows=u.searchParams.get('from').startsWith('2026')?[['2026-12-31',1,null,'N','2026-12-30 10:00:00']]:[['2027-01-01',0,null,'H','2026-12-01 10:00:00'],['2027-01-02',1,null,'N','2026-12-01 10:00:00']];return response(calPage(rows))});
 assert.deepEqual(calls,[['2026-12-31','2026-12-31'],['2027-01-01','2027-01-02']]);assert.equal(x.yearSegments.length,2);assert.equal(x.calendarDays.length,3);assert.equal(x.coverageComplete,true);
});
test('DATA-10.1 current settlement-code response reports a date mismatch instead of relabelling it',async()=>{
 const payload={settlecodes:{columns:['tradedate','settlecode','title','settledate','settledate2','updatetime'],data:[['2026-12-11','T1','T+1','2026-12-14',null,'2026-12-10 18:00:00']]}};
 const x=await ISS.fetchMoexSettlementCodes('2026-12-12',{},async url=>response(payload));assert.equal(x.tradeDate,'2026-12-11');assert.equal(x.expectedTradeDate,'2026-12-12');assert.equal(x.dateMatch,false);
});
test('DATA-10.2 official calendar snapshot tracks revisions without inventing causes',async()=>{
 const fetchCalendar=(reason,retrievedAt,rowUpdated)=>ISS.fetchMoexStockCalendar('2026-01-01','2026-01-02',{retrievedAt:retrievedAt+'T10:00:00Z'},async url=>response(calPage([['2026-01-01',0,null,'H','2026-01-01 10:00:00'],['2026-01-02',1,null,reason,rowUpdated+' 10:00:00']])));
 const first=await fetchCalendar('N','2026-01-01','2026-01-01');const a=ISS.diffOfficialCalendarSnapshots(null,first,first.retrievedAt);assert.equal(a.version,1);assert.equal(a.changes.length,0);
 const second=await fetchCalendar('T','2026-01-02','2026-01-02');const b=ISS.diffOfficialCalendarSnapshots(a,second,second.retrievedAt);assert.equal(b.summary.updated,1);assert.equal(b.changes[0].date,'2026-01-02');
 const third=await fetchCalendar('T','2026-01-03','2026-01-02');const c=ISS.diffOfficialCalendarSnapshots(b,third,third.retrievedAt);assert.equal(c.changes.length,0);assert.equal(c.history.length,1);
});
