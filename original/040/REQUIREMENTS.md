# Stage 65.3 requirements (NON-RELEASE)

INT-01 explicit FX mapping and units, exact date coverage, no imputation; INT-02 strict CSV event metadata and duplicate detection; INT-03 cancellable FX provider bridge with row provenance and mixed-board rejection; RULE-01 bounded nested Boolean groups and legacy formula compatibility; UI-01 global/workspace menu ordering with all pages accessible; QA-01 independently implemented reference comparisons and reproducible regression; RELEASE-01 do not approve before browser, live provider and functional/math gates.

## Historical requirements

# Stage 65.1 requirements (NON-RELEASE)

EX-01 prior-close causal orders; EX-02 Market/Limit/Stop DAY and gap rules; EX-03 long and short, lot/volume/fee/slippage, frozen opening funding; EX-04 explicit dated FX and base cash; EX-05 split and ex-date distributions; EX-06 margin reserve/deficit warning and entry block; EX-07 bounded cancellable worker/profile/export; EX-08 alias and component labels with old IDs/defaults; EX-09 reproducible offline QA. No claim of actual broker execution or final release.

# MOEX Stock Forecast — Stage 63.1 Model & Chart Integration (NON-RELEASE)

**Актуальный файл запуска:** `MOEX_STAGE64_1_MULTICURRENCY_RISK.html`. Старые HTML в архиве — контрольные версии. Сохраните резервную копию прежних пользовательских данных, затем импортируйте её в новой сборке: хранилище file:// зависит от пути файла и браузера. Для запуска не нужны BAT, EXE, PowerShell, Python, CDN.

## Новые функции
- Прогноз: 30 методов и вариантов в Evidence Center, 8 новых (harmonicTrend, holtWinters, arLevel, knnAnalog, huberTrend, alphaBeta, directRidge, kernelTrend). Настройки gamma (0 < gamma ≤ 1), neighbors (1–50), huberK (0 < K ≤ 10). Для KNN/direct Ridge требуется достаточное число полностью созревших исторических целей; для сезонных моделей минимум два цикла. Ошибка недостаточной истории не заменяется другим прогнозом. В центре проверки выберите подходящие модели; основной ансамбль остаётся опциональным и локальным.
- Профессиональная лаборатория → «Рабочие пространства и наследование»: JSON v1/v2 совместимы, v3 добавляет `timeframes` и `tickerTimeframes`. Приоритет: default → global → workspace → ticker → workspaceTicker → timeframe → tickerTimeframe. Пример в `registry/workspace-profile-example.json`. D1 используется для snapshot, W1/M1 — для основного графика. Периоды заданы в свечах выбранного интервала.
- «Профессиональная лаборатория» → включите единый расчёт → «Панели основного графика». Выберите интервал, алгоритм, уникальное имя экземпляра, параметры и стиль. Нажмите «Добавить / заменить панель». Можно создать две панели RSI с периодами 7 и 28. Отдельные панели появляются под главным графиком «Технический анализ» в соответствующем интервале при следующем открытии. Редактируйте/удаляйте через список. До 8 панелей на интервал (ресурсный лимит). Цвет относится к первой серии; остальные серии получают различимые цвета. Неизвестный объём не подменяется нулём в агрегированных данных нового ядра.
- Каталоги: 300 технических записей (включая варианты), 150 финансовых метрик, 61 свечное условие, 30 фигур, 50 шаблонов стратегий. Нового расширения этих каталогов в данной версии нет.

## Проверки и ограничения
3948 модульных/VM-проверок в 23 наборах, 0 ошибок; 20 встроенных скриптов проверены на синтаксис и CSP. Реальный запуск браузера заблокирован ERR_BLOCKED_BY_ADMINISTRATOR; действия в интерфейсе не подтверждены браузерной приёмкой. Реальные API и полная независимая математическая валидация не проверены. Новый график не переносит все параметры в Backtesting/FastAPI/WORLD; PWA и полная визуальная компоновка ещё не реализованы. Сборка не релиз.

## Архивная документация (не использовать как указание текущего файла запуска)

# Stage 58.1 — Integrated Research / NON-RELEASE

Запускайте `MOEX_STAGE58_1_INTEGRATED_RESEARCH.html`. 250 алгоритмов, 61 свечное условие, 30 направленных фигур, 50 шаблонов стратегий, 84 финансовые метрики, 9 моделей отдельного центра проверки. 3204 проверок, 0 ошибок. Браузерная приёмка заблокирована, внешние API не проверены. Предыдущие сборки — архивные.

