## Preview 30 working

- Archive OHLCV validation, cache budget validation, immediate in-memory viewport persistence.
- 122 Python tests, 4 static contracts, all Node suites, CSP PASS.

## Preview 26 working

- Aggregate requested-range coverage counts wholly missing buckets and explicit session intersections.
- Safe integer date/publication bounds; telemetry version corrected.
- 117 Python tests, 4 static contracts, all Node suites, CSP PASS. Live acceptance remains blocked.

# Preview 21 — TypedArray rendering integration

- Close, EMA, MACD и Signal передаются в Canvas без преобразования в обычные массивы, когда исходный ряд типизирован. Оконное чтение TypedArray использует subarray без копирования. Обычные массивы и таблица доступности сохранены.
- Диагностика памяти считает уникальные backing buffers графика и индикаторов, не весь JS heap. Защита при недоступности localStorage.
- Тесты: 107 Python, 4 static, все предыдущие Node suites, 8 новых проверок, 55 JS syntax, CSP 55/14. Реальный Chrome и PostgreSQL не испытаны. Release Gate BLOCKED.
- Полная колоночная архитектура OHLCV, многослойный Canvas и серверные агрегаты не завершены. Прирост скорости не измерен.
- Установка: остановить сервер, закрыть вкладки, резервная копия каталога, распаковать PATCH поверх Preview 20, python verify.py, запуск прежней командой, Ctrl+F5. Миграция не нужна. Рабочая БД, очередь, main/MASTER не изменены.

## 040.4.82 Preview 20

- Publication-fenced forward archive scan and visible OHLCV reconciliation.
- Cache counters, stale-series invalidation, fenced SQL estimated plan.
- Local regression PASS; live acceptance pending.

## Preview 19

Forward archive paging and experimental streaming warmup; no snapshot guarantee.

## 040.4.82 Preview 18

Bounded streaming indicator reference and chart-only projection. Archive integration pending.

## Preview 17

# Preview 17 — Archive Read Reliability

Обновление поверх Preview 16: остановить сервер, закрыть вкладки, сделать резервную копию, распаковать PATCH, выполнить python verify.py. Миграция не требуется.

Поиск ряда сохраняет прежний выбор при совпадении и не очищает график до успешного ответа. Пустой резервный ряд не сбрасывает архивное состояние. Дозагрузка исключает записи за пределами запрошенной верхней границы и прекращается при отсутствии новых старых свечей.

106 Python, 4 static, все Node test*.cjs, 55 JS, CSP 55/14. Изменена строковая проверка Preview 13 под новый фильтр. Браузерная и SQL приёмка не выполнены. Многослойный Canvas, полный прогрев и серверные агрегаты не завершены. Release Gate BLOCKED.

## 040.4.82 Preview 12

Experimental opt-in indicator worker with cancellation and fallback.

## 040.4.82 Preview 12

Experimental opt-in indicator worker with cancellation and fallback.

## Preview 11
Автопрогрев, атомарная проверка архивного ответа, таблица производительности.

# 040.4.80 — parallel HTTP / single writer

See UPDATE_480_RU.md. Release Gate BLOCKED.

## 040.4.79 HF1 Archive Charts
- Archive-aware charts, WORLD source bridge, bounded on-demand request under shared provider gate, known free quota caps, read-only diagnostic, optional lookup index. No queue/schema migration.

## 040.4.79 Dividend Intelligence — candidate
- Separate dividend schema, durable queue, MOEX/T-Invest, company list, dated observations, CSV, scenario and standalone cache. No archive or quote queue changes.

# Change log
## 040.4.78 HF2 — 2026-12-23
Strict version/offset timestamps, accessible modal name, SVG/CSS cleanup, scoped table selectors, legacy route registry, live dynamic CSP diagnostic, redaction, bounded ISS fallback, source coverage and forecast golden, browser/perf/live harness. Gate BLOCKED; no SQL changes.

## 040.4.78 HF1 — 2026-12-23
- Security: exact CSP hashes and HTTPS origin list, opt-in custom host, no public RSS proxy; redact ISS URL and provider errors.
- ISS: normalize optional fields, validate calendar dates, disambiguate settlement, canonical snapshots, reject missing dividend values.
- Accessibility: preserve modal focus behavior and aria-current; add description and reentry guard, full market status tooltip.
- QA: ISS fixtures, golden financial results, negative CSP mutation test, syntax for embedded chart, browser scenario (blocked here).
- No SQL schema or downloader changes. Release Gate remains BLOCKED.

