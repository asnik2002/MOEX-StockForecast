# Аудит контракта

| Схема | Подтверждающий исходник | Миграция | 040.4.74 |
|---|---|---|---|
| 13 | repository431 + repository445 | upgrade_431 + grants_431 | отклоняет health.version=13; не хватает функций импорт-журнала |
| 14 | repository448 | upgrade_448 + grants_448 | отклоняет 14 |
| 15 | repository449 + repository453 | upgrade_449 + grants_449 | принимает при всех 14 обязательных флагах |
| 16 | repository456 + server457 | upgrade_456 + grants_456 | принимает при всех обязательных флагах; штатные policy endpoint |

14 обязательных флагов берутся непосредственно из HTML и соответствуют наследуемым health() оригинальных repository439,441–453. Проверка schema 16 дополнительно проверяет policySchema и policyRegistry456. Никакой фиктивной health-ответа. Порт 8786, Bearer, точные Host и Origin; auditor ограничен read-only journal endpoint. API /archive/v1/ не равнозначен /api/ FastAPI 8765.

Маршруты: health, catalog, read, ingest, revisions; migrate / migrate-all; event, bulk, instrument, trades, ticks; reference, financial, portfolio, ledger, execution, notices, source; D1 gap, calendar, CSV, import journal, PIT, policy. При неизвестном пути handler возвращает 400; legacy CSV batch append намеренно отклоняется с требованием durable import-prepare/commit, не имитируется.

См. static_contract.py и ROUTE_MATRIX.csv: статическое обнаружение не является динамическим покрытием, формат/семантика параметров, HTTP и SQL требуют теста на реальной БД. Брокерские XLSX/PDF и unified accounting 040.4.74 частично локальные; этот комплект не расширяет SQL для всех новых локальных функций, не заявляет хранения всех настроек/портфелей в PostgreSQL и не подменяет проверку функциональной совместимости.

Миграции используются только на новой БД, из оригинальных SQL 040.4.57, последовательно schema → grants → upgrades/grants 417–426,430,431,448,449,456. Для уже существующей базы остановка установщика обязательна; отдельный план upgrade из проверенной резервной копии требуется в зависимости от реальной схемы. Тест isolated_pg.py реализует обе ступени 13→15→16 на временном кластере.