Скринер формул и алерты: профиль JSON (старый профиль совместим). Пример `{"source":"provider","tickers":["SBER","GAZP"],"formula":"RSI(P1)","variables":{"P1":14},"mode":"above","threshold":50,"years":3,"closedOnly":true,"asOf":null,"interval":300,"maxBars":1000}`. `source=imported` по умолчанию (до 300). `provider` — до 50 явно заданных тикеров, только автономный режим акций D1; фактическая глубина/кэш/порядок/квоты зависят от общих настроек. Запросы последовательно через существующий Provider Manager, с отменой при уходе из раздела. `closedOnly` исключает текущий день по Москве, не гарантирует окончательность данных или отсутствие устаревших свечей. В отчёте фактический cutoff, источник, диапазон истории и ошибки по тикерам; сигнал только на новой свече. Нет фоновой службы. Исторический cutoff не гарантирует доступность нужной глубины. При offline-профиле используется локальная цепочка.

Фундаментал: 84 показателя, 50 полей ввода, данные одной компании; full EV дополнительно включает preferredEquity и minorityInterest (указать ноль только если действительно отсутствуют), tangible book вычитает нематериальные активы и привилегированный капитал. Суммы и расходы в единицах валюты, положительные величины расходов, prior — сопоставимый период. Нет автоматического получения отчётности. Новые модели: SES, damped Holt (phi), медианный дрейф, AR(1) лог-доходностей (ограничение коэффициента). Рейтинг на walk-forward — исследовательский, не доказанная точность.

## Архивная документация прежних версий (не инструкции по запуску текущей сборки)

# Stage 57.1 — Formula Signals / NON-RELEASE

Запуск: `MOEX_STAGE57_1_FORMULA_SIGNALS.html`. Новый раздел «Скринер формул и алерты»: редактируемая JSON-конфигурация, 4 условия, до 300 импортированных инструментов, историческая дата, сохранение профиля, экспорт JSON. Первый проход запоминает дату; последующий сигнал только на новой свече. Опрос не загружает котировки и завершается при уходе из раздела. `asOf=null` для опроса. 50 шаблонов стратегий, 236 индикаторов. В портфельной лаборатории TWR/XIRR из журнала и точных оценок `[{"date":"2025-01-01","prices":{"SBER":100}}]` (нужно минимум две даты и оценка в каждую дату внешнего денежного потока после начальной; потоки считаются в конце дня). Цены вводятся вручную. Automated checks: 3030, failures: 0. Browser BLOCKED; no live API or independent full mathematical certification.

## Previous documentation (Stage 50.1)

# Requirements

- One autonomous HTML; no mandatory CDN or installer.
- Maintain existing functions and data compatibility; verify regression.
- Unified configurable indicator engine with formulas and parameter metadata; target 200+ independent algorithms, 60+ candle patterns, 30+ chart patterns.
- User-selectable inputs, weights, timeframes and profile hierarchy; safety/data constraints mandatory.
- No future data, invented market data or unverified accuracy claims.
- Validate every algorithm against independent reference, test UI and integration, complete data/provider controls, all downstream analysis and full acceptance gates.

See MASTER_PLAN.md and REQUIREMENTS_MATRIX.json for stage state.

## Stage43.2 additions
- Research formula and pattern parameters, simulator and optimizer settings persist in validated named profiles.
- 200 registry entries, 61 candle rules, 6 chart figure rules. Never count generated periods as separate indicators. Distinguish standard algorithms and explicitly named variants/descriptors.
- Formula evaluation cannot execute arbitrary JavaScript; bounded workload, causal prefix test, next-open execution; independent chronological holdout for parameter selection.
- Retain all prior sections; do not claim full integration or mathematical certification before evidence. Stage42 figure target, visual builder, hierarchy, legacy migration, full QA and other stages remain incomplete.

## Stage46.2 additions
- Per-ticker snapshot inheritance, opt-in compatibility; no claim of full engine parity.
- Pair inputs must be ordered unique dates; no forward fill.
- Multi-axis optimization and ridge use train-only selection/fit with chronological holdout.
- Provider rates are bounded by client policy, not claimed API guarantees.
- Browser and live API gates remain required.

## Stage 48.2 additions
- FIG-30: thirty causal directional figure detectors, all trigger/prefix/flat fixtures; canonical reference acceptance pending.
- EVID-01: five rolling fixed-window model benchmarks with naive baseline, cutoff, configurable parameters, export; independent final holdout pending.
- CORP-01: manual as-of split and cash adjustments, raw provenance; no automatic events.
- FUND-01: 24 metrics on dated manual JSON statements, missing values null; no automated reports.
- PORT-01: TWR/XIRR calculator with explicitly end-of-interval flows; not integrated ledger.