## 040.4.81 — Archive First & News Intelligence (QA)
Archive-first history and dashboard, native bulk signatures, Watchlists detail navigation, WORLD source ordering, news archive with evidence and anomaly calculations. No schema migration. Release Gate BLOCKED.

## Preview 5
Автодозагрузка, отмена устаревшего чтения, сохранение диапазона, локальные метрики. См. UPDATE_482_PREVIEW5_RU.md

## Preview 6
# Preview 6 — Incremental Analytical Engine (candidate)

Изменены chartpro/ui.js и встроенный HTML: SMA20/50 и RSI14 используют общую вычислительную функцию с Float64Array для цен, накопленных сумм и состояния Wilder. При неизменном префиксе переиспользуются вычисленные значения; при изменении ранних цен выполняется полный пересчёт. Сравнение префикса и копирование массивов остаются O(N), поэтому O(1) общего обновления не заявляется. Интеграция действует при замене ряда в существующей панели, отдельный поток тиков не добавлен. RSI по-прежнему инициализируется от начала загруженного окна. Добавлен экспорт локальной телеметрии JSON, без внешних запросов. EMA/MACD, агрегация объёма, Web Worker, OffscreenCanvas, многоуровневый кэш и полноценная панель остаются открытыми.

Проверки: 106 Python unit/mock, 4 статических контракта, 40 прежних JS assertions, 1951 сравнение SMA и 16 регрессионных assertions, CSP 55/14. Реальный PostgreSQL и браузер не проверены; ускорение не измерено. Gate BLOCKED.

Установка: остановить сервер, резервная копия каталога Preview 5, распаковать PATCH поверх него, python verify.py, запустить прежней командой, Ctrl+F5. SQL и серверный код не изменены, миграция не требуется. Не запускать repair/upgrade. Полный архив для отдельного каталога.

## 040.4.82 Preview 7
Incremental EMA/MACD core and chart options, experimental column helper. See UPDATE_482_PREVIEW7_RU.md.


# 040.4.82 Preview 7 — Advanced Analytical Rendering

Основа: Preview 6. Добавлены EMA 12/26 и MACD 12/26/9, инкрементальный расчёт с переиспользованием префикса, отдельные переключатели графика, гистограмма с нулевой базой, визуальное суммирование объёмов по пиксельным группам. EMA начинается с первой цены загруженного ряда, сигнал MACD — с первого MACD. RSI/EMA/MACD не гарантируют совпадение с полной историей при оконном чтении. Колоночный преобразователь OHLCV реализован и проверен отдельно, но не заменяет основной формат данных. Пропуски объёма не заменяются нулями; сумма отражает только известные значения. Цвета отдельных свечей объёма при агрегации не сохраняются. Сервер и SQL не изменены.

Проверки: 106 Python unit/mock, 4 static, 40 прежних JS assertions, 1951 SMA comparisons + 16 incremental assertions, 2014 EMA/MACD/column assertions, 8 volume/baseline assertions, 55 JS syntax, CSP 55/14. Браузер и реальный PostgreSQL не испытаны. Release Gate BLOCKED. Нет измеренного ускорения.

Установка: остановить сервер, закрыть вкладки, сохранить каталог Preview 6, распаковать патч поверх него, python verify.py, запустить прежней командой. Миграция не нужна. Не запускать repair/upgrade. При ошибке вернуть резервную копию файлов. Рабочая БД и очередь не изменялись.

Открыто: точная инициализация рекурсивных индикаторов, интеграция TypedArray, многоуровневый кэш, SQL EXPLAIN, Web Worker, OffscreenCanvas, полноценная панель, браузерная приёмка. Архитектурные изменения требуют измерений.

## Preview 8
Persistent bounded viewport preferences, typed buffer diagnostics, read-only SQL EXPLAIN helper.

## 040.4.82 Preview 9 — RAM Cache & Adaptive Line Rendering
- Shared bounded in-memory LRU for PostgreSQL chart windows: 30-second TTL, 16-entry limit, estimated 8 MiB payload budget, defensive row copies, explicit invalidation after fetch/prepend.
- Cache hit/miss path integrated into chart reads; cache occupancy exposed in local performance telemetry.
- LTTB sampling and progressive rendering for line/area close series only; candlestick OHLC remains unsampled.
- No SQL migration, no server endpoint, no external dependency, no CSP relaxation, no writes to IndexedDB/localStorage for quote data.
- Release Gate remains BLOCKED pending real Chrome/PostgreSQL/load acceptance and exact indicator warm-up review.

## Preview 10
Bounded archive warmup, cache key stability, synthetic indicator benchmark.