## 040.4.76 background engine (schema 16 + queue schema 1)
All endpoints are POST JSON on 127.0.0.1:8786/archive/v1/downloader/*. Same-origin and operator token required; auditor cannot call them. No external endpoint/credential accepted from browser.
| Path | Payload | Response |
|---|---|---|
| status | {} | state, id, configured, options, stats, active, errors, rate_delay, worker_alive |
| start | providers[], optional from/to ISO dates (blank allowed), exhaustive boolean | status; rejects existing running/paused queue |
| pause | {} | status; current request may finish |
| resume | {} | status; configured providers required |
| retry | {} | status; retry failed tasks |
| abandon | {} | status; paused only, no in-flight task, retains data |
| coverage | provider, ticker | source/variant-specific observed scanned ranges and counts, capped at 1000 |
Existing archive health remains schema 16. New schema version 1 is checked separately; no flags spoofed. Request bounds are signed nonnegative epoch milliseconds internally. Historical rows continue to use schema-16 bulk/bar events, not D1 PIT evidence.

## 040.4.77 MT5 archive
Same loopback, Origin check and operator session token as 476. No trade routes.
- POST /archive/v1/mt5/status with {} -> array of sources, latest run state, per-tf task/request/row counters, up to 20 errors.
- POST /archive/v1/mt5/symbols with {source,query} -> {symbols:[{symbol,meta}],truncated}; at most 500.
- POST /archive/v1/mt5/read with {source,symbol,tf,lo?,hi?,limit?} -> rows ordered newest-first. UTC milliseconds; limit 1–2000; TICK or native timeframe. Selected series only, no cross-source merge.
MT5 worker connects to PostgreSQL directly as restricted runtime and is not started by HTTP. Legacy endpoints and authorization preserved.

## 040.4.77 HF1
HTTP downloader/status retains old fields. Adds worker_health (per-source stage/state, sanitized exception type/SQLSTATE/location), stale, reconnecting, cooldown_seconds, rates (1/5/60-minute observed requests/min; optional ETA in seconds), disk (optional local volume guard). Status can return last successful SQL sample marked stale during transient outage; never use such a snapshot as proof of current writes. Existing controls remain guarded. No schema change.

## Dividend schema 1 (040.4.79)
Operator only, POST /archive/v1/dividends/{status,start,pause,resume,companies,read}. Start {providers:[moex|tbank],symbols:[SECID]} (manual symbols MOEX only, empty catalogue). Read {provider,query,from,to,offset}; date YYYY-MM-DD, inclusive date uses payment then record then lastBuy then declared; limit 100 plus more. Companies {provider,query,offset} returns observed dividend issuers, observation count and first/last record, latest source payment. Status independent job counters, errors, worker, paused. No existing API contract changed.

## Archive Charts 479 HF1
POST /archive/v1/charts/{providers,lookup,read,fetch}, operator only. lookup {provider,symbol}; read {provider,symbol,series,from,to}; fetch {provider,symbol,tf,from,to}. Epoch ms; prior series ownership; cap 20000; no completeness claim. Configured equity adapter, exclusive gate, bounded latest window, observations only (no cursor/task change). UI enforces read-only mode.

POST /archive/v1/charts/window (operator): read parameters + limit 1..2000 (default 500). Latest revisions, ascending timestamp, hasOlder indicates additional stored rows in requested range, readMs server read/decode time. No coverage claim.

### Preview 33 chart extensions (candidate)
- charts/read, charts/window, charts/forward: existing JSON and ohlcv-f64le-v1 remain. format=ohlcv-http-v1 returns application/vnd.moex.ohlcv-v1: ASCII SF82, uint32 little-endian metadata length (1..8192), UTF-8 JSON metadata (including series, count and original pagination fields), then count × 48 bytes (six Float64 LE columns: t,o,h,l,c,v; NaN means unknown volume only). Total count 0..20000. Error responses remain JSON. Existing auth/origin/role checks apply.
- charts/aggregate: default UTC or explicit sessions unchanged; calendarMode=reviewed-archive selects existing MOEX M1 board/market calendar in same publication, requires complete padded coverage and returns evidence. Intraday only, no invented dates or daily session merge. Optional derivedCache hit/miss is diagnostic only.
- Derived cache table in separate optional schema moex482_chart: 128 slots, 1 MiB/body; not in the authoritative backup by design. Entries can be recalculated. Cache uses the latest relevant bar revision at the selected publication, so unrelated queue publications do not invalidate it. No index additions; actual plan/permissions pending live SQL acceptance.

### Preview 34 dividend catalogue
- POST /archive/v1/dividends/ensure: operator only; provider (default moex). Registers full catalogue idempotently; refreshes completed catalogue after one day; existing explicit pause respected.
- companies: additional total, lastAmount, currency, lastRecord, lastBuy, nextRecord, nextPayment, source; only positive non-cancelled observations. Dates from source, no inference.
- read: optional exact symbol filter, same existing pagination and date validation.
- status: coverage per provider (discovered, checked, failed securities). No schema migration.

### Preview 35 reviewed exchange D1
- POST /archive/v1/charts/aggregate with minutes=1440 and calendarMode=reviewed-archive groups MOEX M1 by the reviewed calendar record trading date. Existing source/board/publication fence and range limits apply. Explicit/UTC mode is unchanged and must not be represented as official exchange D1.
- Each observed daily row: t (earliest full-session UTC open), tradingDate (ISO exchange date), o/h/l/c/v/count, expected/missing/complete (full day), requestExpected/requestMissing/requestComplete (clipped interval), calendar=reviewed-archive. Volume is null if any observed constituent lacks volume; whole-day missing bars are never fabricated.
- tradingDays covers every trading date with sessions intersecting the range, even if no bar exists; calendarEvidence.sessionDays contains full reviewed session boundaries. quality remains request-scoped. Cache key includes actual date-to-session mapping.
- Coverage is minute-observation coverage, not proof that a source must emit a candle for every minute. Modern reviewed Moscow archive only; no independently verified external calendar; no migration.

### Preview 36 calendars and periods
- Existing charts/aggregate accepts optional period=D1 (default), W1 or MN1; W1/MN1 require minutes=1440 and non-explicit calendar. Range limit is 90000 minutes for W1/MN1, otherwise unchanged 20000. Full-period calendar selection does not expand archive source scan.
- calendarMode=operator-calendar, calendarDocument={schema:1,series,venue,zone,source,records:[{date,status,intervals:[{open,close}]}]}. Exact series; 1..366 consecutive dates, up to 12 intervals/date, nonempty only for trading, known venue-zone compatibility, explicit IANA-compatible local offsets; attribution may begin a day before trade date and end a day after. Unknown/missing dates reject. No network lookup of source reference.
- calendarMode=published-schedule, calendarProfile=NYSE-CORE-2026|NASDAQ-CORE-2026|JPX-CASH-2026|HKEX-CONTINUOUS-2026|XETRA-CORE-2026-PARTIAL. Explicit operator selection of planned core sessions; NYSE/Nasdaq/JPX/HKEX 2026, Xetra through Dec 29. Do not use for extended sessions or incompatible instrument. No actual trading attestation.
- W1/MN1 rows include periodStart, periodEnd (inclusive), t (earliest full session), OHLCV, expected/missing/count, complete, requestExpected/requestMissing/requestComplete, days/completeDays. tradingDays and tradingPeriods include coverage only for missing buckets. Session groups require entire period dates, including closed days. noTradingSessions=true if validated imported/scheduled range has no sessions and no observations; no OHLC fabricated. All archive reads remain publication fenced.
- Operator calendar and published schedule fingerprint in cache identity; existing modes and formats retained. Derived aggregates are JSON export only, not insertion or display of a new canonical source series.

### Preview 37 incremental UTC and read admission
- Existing UTC aggregate without explicit sessions at default server startup uses a RAM day-tile cache. Same rows, quality and publication semantics; additional derivedCache=hit|partial|miss, tiles={total,ramHits,sqlHits,misses,scannedMinutes}, readMs. scannedMinutes is payload observations sent to reducer, not index tuples or total SQL work.
- Existing --chart-derived-cache enables optional persistence using the existing 128 slots; no schema upgrade. All calendar modes/explicit sessions use previous aggregate path. Cache identity includes exact clipped UTC date range and grouping interval; grouped revision probe is required for every request.
- POST /archive/v1/charts/performance (operator only) returns admission and tiles process-local counters, no credentials. Read admission applies to lookup/read/window/forward/aggregate; busy raises existing API error, caller may retry. Heavy read/aggregate limited to one.


### Preview 38 calendar incremental aggregates
- For minutes=1440 and validated non-explicit calendars, day envelopes are identified by the source series, exact clipped edges and that trading date's complete sessions. D1/W1/MN1 reuse the same day tiles. Calendar evidence remains returned for each request; a cache hit is not independent confirmation of a schedule or completeness.
- One repeatable-read marker and disjoint partition revision probe includes gaps; any recorded bar between day envelopes fails validation. Within-day off-session bars also fail the reducer. Interleaved D1 uses original path; interleaved W1/MN1 remains rejected.
- Response retains previous OHLCV, tradingDays, tradingPeriods and quality; adds tiles.kind=trading-day, total/ramHits/sqlHits/misses/scannedMinutes, readMs and derivedCache. UTC path remains compatible. Optional existing derived cache is disposable; no migrations.