Stage50.1 additions: whole-lot next-open simulation with independent entry/exit, shared cash, prior-volume participation proxy and fixed initial weights; normalized CSV and cash journal with strict dates and duplicate ID rejection; 54 manual financial ratios; 216 registry entries. Legacy integration and browser gate remain.


## Stage 59.1
- 262 зарегистрированных расчётных алгоритма (+12): геометрическая и RMS доходность, Хьюбер, энтропия трёх состояний, середина диапазона, регрессия изменения на предыдущий уровень, знаковая доля тела свечи, средний абсолютный гэп, HHI/энтропия объёма, отношение объёма растущих/падающих свечей, взвешенный диапазон.
- Основной «Технический анализ»: включите «Единый расчёт локального snapshot» в «Профессиональной лаборатории», сохраните область. Существующие линии вычисляет реестр; применяются глобальные и тикерные периоды, единица периода — свеча текущего интервала. Старый режим по умолчанию, FastAPI и WORLD не мигрированы. При ошибке большинства расчётов возвращается пустой ряд с диагностикой; агрегатор прежнего графика остаётся прежним.
- «Центр проверки прогнозов»: задайте долю периода выбора, минимум точек и MAE/RMSE/MAPE; кнопка «Выбрать модель и проверить на отложенном периоде». Модель выбирается только по созревшим до отсечения целям, затем её ID заморожен. Скользящие переобучения используют доступную на каждом origin историю. Повторное подбирание настроек по holdout нарушает независимость.
- «Отчётность и доходность»: 124 метрики, 71 входное поле, поиск и фильтр рассчитанных метрик, CSV/JSON. Отображение ограничено 1000 строками; CSV полный. CFI/CFF со знаком; аренда только сверх долга; maintenanceCapex и acquisitionsCash вводятся отдельно. Данные ручные; автоматическая проверка отчётности и даты цены не выполнена.
- «Новости»: раскройте «Настраиваемая новостная аналитика», включите пользовательский словарь и отредактируйте JSON (positive, negative, uncertain, points, neutralBand, sourceWeights, categoryWeights). Буквальные фразы без регулярных выражений, один балл за уникальное совпадение; веса 0–2. Категории и эмитенты прежние; это эвристика, не вероятность и не прогноз. Изменение правил переклассифицирует и исторические новости.
- 3386/3386 автоматических проверок, 19 наборов; 20 скриптов проверены на синтаксис и CSP. Браузерная проверка BLOCKED, реальные API и независимая сертификация не пройдены. NON-RELEASE.

## Stage 60.1 — Research Integration (NON-RELEASE)
- 274 записи реестра технических алгоритмов (+12), включая статистические оценки и варианты. 2204 проверки вычислительного ядра. Независимая проверка и аудит дубликатов всего накопленного реестра не завершены.
- «Отчётность и доходность»: 150 метрик, 71 исходное поле. Кнопка «Шаблон CSV» формирует заголовок с обязательными periodEnd, publishedAt, standard, periodType, currency, source и доступными числовыми полями. Заполнить строками, разделитель `;`, десятичная точка или запятая, кавычки для текста с разделителем. Пустые числовые клетки остаются null. Импорт загружает данные в JSON-редактор, после чего задайте дату отсечения и нажмите «Рассчитать показатели». Не является автоматической загрузкой МСФО/РСБУ. Упрощённые чистые операционные активы исключают cash и недолговые обязательства; оборотный капитал без денежных средств исключает cash и краткосрочный долг.
- «Центр проверки прогнозов»: 12 моделей/вариантов, в т.ч. средняя лог-цена, взвешенный дрейф, уровень Холта без экстраполяции. Для получения истории снимите «Только импорт», задайте годы, лимит свечей и дату отсечения. По умолчанию исключается текущий день по Москве; для исторической даты сначала отсекается история, затем применяется лимит. Дубликаты и неверный порядок дат отклоняются. В экспорт включаются источник, диапазон дат и число свечей. Серверный источник может быть неизвестен. Удалённый провайдер может не иметь нужной глубины и исторических ревизий. Модели центра не включены в основной ансамбль.
- 3551/3551 проверок в 20 наборах; 20 встроенных скриптов проверены на синтаксис и CSP. Браузерная приёмка BLOCKED. Реальные API, независимая математическая сертификация и полная интеграция старых разделов не выполнены. Stage 60.1 — номер контрольной точки, PWA не реализована.


