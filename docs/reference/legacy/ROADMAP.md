# Roadmap — продолжение разработки

Порядок базируется на S00–S32 Единого ТЗ v2.0. SQLite исключена согласно ADR-001; вместо неё применяются атомарные JSON-файлы.

## Следующие этапы

### S02.1 JSON data partitioning — COMPLETE
- `importedData` вынесен из `store.json` в `data/imported/<TICKER>.json`;
- реализованы GET/POST/DELETE и batch API;
- startup migration переносит legacy-массивы, совместимый POST `/api/store` также мигрирует старые payload;
- backup v2 включает документы импортированной истории; restore атомарно заменяет набор с rollback;
- лимиты: 10 000 строк / 10 MiB на тикер, 32 MiB общий объём, batch до 100 тикеров;
- frontend server mode использует новые endpoint'ы; standalone режим сохраняет прежнее браузерное хранилище.

**Exit:** 48 regression tests passed; два локальных CSV-периода объединяются по дате; legacy migration идемпотентна; backup/restore и rollback протестированы; store содержит только метаданные. Clean Windows Chrome acceptance остаётся отдельным gate.

### S03.4 MOEX live board catalog & certification — IMPLEMENTED / LIVE BLOCKED
- Удалены устаревшие TQPI/TQIF/TQIR по официальному сообщению MOEX от 14.11.2024 (вступило в силу 09.12.2024).
- Добавлен `/api/moex/boards` для запроса реального справочника board по engine/market.
- Расширена конфигурация основных досок для акций/фондов, исправлен отбор иностранных акций.
- Инструменты без BOARDID из ответа ISS больше не получают фиктивный board из списка предпочтений.
- Добавлен CLI `tools/certify_moex_live.py`: для каждой группы проверяет board catalog, список бумаг, соответствие board и daily candles.

**Exit:** локальные fixtures прошли; live run в текущей среде `BLOCKED_DNS` для 7/7 групп (`iss.moex.com` не разрешается DNS). Live gate не закрыт и должен быть повторён на ПК с доступом к ISS.

### S05.1 History intervals — COMPLETE (fixture/API)
- interval contracts: 1m, 10m, 1h, day, week, month, quarter (ISS codes 1/10/60/24/7/31/4);
- групповые и generic history routes используют общий board-aware candle adapter;
- paginated candle requests (500 rows/page, configurable max_pages), deduplication and OHLC validation;
- explicit interval-specific maximum ranges (1m 31d, 10m 180d, 1h 740d, higher intervals 3660d);
- JSON cache key includes group/engine/market/board/ticker/interval/date range and interval-specific TTL;
- Europe/Moscow date boundaries/timestamps; gaps preserved, no interpolation; stale fallback.
- chart workspace server mode now routes selected timeframe through `/api/moex/candles`; period options are limited by provider/timeframe depth.

**Exit:** deterministic fixtures for all supported interval aliases, monthly pagination/dedup, interval cache isolation, timezone and invalid-range tests. Live ISS depth differs by instrument and remains NOT CERTIFIED.

### S06.1 Batch histories & IMOEX — IMPLEMENTED (fixture/API)
- `/api/history/batch` uses bounded concurrency (max 5) while the ISS token bucket remains authoritative; order is stable and partial failures are returned per ticker;
- batch supports daily history and interval candles when `group` is supplied (or can be inferred from board);
- IMOEX history is paginated, deduplicated and JSON-cached with stale fallback;
- IMOEX constituents accept optional historical `date`, paginate, deduplicate and cache by date;
- `/api/index/IMOEX/history` supports daily, hourly, weekly and monthly intervals.

**Exit:** fixtures verify pagination, caching, historical date parameter, interval mapping and bounded concurrency. Live IMOEX payload/weights and Windows live provider acceptance remain NOT CERTIFIED.

### S07–S08.1 Indicator reference suite — COMPLETE (LOCAL FIXTURE)
- Canonical Python engine for IND-001..IND-020; SMA/EMA/Wilder RSI/MACD/Bollinger/Stochastic/ATR/Williams/CCI/MFI/ROC/Momentum/OBV/CMF/ADX/ADL/relative volume/volatility/S-R/Heikin-Ashi/SAR.
- Backend endpoints `/api/indicators`, `/api/indicators/registry`, `/api/indicators/batch`; Screener server batch, Technical Analysis canonical series, Forecast canonical indicator snapshot.
- JavaScript SMA/EMA/RSI duplicate paths unified; standalone fallback retained.
- 115 pytest passed; `indicators.py` statement coverage 97%; 250+ bar independent formula fixtures; local Uvicorn smoke PASS.
- External TA-Lib parity and live ISS/browser data certification remain NOT CERTIFIED.

