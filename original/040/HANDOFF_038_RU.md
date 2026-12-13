# HANDOFF — MOEX StockForecast 4.0 Professional MASTER 038

## Единственная рабочая точка

`MOEX_StockForecast_038_DAILY_RECONCILIATION_XIRR_CALENDAR_CANDIDATE`

Родитель: `MOEX_StockForecast_037_BACKTEST_LEDGER_RECONCILIATION_CANDIDATE`.
Параллельная ветка не создавалась. Родительский архив 037 сохранён.

## Состав изменений

1. `src/multicurrency-engine.js`
   - `reconcilePortfolioDaily()` — ежедневная point-in-time сверка Backtesting/ledger, точные marks, explicit flow policy, split/dividend events, audit and double-count guard.
2. `src/financial-engine.js`
   - `xirrAnalysis()` и `irr()`; performance возвращает `xirrDiagnostics`, legacy `xirr` остаётся числом только при unique-root.
3. `src/iss-provider.js`
   - `auditOfficialCalendarCoverage()`;
   - `resolveTradeSettlementFxBridge()`.
4. `src/dividend-engine.js`
   - `applyCorporateActionCommand()`;
   - `replayCorporateActionLifecycle()`;
   - corrected event status accepted in timeline validation.
5. `src/multicurrency-ui.js`
   - ежедневная сверка, flow policy preset, corporate-action lifecycle commands, calendar coverage audit, settlement/FX bridge.
6. STAGE65.7 fixtures expanded to 102 IDs / 306 series cases / 56,640 numeric cells.

## Проверка

Run from project root:

```bash
python tools/build.py
python tools/verify_checkpoint.py
python tools/coverage_gate_038.py
python tools/browser_acceptance_038.py
python tests/browser_all_pages_run12.py
python tools/verify_master.py
```

`verify_master.py` включает deterministic build and legacy regression. Browser scripts use Chromium offline shims and block live external providers. Do not claim native IndexedDB/Web Locks or live MOEX/CBR/issuer API acceptance.

## Важные правила данных

- `cashFlowPolicy` must be explicit: `END_OF_PERIOD`, `DEPOSIT/WITHDRAW`, FX internal, same-day order `SPLIT_BEFORE_LEDGER_DIVIDEND_AFTER`.
- `ledgerCoverage` flags are user declarations, not broker-authenticated.
- Dividend entitlement quantities must be supplied explicitly by corporate-action ID.
- If any corporate-action evidence is passed, `netResultEligible` remains false because document authenticity is not independently authenticated.
- `originVerified` imported in a calendar/FX JSON is a claim only; coverage audit reports `sourceAuthenticated:false`.
- FX selection uses rateDate and knownAt cutoffs; no interpolation or future rate selection.
- XIRR multiple sign changes are ambiguous. Default search is log(1+r) [-10,10]; no root outside the search domain is inferred.

## Незакрытые P0/P1

- Real CBR/MOEX ISS and issuer API acceptance.
- Official, authenticated issuer documents and announcement timestamps.
- Native multi-tab IndexedDB/Web Locks and server-side optimistic concurrency.
- Expand indicator references from 102 to 120, then complete 300 where meaningful.
- Browser UI branch coverage and real workstation performance acceptance.
- Independent broker statement reconciliation and proof of ledger completeness.

Статус: `CANDIDATE · NON RELEASE`.