## Stage 61.1 additions
- REQ-61-01: common-fold local main forecast, selectable models and validated weights; each historical weight uses matured errors only.
- REQ-61-02: score direction with weighted configurable formula rules, min coverage, no probability claim.
- REQ-61-03: source selector in DSL without dynamic JavaScript.
- REQ-61-04: preserve predecessor indicator IDs and model registry consistency.
- REQ-61-05: retain autonomous HTML; browser/live API gates remain open.

## Stage 62.1 additions
- Maintain all 300 indicator IDs, prior model IDs, and old navigation. Version 1 profile compatible; version 2 named workspace and per-ticker overrides with source trace; reject invalid scope identifiers and invalid inherited parameter order.
- Twenty-two evidence methods/variants, configurable seasonal/robust/regularization/noise settings, common origin comparison and explicit errors for insufficient training.
- No claims of live predictive quality, complete settings hierarchy, or layout designer. Browser acceptance remains a release gate.

## Stage 64.1 additions
MC-01 strict dated multi-currency ledger with 11 event types and per-currency cash balances; MC-02 explicit FX, split basis preservation, confirmed per-share dividend quantity; MC-03 exact dated marks and FX, cutoff, external-flow dates, TWR/XIRR; MC-04 historical volatility, Sharpe, Sortino, drawdown, nearest-rank VaR and inclusive-tail ES; MC-05 deterministic price/FX scenario stress; MC-06 optional persisted JSON profile with validation and export; MC-07 bounded workload and 56 new automated checks. All implemented in local preview, pending browser acceptance; no automatic issuer/FX ingestion, tax determination, live APIs, server changes or short execution.


## Stage 65.2 additions
- S652-01: optional fixed entry lot count, partial/all-or-none simulated DAY fills with no future-volume data.
- S652-02: bounded visual rule groups AND/OR and CROSSUP/CROSSDOWN, existing safe DSL; entry and exit independent.
- S652-03: independently generated full-series reference fixture for 34 indicator IDs across 3 synthetic datasets.
- S652-04: measure observed V8 function coverage separately from branch coverage, preserve all predecessor IDs and original navigation.
- S652-05: keep NON-RELEASE while browser/live/API/full certification gates remain open.


## MASTER 001 integration
Legacy requirements and coverage backlog preserved in `evidence/STAGE36_24/`. Current integration evidence: `reports/MERGE_REPORT.json`. Release remains blocked.

## Дополнительные требования от 05.12.2026 — STAGE65.11 (Dividend portfolio)
DIV-01 (TESTED): оптимизация целых лотов в RUB по ожидаемому/стрессовому дивидендному доходу; ограничения бюджета, комиссий, резерва, долей эмитента/сектора; прозрачный статус доказательства оптимума; налоги, календарь введённых выплат, реинвестирование, цель дохода, отчёт; изолированный ввод/экспорт и RU/EN. DIV-02 (PARTIAL): MOEX ISS с отменой и политикой поставщиков, явное происхождение, исторические суммы и будущие отсечки раздельно; реальные API, сплиты, торговые даты и полнота истории требуют приёмки. DIV-03 (NOT_STARTED): интеграция с достоверной отчётностью эмитентов, риском, устойчивостью выплат и ledger; независимая браузерная/математическая приёмка. Не считать условный пример или прошлую доходность реальным прогнозом.


## DIV-02 candidate (not MASTER)
Explicit split metadata in candidate JSON: `splits: [{date, ratio, knownDate, source}]`, ratio = new/old shares. Only use unadjusted dividend inputs and verified actions. Same-day dividends assumed post-split. Settlement helper requires complete actual settlement calendar; no automatic entitlement claim. Browser/live API/coverage remain unverified.


### DIV-02: календарь расчётов (PARTIAL)
В расширенном JSON кандидата задайте `settlementCalendar`: `from`, `through`, `complete: true`, `source`, `sessions` (массив `tradeDate`, `settlementDate`). `futureRecordDates` содержит даты отсечки (`date`). Кнопка проверки показывает последний день покупки по предоставленному календарю; необходима последующая неподходящая сессия. Полнота календаря заявляется пользователем, не проверена биржей. Повторная корректировка строк с `splitAdjustment` запрещена. Реальные API и браузер не проверены.


## DIV-02 — provenance and quality metadata (Run 12)
Imported dividend-history quality metadata is treated as a user claim, not independent evidence. The interface validates count/frequency consistency, rejects invalid metric ranges and future-dated coverage, displays the claimed coverage interval and source, and always labels the source as unverified until independently confirmed. An imported `verified: true` property does not change that status. Live issuer/exchange completeness remains unverified.


