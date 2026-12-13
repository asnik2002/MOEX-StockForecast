# HANDOFF — MOEX StockForecast 4.0 Professional 037

## Рабочая точка

`MOEX_StockForecast_037_BACKTEST_LEDGER_RECONCILIATION_CANDIDATE`

Parent: `MOEX_StockForecast_036_NET_RETURN_FX_ATTRIBUTION_CANDIDATE`  
Parent ZIP SHA-256: `2096b331324b72b9a453a9c2caf6697d7e27caac37a91db80a77540890d85eb3`

## Что реализовано

1. `SF4Multi.reconcileBacktestLedger()` — точная сверка сохранённой Backtesting equity curve с valuation marks и ledger.
2. Явные `accounting` и `ledgerCoverage` flags, отдельный gross/net/mixed basis, запрет интерполяции дат и проверка external flows.
3. Отдельный full-ledger результат и `netResultEligible` только для подтверждённого пользователем полного net basis без расхождений.
4. `economicAttribution` — security-price, dividend, coupon, fee и tax P&L; realized gross — memo subcomponent, не дополнительное слагаемое.
5. Saved Backtesting importer из `/api/backtest/runs` и локального JSON файла; base currency, flow convention и accounting flags подтверждаются вручную.
6. CBR XML parser/fetch adapter с fixed HTTPS host, проверкой redirect, schema, размера, даты и freshness.
7. Локальный XML импорт для случаев, когда браузер блокирует CORS.
8. TWR/XIRR tests для нескольких внешних потоков в RUB/USD/EUR и неоднозначных XIRR cases.
9. STAGE65.7 references расширены с 59 до 80 индикаторов.
10. QA: deterministic property tests, parser fuzz tests, migration/corrupt-store/rollback browser checks.

## Проверки

```bash
python tools/verify_checkpoint.py
python tools/coverage_gate_037.py
python tools/browser_acceptance_037.py
python tools/verify_master.py
python tools/verify_version.py
```

Последняя полная проверка:
- 93 Node suites / 235 test cases PASS;
- 27 legacy suites / 398 checks PASS;
- 10 browser scenarios PASS;
- 29/29 navigation pages;
- 30/30 inline JS syntax and CSP hashes;
- branch coverage target gates PASS;
- 80/300 independent indicator references PASS;
- deterministic build PASS.

## Важные ограничения

- Browser navigation `file://` и local HTTP blocked by environment; browser tests used `set_content` and shims.
- Native multi-tab Web Locks and IndexedDB are not verified.
- CBR fetch is tested with controlled responses; live CBR/MOEX/issuer API not verified.
- CBR XML rate timestamp is retrieval time, not historical publication time. Do not backdate `knownAt`.
- Accounting inclusion and ledger completeness flags are user-declared.
- 220/300 indicators remain outside independent NumPy/SciPy certification.
- Server-side optimistic concurrency is not implemented here.

## Следующая очередь — MASTER 038

1. DIV-05.18 — portfolio-level daily reconciliation with exact corporate actions and cash-flow policy.
2. DIV-05.19 — XIRR robustness: multiple roots, no-root and numerical condition diagnostics; never guess a root.
3. DIV-05.20 — trade/settlement/FX date bridge with explicit holiday calendar and source provenance.
4. DATA-08.9 — official issuer primary-document adapters only where timestamped announcement history exists.
5. DATA-08.10 — event correction/cancellation state machine with original document references.
6. DATA-10.6 — official calendar source coverage report and historical revisions.
7. STAGE65.7 — extend independent references 80 → 120; retain per-indicator reference formula notes.
8. QA-038 — native Chrome/Edge multi-tab Web Locks + IndexedDB acceptance on a user workstation; server optimistic concurrency if server backend is added.
9. QA-038 — browser UI interaction/branch coverage and long-run 20k-event/1k-mark performance benchmark.
10. Live CBR/MOEX/issuer acceptance after browser/network/DNS access is available.

Release remains blocked until live-source provenance, native persistence/concurrency, and the remaining indicator certification scope are resolved.
