const test=require('node:test');
const assert=require('node:assert/strict');
const ISS=require('../src/iss-provider.js');
const trade={tradeDate:'2026-12-10',ticker:'SBER',settleCode:'T1',market:'shares',board:'TQBR',currency:'RUB',securityType:'share'};
const cal={schema:'moex-stockforecast.instrument-settlement-calendar',schemaVersion:1,complete:true,source:'user imported settlement export',sessions:[{tradeDate:'2026-12-10',settleCode:'T1',market:'shares',board:'TQBR',currency:'RUB',securityType:'share',ticker:'SBER',settlementDate:'2026-12-11'}]};
test('DATA-10.3 resolves an exact instrument, board, currency and settlement-code row',()=>{const r=ISS.resolveInstrumentSettlement(trade,cal);assert.equal(r.settlementDate,'2026-12-11');assert.equal(r.settleCode,'T1');assert.equal(r.originVerified,false);assert.match(r.provenance,/No generic T\+1/)});
test('DATA-10.3 refuses inferred settlement dates and mismatched instrument dimensions',()=>{
 assert.throws(()=>ISS.resolveInstrumentSettlement({...trade,settleCode:'T2'},cal),/No exact instrument/);
 assert.throws(()=>ISS.resolveInstrumentSettlement({...trade,board:'TQTF'},cal),/No exact instrument/);
 assert.throws(()=>ISS.resolveInstrumentSettlement({...trade,currency:'USD'},cal),/No exact instrument/);
 assert.throws(()=>ISS.resolveInstrumentSettlement(trade,{...cal,sessions:[]}),/No exact instrument/);
});
test('DATA-10.3 rejects ambiguous, incomplete and impossible settlement rows',()=>{
 assert.throws(()=>ISS.resolveInstrumentSettlement(trade,{...cal,sessions:[...cal.sessions,{...cal.sessions[0],settlementDate:'2026-12-12'}]}),/Ambiguous/);
 assert.throws(()=>ISS.resolveInstrumentSettlement(trade,{...cal,sessions:[{...cal.sessions[0],settlementDate:'2026-12-09'}]}),/Invalid exact/);
 assert.throws(()=>ISS.resolveInstrumentSettlement(trade,{...cal,complete:false}),/Complete sourced/);
});
