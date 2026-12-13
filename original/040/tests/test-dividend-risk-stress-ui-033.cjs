const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const ui=fs.readFileSync(require('node:path').join(__dirname,'../src/dividend-ui.js'),'utf8');
const engine=require('../src/dividend-engine.js');
test('DIV-05.5 UI exposes minimum issuer/sector counts and per-position cap',()=>{
 for(const x of ['minissuers','minsectors','minpositions','maxpositions','positioncap','minIssuerCount','minSectorCount','perPositionCapPct'])assert.ok(ui.includes(x),x);
});
test('DIV-05.6 UI supports combined stress replay and separate price/cash reporting',()=>{
 for(const x of ['stressPortfolioCombined','Replay scenarios','priceShockPct','returnVsInitialBudgetPct','feesAlreadyIncludedInCash'])assert.ok(engine.stressPortfolioCombined.toString().includes(x)||ui.includes(x),x);
 assert.ok(ui.includes('mountAdvancedStress'));assert.ok(ui.includes('Экспорт результатов'));assert.match(ui,/const invalidating=\['budget','reserve','issuer','sector','minissuers','minsectors','minpositions','maxpositions','positioncap','fee','cut','years','age','objective','date','tax','rate','prior','approved','skip'\]/);
});
test('DIV-05.7 UI exposes JSON/CSV scenario import and export',()=>{
 for(const x of ['importStressScenarios','importStressScenariosCsv','exportStressScenarios','exportStressScenariosCsv'])assert.ok(engine[x],x);
 assert.ok(ui.includes('application/json')&&ui.includes('.csv'));
});
test('DATA-08 and DATA-10 UI expose evidence reconciliation and calendar validation',()=>{
 assert.ok(ui.includes('reconcileCorporateActionEvidence'));assert.ok(ui.includes('validateSettlementCalendar'));assert.ok(ui.includes('importSettlementCalendar'));
});
