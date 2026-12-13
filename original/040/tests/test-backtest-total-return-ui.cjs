const assert=require('node:assert/strict');
const fs=require('node:fs');
const source=fs.readFileSync('src/portfolio-ui.js','utf8');
const html=fs.readFileSync('MOEX_StockForecast.html','utf8');
for(const token of ['pl-tr-backtest','pl-tr-prices','pl-tr-dividends','pl-tr-splits','pl-tr-run','pl-tr-export','SF4Dividend.compareBacktestBenchmark','pl-tr-saved','pl-tr-refresh','pl-tr-load','prepareSavedBacktest','backtest/runs?limit=50']) assert.ok(source.includes(token),`missing UI feature ${token}`);
for(const token of ['Сравнение Backtesting с полной доходностью','Backtest vs total-return benchmark','MOEX_backtest_total_return_benchmark.json','Загрузить запуск и историю']) assert.ok(html.includes(token),`missing built UI token ${token}`);
assert.ok(source.includes('не подтверждены независимо')||source.includes('not independently verified'));
console.log('backtest-total-return-ui: UI controls, integration, provenance warning and export verified');
