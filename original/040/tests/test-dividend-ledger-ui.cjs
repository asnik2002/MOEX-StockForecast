const a=require('node:assert/strict'),fs=require('node:fs');
const s=fs.readFileSync(require.resolve('../src/dividend-ui.js'),'utf8');
const h=fs.readFileSync(require.resolve('../MOEX_StockForecast.html'),'utf8');
const checks=[
 ['RU/EN ledger title',s.includes('Экспорт дивидендных выплат в денежный журнал')&&s.includes('Export dividend payments to cash ledger')],
 ['explicit preview action',s.includes('Подготовить импорт')&&s.includes('Prepare import')],
 ['explicit JSON export',s.includes('MOEX_dividend_ledger_preview.json')],
 ['explicit confirmed bundle action',s.includes('Подтвердить и сформировать пакет импорта')&&s.includes('Confirm and build import bundle')],
 ['atomic merge adapter used',s.includes('E.confirmLedgerImport(ledgerExistingRows,ledgerResult,{confirmed:true})')],
 ['rollback receipt included',s.includes('receipt:bundle.receipt')],
 ['full ledger bundle export',s.includes('MOEX_dividend_ledger_import_bundle.json')],
 ['calls validated ledger adapter',s.includes('E.buildLedgerEvents(x.payments')],
 ['no automatic ledger mutation disclosed',s.includes('текущий журнал автоматически не изменяется')&&s.includes('current ledger is not mutated')],
 ['output uses textContent for errors',s.includes('ledgerOut.textContent=e.message')],
 ['input size bounded',s.includes('ledgerInput.value.length>1000000')],
 ['built HTML includes ledger feature',h.includes('Экспорт дивидендных выплат в денежный журнал')&&h.includes('buildLedgerEvents')]
];
for(const [name,ok] of checks){a.ok(ok,name);console.log('PASS',name)}
console.log(`${checks.length} dividend ledger UI static assertions passed`);