## Preview 13
- Background warmup and older-window calculation; transferable input; stale worker guard.

## Preview 14
Derived UTC M1 aggregation export and configurable cache/worker thresholds. No database changes.

## Preview 15
Automatic resource profile, UTC bucket count diagnostics, preserve archive state before explicit fetch.

## 040.4.82 Preview 16
- Guard archive and warmup commits after asynchronous calculation. Validate and deduplicate minute export input. Repeat CPU benchmark. Release Gate BLOCKED.

## 040.4.82 Preview 23 working
Streaming server aggregation, explicit session boundaries, publication consistency, interval selector, experimental CPU-based resource profile. No schema changes. Real browser/SQL acceptance pending.

## Preview 24 working
Optional versioned little-endian OHLCV base64 envelope, legacy JSON default, browser decoder and codec tests. No schema changes.

## 040.4.82 Preview 25 working
- Strict timestamp ordering and OHLC bounds in binary encoder and decoder; reduced per-row temporary allocations in decoder.
- Actual Node worker_threads execution of browser worker source: parity, abort, timeout and cleanup. Browser acceptance remains pending.

## 040.4.82 Preview 27 Working
- Aggregate replay at explicit publication; separate requested-range bucket completeness.
- Export status shows missing minutes; streaming SMA arithmetic order matches batch.
- 118 Python tests, 4 static contracts, all Node suites and CSP checks passed.

### Preview 28 working
- Inclusive aggregate range bound; local volume overflow and negative timestamp checks; TTL pruning in cache telemetry.
- 119 Python tests, 4 static contracts, all Node suites, 55 scripts and CSP 55/14 PASS. Live acceptance pending.

## Preview 31 working
- Unified strict aggregate page validation including lookahead OHLCV and malformed response type.
- 124 Python tests, 4 static contracts, all Node suites passed; live acceptance pending.

## Preview 32 handoff
- Validate safe timestamp range and M1 alignment including lookahead.
- Reconcile version metadata and Release Gate; 125 Python, 4 static, 28 Node suites, 55 scripts, CSP 55/14 PASS.
- Full handoff, not production release.

## Preview 33 working — continued from verified Preview 32
- Split interactive renderer into grid/base, data and independent crosshair Canvas layers; static charts keep a single backing canvas. Frame coalescing, DPR budget, release of canvas backing stores and listeners, pointer cancellation.
- Real native draw sequence feeds a hysteretic profile: two slow or three fast disjoint 30-frame batches, no repeated reads counted as frames. Worker accepts typed close values without rebuilding row objects.
- Optional derived-only PostgreSQL cache: fixed 128 slots, 1 MiB/body, calendar/range/source identity, exact source-range revision invalidation, cache failure fallback and disk reserve. No migration on active database. Derived cache excluded from authoritative archive backup and reconstructable.
- Aggregate read: one bounded server-side cursor in a read-only publication-fenced snapshot; compatibility paged path preserved.
- MOEX reviewed calendar archive integrated, strict scope, padded coverage, evidence IDs and fingerprint, no synthetic holidays. Existing fixed Moscow offset only after 2014-10-26; session intervals not exchange D1 across multiple sessions.
- Opt-in direct binary HTTP format preserves JSON/Base64, strict length/magic/metadata/OHLCV validation, existing loopback token and origin checks. Measured synthetic encoding and wire size only.
- Embedded Help expanded; SQL fixture prepared for isolated PostgreSQL 19, including cache permissions, independent source-range revisions and EXPLAIN ANALYZE BUFFERS. Not executed here.
- 132 Python tests, 4 static contracts, 31 Node suites, 55 JS and exact CSP 55/14; evidence under evidence/040.4.82-preview33. Chromium executable and PostgreSQL/psycopg unavailable. Release Gate BLOCKED.

## Preview 34 — Automatic Dividend Catalogue
- Dividends opens with the company list instead of data-loading forms. Automatic first-open catalogue registration, periodic progress/list refresh, existing pause respected, read-only/offline profile never implicitly starts downloads.
- Exact instrument drilldown; company/ticker/ISIN search; latest observed amount/currency, record dates and known payment dates. Positive observations only, cancelled events excluded from the company list. No date inference.
- Standalone browser scanning uses MOEX catalogue names and ISIN, IndexedDB cache and partial progress. Browser scan stops on page exit; SQL scan continues in the server.
- Existing schemas, queue, history and integrations unchanged; no migration, no production promotion.
- 137 Python mock/unit, 4 static, 32 Node suites, 55 JS syntax, exact CSP 55/14. Live PostgreSQL 19, MOEX ISS and Chrome acceptance still pending.