## STAGE65.5 — Data integrity / MOEX ISS boundary (PARTIAL)
- Implemented strict validation of the ISS JSON envelope and block shape. Required history columns, unique safe column names, exact row widths and bounded row counts are checked before normalization.
- MOEX daily history candles now carry explicit row-level provenance, including source provider, market group, ticker, board, trade date, request interval and retrieval timestamp.
- Cached legacy rows without historical retrieval metadata are marked `legacy-cache`; missing timestamps are not reconstructed or fabricated.
- Provider Policy page exposes an official ISS index probe and a bounded in-memory request journal. Simulated HTTP 429 and network failure browser tests pass.
- Not closed: live MOEX/Alor/Finam/T-Invest responses, cross-provider discrepancy gate (DATA-06), full event and adjusted-price verification, complete calendar and direct `file://` acceptance. Live ISS was BLOCKED by DNS resolution failure in the execution environment. See `reports/DATA_PROVIDER_GATE_STAGE65_5.json`.

## MASTER 034 additions

- FX stress requires explicit base-currency-per-unit rates, rate date, known-at date, source label, and bounded freshness; no implicit cross-rate conversion.
- Historical risk metrics must remove end-of-period external cash flows before computing interval returns; VaR/ES sample adequacy warnings are mandatory.
- MOEX ISS stock-calendar adapter must request all days, paginate, split ranges by year, and fail closed on incomplete date coverage.
- Settlement-code adapter must preserve the actual trading date returned by the current-session endpoint and must not infer historical universal T+1 dates.
- MOEX ISS dividend-record history must remain ineligible for look-ahead-safe Total Return until ex-date, payment date and historical publication/known-at data are independently available.
- Corporate-action/calendar snapshot diffs must distinguish first observed time from historical issuer publication time; feed removal is not proof of cancellation.
- Independent indicator certification coverage must be reported by exact indicator ID count; current reference coverage is 49/300, not complete.

## MASTER 036 additions

- DIV-05.13: portfolio valuation must reconcile local-currency and FX components to period investment P&L after end-of-period external flows; no missing FX carry-forward.
- DIV-05.14: saved Backtesting adapter must preserve run/strategy identity and require explicit base currency, cash-flow timing and fee/tax/dividend inclusion flags where absent.
- DATA-08.5: issuer corporate-action import must validate schema, source envelope, HTTPS URI and timestamps; it must not claim source authentication.
- DATA-08.6: split replay must be point-in-time by effective date and knownAt; date-only cutoff is start-of-day UTC unless an explicit timestamp is supplied.
- DATA-10.4: instrument settlement calendars must be versioned, range-checked, sorted, duplicate-free and exact-keyed; removals must not imply cancellation.
- QA-036: malformed import fuzzing, Node V8 branch gates, offline browser acceptance and writer-lock integration tests.
- STAGE65.7: 59/300 indicators have independent NumPy/SciPy references; remaining catalog certification is outstanding.

## MASTER 037 additions

| Requirement | Status | Evidence / limitation |
|---|---|---|
| Backtesting-to-ledger exact reconciliation | IMPLEMENTED / TESTED | `SF4Multi.reconcileBacktestLedger`; exact dates and external flows; no interpolation |
| Accounting basis / double-counting protection | IMPLEMENTED / TESTED | Explicit fees/taxes/dividends flags and full ledger coverage; flags are user-declared |
| Economic event P&L attribution | IMPLEMENTED / TESTED | Security-price, dividend, coupon, fee, tax; realized gross is memo-only subcomponent |
| Saved Backtesting import | IMPLEMENTED / TESTED | Local API and JSON file; metadata explicitly confirmed |
| Bank of Russia daily FX adapter | IMPLEMENTED / MOCK-TESTED | XML_daily.asp; live fetch not verified; CORS may block browser request |
| Point-in-time FX publication history | PARTIAL | CBR XML endpoint lacks historical publication timestamp; knownAt is retrieval/import time |
| Multiple multi-currency TWR/XIRR flows | TESTED | Multiple deposits/withdrawals and ambiguous XIRR root behavior |
| Independent indicator references | PARTIAL | 80/300 indicators; 220 remain |
| Native multi-tab persistence | NOT VERIFIED | Browser file/http navigation blocked; shims tested |
| Server-side optimistic concurrency | NOT IMPLEMENTED | No server write backend in this standalone project scope |