### S09.1 Screener backend filter builder & presets — COMPLETE (fixture/local)
- Added typed Pydantic filter contract: allowlisted fields, operators, finite numeric inputs, text-only comparisons, AND/OR, between and null checks.
- Added server endpoints `/api/screener/fields`, `POST /api/screener/run`, GET/POST/DELETE `/api/screener/presets`.
- Added scopes: enabled instruments, watchlists, portfolio, MOEX groups and manually selected tickers; per-instrument partial errors do not cancel the scan.
- Added up to 20 filter rows, dynamic operator controls, stable sorting, quick search, JSON-persisted presets (max 50) and CSV export with spreadsheet-formula injection mitigation.
- Standalone fallback honours enabled/watchlist/portfolio/selected scopes, uses bounded history workers and the same client-side filters; full MOEX-group catalog scan requires local backend.
- Preset names reject path separators/control characters; empty preset selection does not accidentally load/delete the first preset; async UI updates are guarded by page lifecycle.
- Synthetic 250-instrument test completes under the 3-second target; this test excludes live network history fetch. Full suite: 140 passed.

**Exit:** typed validation, filters/sort/presets/CSV, 250-instrument synthetic performance fixture and UI/backend synchronization tests pass. Live MOEX scan and target-machine timing remain NOT CERTIFIED.

### S10.1 Strategy Registry — IMPLEMENTED / FIXTURE PASS
- Canonical server registry exposes only STR-001 SMA 20/50, STR-002 EMA 13/30, STR-003 RSI 14/30/70.
- `generate_signals()` returns aligned `int8` values {-1,0,1}; strict period/threshold/input validation; warmup rules; prefix-invariance no-look-ahead tests.
- Reuses canonical SMA-seeded EMA and Wilder RSI from IND engine.
- 17 strategy tests passed; strategy module coverage 90%.

### S11.1 Backtrader event engine — IMPLEMENTED / RUNTIME BLOCKED
- Added actual `bt.Cerebro`, `bt.Strategy`, `next()` runner; server API `/api/backtest` and `/api/backtest/run`.
- Signal from close(t), market order is eligible from open(t+1); invalid OHLC dropped, duplicate timestamps removed, gaps preserved.
- `backtrader==1.9.78.123` pinned. Runtime integration cannot run in this sandbox because DNS cannot reach package index; missing dependency returns explicit 503, never a fake event result.

### S11.2 Execution costs & reporting — IMPLEMENTED / RUNTIME BLOCKED
- Commission and slippage passed as fractions to Backtrader broker; defaults 0.0005 each.
- Position sizing by capital/allocation/lot; partial exit fraction rounded to exchange lot.
- Output includes finalEquity, returnPct, buyHoldPct, maxDrawdownPct, CAGR, winRate, tradeCount, closedTrades, equity curve, execution records, trade details and commission totals.
- Partial-fill notification accounting converts cumulative order values into incremental fills to avoid double counting.
- JSON/CSV export wired to Backtesting UI; standalone is explicitly preview-only.
- Full event-engine 3-year SBER test, actual fees/slippage and target machine timing await Backtrader installation.

### S12/S13 — Walk-forward and Optuna — BLOCKED BY SCOPE DECISION
- BT-005 purged K-fold/walk-forward with embargo >=5 appears both in release acceptance and later roadmap.
- BT-006 Optuna is marked MUST in the requirement table but Wave 2 in reconciliation.
- Do not silently include or omit these from release gate; add ADR before implementation.

### S15–S18.1 Forecast core
- базовые модели + forecast record/registry/score lifecycle;
- решить противоречие FC-001..006 scope;
- advanced ARIMA/GARCH/XGBoost/LightGBM только после принятия scope decision;
- автоматическая verification после наступления горизонта.

### S19–S24.1 Risk/Portfolio/Business data
- risk reference tests;
- полный transaction ledger и partial close;
- portfolio allocation/HHI/correlation;
- alert scheduler restart/trigger idempotency;
- fundamental chronology/metrics/export;
- comparison + benchmark calendars.

### S25–S29 UI, settings, docs
- chart lifecycle/memory/responsive tests;
- full settings registry;
- logs/metrics/jobs;
- help/guide/glossary/STRATEGIES/OpenAPI;
- trace matrix cross-check.

### S30–S32 Release gates
- negative security suite, path traversal, oversized payload, secret/log sanitization;
- benchmarks median/p95 + soak;
- clean-machine install/start/stop/update/restore on Windows, Linux, browser matrix;
- archive, hashes, release checklist.

## Зафиксированные блокеры

1. ТЗ конфликтует по Wave для FC-004..006, BT-005, BT-006 — нужен ADR.
2. JSON storage заменяет SQLite и не рассчитано на многопроцессную запись.
3. Live MOEX/Chrome/Windows acceptance не может быть отмечен PASS без реального запуска.

## S03.4 live-certification run
Отчёт последнего запуска: `reports/S03_4_live_certification_current.json`. DNS probe завершился `BLOCKED` (`gaierror: Temporary failure in name resolution`); ни один из семи live-потоков не был вызван. Это сетевой blocker, а не FAIL адаптера.