## Preview 35 — Trading Day Aggregation
- Reviewed MOEX M1 now supports D1 grouping by official trading date, including multiple separated sessions and sessions on previous UTC dates. Earliest session open is the derived timestamp; tradingDate is the exchange date.
- Whole-day completeness is distinct from clipped request completeness. Missing days have coverage entries but no fabricated OHLC; unknown volume propagates. Reject overlapping sessions and out-of-scope rows.
- Derived-only cache identity includes complete trading-date groups for exchange D1; no authoritative archive writes or migration. Previous UTC/explicit intraday semantics retained.
- Embedded help and export status updated. 144 Python tests, 4 static contracts, 32 Node suites, 55 JS syntax, CSP 55/14. Real SQL, live calendar validation and Chromium remain pending.

## Preview 36 — International Calendar & Period Aggregation
- Strict IANA local calendar with explicit offsets: reject nonexistent local minutes and incorrect DST offsets; repeated autumn hour disambiguated by offset. Calendar document bound to exact M1 series, contiguous calendar dates, explicit holidays/halts, no invented session.
- Published schedule profiles for 2026 NYSE/Nasdaq regular equity sessions, Tokyo cash equities, HKEX continuous sessions (excluding auctions and special extensions); Xetra core until 29 December only due to unconfirmed year-end hours. These are scheduled plans, not historical trading attestations. No automatic source/venue mapping.
- W1 (ISO Monday–Sunday) and MN1 (calendar month) derived from session-aware M1, including MOEX reviewed archive and operator/published calendars. Full period coverage separate from request coverage; no synthetic empty-period candle. Up to 90,000 minute range for W1/MN1; original 20,000 cap otherwise. Calendar scope can expand without widening the source data query.
- Optional derived cache keyed by mode, period, calendar content/date groups, source range and publication. No database migration; new cursor upper bound only, previous contracts preserved. Crypto archive chart lookup allow-listed; no additional live fetch API.
- UI calendar file selection/template, explicit schedule selection and optional UTC range. Docs: CALENDAR_482_RU.md. CSP unchanged in strictness.
- 156 Python tests, 4 static contracts, 32 Node suites, 55 JS syntax and exact 55/14 CSP. Live DB/Chromium acceptance and actual calendar verification pending.

## Preview 37 — Incremental SQL & Foreground Priority
- Default bounded RAM cache for UTC (no explicit sessions): 256 daily tiles / 8 MiB serialized data, optional existing SQL cache table. One publication marker and grouped range revision probe; exact clipped tile range and interval identity. Read only missing contiguous runs; no fabricated bars; unrelated publication does not invalidate. Cache failures fail back to the existing fenced aggregation path for revision probe only; payload SQL failure is not blindly replayed.
- Optional persistent tile cache reads/writes are batched, checksum/shape validated; fixed 128 slots and 1 MiB/body retained, no new schema. Existing calendar aggregate cache unchanged.
- Latest chart window uses bounded distinct timestamp selection then latest revision LATERAL lookup, within single read-only snapshot; 5s statement and 750ms lock timeout for latest/fenced window. Actual plan requires PostgreSQL 19.
- Foreground chart admission: 4 active requests, 1 heavy, 8 waiting, 750ms bounded wait. Background yields at most 150ms before new work/batch; parallel writer collects max 2 pages if interactive demand at batch start. No interruption of active transactions, quota changes or queue resets.
- SQL stats UI and diagnostic route. Synthetic 9-day fixture cold 12960 payload bars, warm 0, corrected one day 1440, extension 1440; revision probe still runs. No live SQL speed claim.
- 172 Python checks, 4 static contracts, 32 Node suites, 55 scripts and 55/14 CSP. Isolated SQL fixture updated, not executed. Full regression logs under evidence/040.4.82-preview37.


## Preview 38 — Calendar Incremental Cache
- Session-aware day tiles shared by D1/W1/MN1, source and publication fenced. Exact clipped range and local session mapping in the key; day changes recalculate only affected tiles.
- Whole request partition includes gaps, rejects off-session bars; interleaved D1 falls back to the original reducer. Unavailable optional revision query uses previous path; payload scan failure is not suppressed. Multi-day missing runs use one server cursor.
- RAM and optional existing 128-slot SQL cache share current limits; no new migration. UI reports trading-day or UTC segment counters.
- 186 Python, 4 static, 32 Node suites, 55 scripts and 55/14 CSP; 14 new calendar tile tests. Synthetic 7800 rows: repeat scans 0, one revised day scans 390. Live SQL and browser remain BLOCKED.
