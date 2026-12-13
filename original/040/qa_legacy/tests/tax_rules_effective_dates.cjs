const test=require('node:test');
const assert=require('node:assert/strict');
require('../../src/multicurrency-engine.js');
const D=require('../../src/dividend-engine.js');
const base={ticker:'SBER',exDate:'2026-02-10',paymentDate:'2026-03-01',currency:'RUB',perShare:10,entitledQuantity:100,source:'user supplied fixture',knownDate:'2026-02-01'};
const rules=[
 {id:'RU-A-2026',label:'User scenario A',effectiveFrom:'2026-01-01',effectiveTo:'2026-06-30',rate:13,ticker:'SBER',currency:'RUB',source:'user-assumption'},
 {id:'RU-B-2026',label:'User scenario B',effectiveFrom:'2026-07-01',effectiveTo:null,rate:15,ticker:'SBER',currency:'RUB',source:'user-assumption'}
];
test('date-effective tax rule applies to payment date and is preserved in audit',()=>{
 const r=D.buildLedgerEvents([base],{taxRules:rules});
 assert.equal(r.audit[0].withholdingRate,13);assert.equal(r.audit[0].taxRuleId,'RU-A-2026');assert.equal(r.audit[0].withholding,130);assert.equal(r.audit[0].net,870);
});
test('rule boundary is inclusive and payment override has precedence',()=>{
 const p={...base,paymentDate:'2026-07-01'};
 assert.equal(D.buildLedgerEvents([p],{taxRules:rules}).audit[0].taxRuleId,'RU-B-2026');
 const over={...p,withholdingRate:7};const a=D.buildLedgerEvents([over],{taxRules:rules}).audit[0];assert.equal(a.withholdingRate,7);assert.equal(a.taxRuleId,'RU-B-2026');
});
test('explicit taxRuleId must be active and match payment',()=>{
 assert.throws(()=>D.buildLedgerEvents([{...base,taxRuleId:'RU-B-2026'}],{taxRules:rules}),/not effective/);
});
test('overlapping equally matching rules fail closed',()=>{
 const overlap=[...rules,{id:'OTHER',effectiveFrom:'2026-02-01',effectiveTo:'2026-04-01',rate:10,ticker:'SBER',currency:'RUB'}];
 assert.throws(()=>D.buildLedgerEvents([base],{taxRules:overlap}),/Ambiguous/);
});
test('ticker and currency scoped rules do not leak to another instrument',()=>{
 const p={...base,ticker:'LKOH'};const r=D.buildLedgerEvents([p],{taxRules:rules,withholdingRate:4});assert.equal(r.audit[0].withholdingRate,4);assert.equal(r.audit[0].taxRuleId,null);
});
test('invalid dates, rates, IDs and duplicate rule IDs rejected',()=>{
 for(const bad of [[{...rules[0],effectiveFrom:'2026-02-30'}],[{...rules[0],rate:101}],[{...rules[0],id:'bad id'}],[rules[0],rules[0]]])assert.throws(()=>D.buildLedgerEvents([base],{taxRules:bad}));
});
test('legacy global fallback remains compatible',()=>{const a=D.buildLedgerEvents([base],{withholdingRate:5}).audit[0];assert.equal(a.withholdingRate,5);assert.equal(a.taxRuleId,null)});
