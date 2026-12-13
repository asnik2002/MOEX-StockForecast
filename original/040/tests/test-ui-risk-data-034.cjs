const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const dividend=fs.readFileSync(require('node:path').join(__dirname,'../src/dividend-ui.js'),'utf8');
const multi=fs.readFileSync(require('node:path').join(__dirname,'../src/multicurrency-ui.js'),'utf8');
const build=fs.readFileSync(require('node:path').join(__dirname,'../tools/build.py'),'utf8');
test('DIV-05.8/05.9 portfolio UI exposes FX stress and path-dependent historical risk',()=>{
 assert.match(multi,/mc-fx-example/);assert.match(multi,/M\.stressPortfolio\(/);assert.match(multi,/M\.riskPath\(/);assert.match(multi,/historicalPathRisk/);assert.match(multi,/portfolioFxStress/);
});
test('DATA-08 and DATA-10 UI uses fixed official ISS adapters and explicit snapshot diff',()=>{
 assert.match(dividend,/fetchMoexDividendHistory/);assert.match(dividend,/fetchMoexStockCalendar/);assert.match(dividend,/fetchMoexSettlementCodes/);assert.match(dividend,/diffCorporateActionSnapshots/);assert.match(dividend,/diffOfficialCalendarSnapshots/);assert.match(dividend,/historical publication time/);
});
test('build embeds the updated provider, dividend, multicurrency engines and UIs',()=>{
 assert.ok(build.includes("root/'src'/'iss-provider.js'"));assert.ok(build.includes("dividend-engine.js"));assert.ok(build.includes("root/'src'/'multicurrency-engine.js'"));assert.ok(build.includes("root/'src'/'multicurrency-ui.js'"));assert.ok(build.includes("dividend-ui.js"));
});
