const test=require('node:test');
const assert=require('node:assert/strict');
const ISS=require('../src/iss-provider.js');
const cal={schema:'moex-stockforecast.instrument-settlement-calendar',schemaVersion:1,complete:true,source:'user imported official extract',from:'2026-01-01',through:'2026-01-31',observedAt:'2026-02-01T10:00:00Z',revision:1,sessions:[
 {tradeDate:'2026-01-05',settlementDate:'2026-01-06',ticker:'AAA',securityType:'share',settleCode:'T1',market:'shares',board:'TQBR',currency:'RUB',knownAt:'2026-01-05T18:00:00Z'},
 {tradeDate:'2026-01-06',settlementDate:'2026-01-07',ticker:'AAA',securityType:'share',settleCode:'T1',market:'shares',board:'TQBR',currency:'RUB',knownAt:'2026-01-06T18:00:00Z'}
]};
test('DATA-10.4 validates, exports and re-imports exact instrument calendar with coverage report',()=>{
 const r=ISS.importInstrumentSettlementCalendar(cal);assert.equal(r.coverage.sessionRows,2);assert.equal(r.coverage.tradeDates,2);assert.equal(r.coverage.instrumentKeys,1);assert.equal(r.provenance.originVerified,false);
 const round=ISS.importInstrumentSettlementCalendar(ISS.exportInstrumentSettlementCalendar(r));assert.equal(round.sessions.length,2);assert.equal(round.sessions[0].settlementDate,'2026-01-06');
});
test('DATA-10.4 detects instrument settlement revisions and removals',()=>{
 const first=ISS.diffInstrumentSettlementCalendarSnapshots(null,cal,'2026-02-01T10:00:00Z');
 const changed={...cal,observedAt:'2026-02-02T10:00:00Z',sessions:cal.sessions.map((x,i)=>i?x:{...x,settlementDate:'2026-01-07'})};
 const second=ISS.diffInstrumentSettlementCalendarSnapshots(first,changed,'2026-02-02T10:00:00Z');assert.equal(second.summary.updated,1);
 const removed={...changed,sessions:changed.sessions.slice(0,1)};const third=ISS.diffInstrumentSettlementCalendarSnapshots(second,removed,'2026-02-03T10:00:00Z');assert.equal(third.summary.removed,1);assert.equal(third.changes[0].notEvidenceOfMarketCancellation,true);
});
test('DATA-10.4 rejects duplicate, unsorted, out-of-range and incomplete calendar rows',()=>{
 assert.throws(()=>ISS.validateInstrumentSettlementCalendar({...cal,sessions:[...cal.sessions,cal.sessions[0]]}),/Duplicate/);
 assert.throws(()=>ISS.validateInstrumentSettlementCalendar({...cal,sessions:[...cal.sessions].reverse()}),/sorted/);
 assert.throws(()=>ISS.validateInstrumentSettlementCalendar({...cal,sessions:[{...cal.sessions[0],tradeDate:'2026-02-01'}]}),/Invalid instrument settlement/);
 assert.throws(()=>ISS.validateInstrumentSettlementCalendar({...cal,complete:false}),/Invalid complete/);
});

test('DATA-10.4 exact settlement resolver consumes a validated versioned calendar package',()=>{
 const pack=ISS.importInstrumentSettlementCalendar(cal);
 const r=ISS.resolveInstrumentSettlement({tradeDate:'2026-01-05',ticker:'AAA',settleCode:'T1',market:'shares',board:'TQBR',currency:'RUB',securityType:'share'},pack);
 assert.equal(r.settlementDate,'2026-01-06');assert.equal(r.originVerified,false);
});

test('DATA-10.4 never accepts caller-supplied originVerified as proof',()=>{
 assert.throws(()=>ISS.validateInstrumentSettlementCalendar({...cal,originVerified:true}),/Invalid complete/);
 const r=ISS.resolveInstrumentSettlement({tradeDate:'2026-01-05',ticker:'AAA',settleCode:'T1',market:'shares',board:'TQBR',currency:'RUB',securityType:'share'},{...cal,originVerified:true});
 assert.equal(r.originVerified,false);
});
