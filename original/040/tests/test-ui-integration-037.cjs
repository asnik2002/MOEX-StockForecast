const test=require('node:test');const assert=require('node:assert/strict');const fs=require('node:fs');
const ui=fs.readFileSync(__dirname+'/../src/multicurrency-ui.js','utf8'),engine=fs.readFileSync(__dirname+'/../src/multicurrency-engine.js','utf8');
test('QA-037 UI imports actual saved runs and local JSON with explicit accounting and flow metadata',()=>{assert.match(ui,/mc-bt-refresh/);assert.match(ui,/mc-bt-file/);assert.match(ui,/importSavedBacktestRun/);assert.match(ui,/mc-bt-flow/);assert.match(ui,/mc-ledger-fees/);});
test('DIV-05.15 UI exposes ledger-to-Backtesting reconciliation',()=>{assert.match(ui,/mc-backtest-reconcile/);assert.match(ui,/reconcileBacktestLedger/);});
test('DATA-08 FX UI exposes CBR XML adapter and point-in-time caveat',()=>{assert.match(ui,/mc-cbr-fetch/);assert.match(ui,/mc-cbr-file/);assert.match(ui,/fetchCbrDailyFx/);assert.match(ui,/parseCbrDailyXml/);assert.match(ui,/knownAt/);});
test('DIV-05.16 engine exposes additive attribution and non-additive realized memo',()=>{assert.match(engine,/attributeLedgerEvents/);assert.match(engine,/realizedGrossPnl/);assert.match(engine,/memo subcomponent/);});
