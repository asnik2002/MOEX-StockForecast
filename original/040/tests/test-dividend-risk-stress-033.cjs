const test=require('node:test');
const assert=require('node:assert/strict');
const D=require('../src/dividend-engine.js');
const asOf='2026-12-10';
const row=(ticker,issuer,sector,dps,extra={})=>({ticker,issuer,sector,price:100,lot:1,dps,priceDate:asOf,dataDate:asOf,status:'estimate',source:'synthetic test',...extra});
const candidates=()=>[
 row('AAA','Issuer A','Technology',12),
 row('BBB','Issuer B','Finance',10),
 row('CCC','Issuer C','Finance',8),
 row('DDD','Issuer D','Healthcare',7)
];
const base=(opts={})=>D.optimize(candidates(),{asOf,budget:1200,reserve:10,issuerCap:35,sectorCap:60,fee:0,cut:20,objective:'income',tax:{mode:'flat',rate:10},...opts});

test('DIV-05.5 enforces minimum issuer/sector counts and per-position cap',()=>{
 const r=base({minIssuerCount:3,minSectorCount:2,minPositions:3,maxPositions:4,perPositionCapPct:25});
 assert.equal(r.constraints.satisfied,true);assert.ok(new Set(r.positions.map(x=>x.issuer)).size>=3);assert.ok(new Set(r.positions.map(x=>x.sector)).size>=2);assert.ok(r.positions.length>=3&&r.positions.length<=4);
 assert.ok(r.positions.every(x=>(x.invested+x.commission)/r.options.budget*100<=25+1e-8));
});
test('DIV-05.5 reports minimum-count feasibility and rejects impossible universes',()=>{
 assert.throws(()=>base({minIssuerCount:5}),/exceed eligible candidate universe/);
 assert.throws(()=>base({minSectorCount:4}),/exceed eligible candidate universe/);
 assert.throws(()=>base({minPositions:5,maxPositions:4}),/Invalid options/);
});
test('DIV-05.5 risk diagnostics report all enforced constraint outcomes',()=>{
 const r=base({minIssuerCount:2,minSectorCount:2,perPositionCapPct:30});const x=D.analyzePortfolioRisk(r);
 assert.equal(x.minimumIssuerCountMet,true);assert.equal(x.minimumSectorCountMet,true);assert.equal(x.positionCapBreached,false);assert.equal(x.constraintBreaches.length,0);
});
test('DIV-05.6 combines price shock and dividend cuts with separate market/cash effects',()=>{
 const r=base({fee:.5}),x=D.stressPortfolioCombined(r,[{id:'COMBINED',defaultCutPct:50,priceShockPct:-20}]);const z=x.scenarios[0];
 assert.ok(Math.abs(z.pricePnL+z.baseMarketValue*.2)<1e-7);assert.ok(z.netDividendCash>=0);assert.ok(Math.abs(z.stressedMarketValue-z.baseMarketValue*.8)<1e-7);
 assert.ok(r.commission>0);assert.equal(z.feesAlreadyPaid,r.commission);assert.equal(z.feesAlreadyIncludedInCash,true);assert.equal(z.feesDeductedAgain,0);assert.equal(Object.hasOwn(z,'netAfterFees'),false);assert.ok(Math.abs(z.endingEquity-(z.stressedMarketValue+r.cash+z.netDividendCash))<1e-7);
 assert.ok(Math.abs(z.netPnLVsInitialBudget-(z.endingEquity-r.options.budget))<1e-7);
});
test('DIV-05.6 ticker price shock overrides sector and global shocks',()=>{
 const r=base(),x=D.stressPortfolioCombined(r,[{id:'OVERRIDE',priceShockPct:-10,sectorPriceShocks:{Finance:-30},tickerPriceShocks:{AAA:-50}}]).scenarios[0];
 const a=x.positions.find(p=>p.ticker==='AAA'),b=x.positions.find(p=>p.ticker==='BBB');
 if(a)assert.equal(a.priceShockPct,-50);if(b)assert.equal(b.priceShockPct,-30);
});
test('DIV-05.6 rejects malformed and duplicate price shocks',()=>{
 const r=base();assert.throws(()=>D.stressPortfolioCombined(r,[{id:'BAD',priceShockPct:-101}]));
 assert.throws(()=>D.stressPortfolioCombined(r,[{id:'BAD',tickerPriceShocks:{'bad ticker':-10}}]));
 assert.throws(()=>D.stressPortfolioCombined(r,[{id:'X'},{id:'X'}]));
});
test('DIV-05.7 JSON scenarios export/import round-trip and replay',()=>{
 const scenarios=[{id:'A',label:'Mild, "quoted"',defaultCutPct:20,priceShockPct:-10,tickerCuts:{AAA:5},tickerPriceShocks:{BBB:-15}}];
 const pkg=D.exportStressScenarios(scenarios,{label:'Regression'}),round=D.importStressScenarios(JSON.stringify(pkg));
 assert.deepEqual(round,D.importStressScenarios(scenarios));const r=base();
 assert.deepEqual(D.replayStressScenarios(r,JSON.stringify(pkg)).scenarios,D.stressPortfolioCombined(r,scenarios).scenarios);
});
test('DIV-05.7 CSV scenarios export/import round-trip including quoted fields',()=>{
 const scenarios=[{id:'CSV1',label:'Stress, "quoted" label',defaultCutPct:25,priceShockPct:-17,cancelledSectors:['Energy, Oil'],tickerCuts:{AAA:40},tickerPriceShocks:{BBB:-22},sectorPriceShocks:{'Health, Care':-30}}];
 const csv=D.exportStressScenariosCsv(scenarios),round=D.importStressScenariosCsv(csv);
 assert.deepEqual(round,scenarios.map(x=>({...x,cancelledTickers:[],cancelledIssuers:[],cancelledSectors:x.cancelledSectors,tickerCuts:x.tickerCuts,sectorPriceShocks:x.sectorPriceShocks})));
 const r=base();assert.equal(D.replayStressScenarios(r,csv).scenarioCount,1);
});
test('DIV-05.7 CSV export neutralizes spreadsheet formulas and restores the label',()=>{
 const scenarios=[{id:'SAFE1',label:'=HYPERLINK(\"https://example.com\",\"open\")',priceShockPct:-5}];
 const csv=D.exportStressScenariosCsv(scenarios);assert.ok(csv.includes("'=HYPERLINK"));
 assert.equal(D.importStressScenariosCsv(csv)[0].label,scenarios[0].label);
});
test('DIV-05.7 rejects unsupported schemas, malformed CSV and duplicate IDs',()=>{
 assert.throws(()=>D.importStressScenarios({schema:'wrong',schemaVersion:1,scenarios:[]}));
 assert.throws(()=>D.importStressScenariosCsv('id,label\nX,Y'));
 assert.throws(()=>D.importStressScenarios([{id:'X'},{id:'X'}]));
});
test('DATA-08 reconciles two supplied providers without claiming network verification',()=>{
 const rows=[
  {ticker:'AAA',kind:'DIVIDEND',effectiveDate:'2027-03-01',publishedAt:'2026-12-01',providerId:'exchange-feed',evidenceId:'e1',sourceUrl:'https://example.com/a',amount:12,currency:'RUB'},
  {ticker:'AAA',kind:'DIVIDEND',effectiveDate:'2027-03-01',publishedAt:'2026-12-02',providerId:'issuer-site',evidenceId:'e2',sourceUrl:'https://issuer.example/a',amount:12,currency:'RUB'}
 ];const x=D.reconcileCorporateActionEvidence(rows,{asOf:'2026-12-10'});
 assert.equal(x.summary.corroborated,1);assert.equal(x.events[0].status,'corroborated');assert.equal(x.events[0].knownAt,'2026-12-02');assert.equal(x.events[0].usableForResearch,true);assert.match(x.events[0].verification,/not fetched/);
});
test('DATA-08 distinguishes single-source, conflict and future evidence',()=>{
 const rows=[
  {ticker:'AAA',kind:'DIVIDEND',effectiveDate:'2027-03-01',publishedAt:'2026-12-01',providerId:'one',evidenceId:'s1',sourceUrl:'https://example.com/1',amount:10,currency:'RUB'},
  {ticker:'BBB',kind:'DIVIDEND',effectiveDate:'2027-03-01',publishedAt:'2026-12-01',providerId:'one',evidenceId:'c1',sourceUrl:'https://example.com/2',amount:10,currency:'RUB'},
  {ticker:'BBB',kind:'DIVIDEND',effectiveDate:'2027-03-01',publishedAt:'2026-12-02',providerId:'two',evidenceId:'c2',sourceUrl:'https://example.com/3',amount:11,currency:'RUB'},
  {ticker:'CCC',kind:'SPLIT',effectiveDate:'2027-04-01',publishedAt:'2026-12-20',providerId:'future',evidenceId:'f1',sourceUrl:'https://example.com/4',ratio:2}
 ];const x=D.reconcileCorporateActionEvidence(rows,{asOf:'2026-12-10'});
 assert.deepEqual(x.events.map(e=>e.status),['single-source','conflict','future-evidence']);assert.equal(x.summary.conflicts,1);
});
test('DATA-08 rejects duplicate evidence IDs and non-HTTPS source references',()=>{
 const a={ticker:'AAA',kind:'SPLIT',effectiveDate:'2027-01-01',publishedAt:'2026-12-01',providerId:'x',evidenceId:'same',sourceUrl:'https://example.com',ratio:2};
 assert.throws(()=>D.reconcileCorporateActionEvidence([a,{...a,providerId:'y'}],{asOf:'2026-12-10'}));
 assert.throws(()=>D.reconcileCorporateActionEvidence([{...a,sourceUrl:'http://example.com'}],{asOf:'2026-12-10'}));
});
test('DATA-10 validates and round-trips sourced settlement calendars without claiming verification',()=>{
 const cal={from:'2026-01-01',through:'2026-01-05',complete:true,source:'user-supplied exchange calendar',sessions:[{tradeDate:'2026-01-02',settlementDate:'2026-01-05'},{tradeDate:'2026-01-05',settlementDate:'2026-01-06'}]};
 const pkg=D.exportSettlementCalendar(cal),round=D.importSettlementCalendar(JSON.stringify(pkg));
 assert.equal(round.provenance.verified,false);assert.equal(round.sessions.length,2);assert.equal(D.entitlement('2026-01-05',cal).status,'calendar-estimate');
});
test('DATA-10 rejects duplicate, unsorted and out-of-coverage sessions',()=>{
 const baseCal={from:'2026-01-01',through:'2026-01-10',complete:true,source:'declared source'};
 assert.throws(()=>D.validateSettlementCalendar({...baseCal,sessions:[{tradeDate:'2026-01-02',settlementDate:'2026-01-03'},{tradeDate:'2026-01-02',settlementDate:'2026-01-04'}]}));
 assert.throws(()=>D.validateSettlementCalendar({...baseCal,sessions:[{tradeDate:'2026-01-04',settlementDate:'2026-01-05'},{tradeDate:'2026-01-03',settlementDate:'2026-01-04'}]}));
 assert.throws(()=>D.validateSettlementCalendar({...baseCal,sessions:[{tradeDate:'2026-01-11',settlementDate:'2026-01-12'}]}));
});
