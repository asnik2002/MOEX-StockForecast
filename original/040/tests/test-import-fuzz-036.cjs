const test=require('node:test');
const assert=require('node:assert/strict');
const D=require('../src/dividend-engine.js');
const ISS=require('../src/iss-provider.js');
let state=0x0362026;function rnd(){state=(state*1664525+1013904223)>>>0;return state/0x100000000}function pick(a){return a[Math.floor(rnd()*a.length)]}
test('QA-036.1 deterministic malformed JSON fuzz corpus fails closed across importers',()=>{
 const importers=[x=>D.importIssuerCorporateActionFeed(x),x=>D.importTaxRules(x),x=>D.importFeeRules(x),x=>D.importSettlementCalendar(x),x=>D.importStressScenarios(x),x=>ISS.importInstrumentSettlementCalendar(x)];
 const bad=[];for(let i=0;i<600;i++){const kind=Math.floor(rnd()*6),value=pick([null,[],{},'[]','null','{bad',42,{schema:'wrong',schemaVersion:1}, {schema:'moex-stockforecast.issuer-corporate-action-feed',schemaVersion:1,source:{},events:[]}, {schema:'moex-stockforecast.instrument-settlement-calendar',schemaVersion:1,complete:true,source:'x',from:'2026-01-01',through:'2026-01-02',sessions:[]}, {schema:'moex-stockforecast.tax-rules',schemaVersion:1,rules:[{rate:'NaN'}]}, {schema:'moex-stockforecast.broker-fees',schemaVersion:1,rules:[{id:'x'}]}]);try{importers[kind](value);bad.push({kind,value})}catch(e){assert.ok(e instanceof Error)}}assert.equal(bad.length,0);
});
test('QA-036.1 bounded parser rejects oversized feed and settlement imports',()=>{
 assert.throws(()=>D.importIssuerCorporateActionFeed(' '.repeat(2000001)),/exceeds 2 MB/);
 assert.throws(()=>ISS.importInstrumentSettlementCalendar(' '.repeat(5000001)),/exceeds 5 MB/);
});
