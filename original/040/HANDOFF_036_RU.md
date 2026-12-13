# HANDOFF — MOEX StockForecast 4.0 Professional 036

## Точка продолжения

`MOEX_StockForecast_036_NET_RETURN_FX_ATTRIBUTION_CANDIDATE`

Parent: `MOEX_StockForecast_035_POINT_IN_TIME_FX_BACKTEST_RISK_CANDIDATE`  
Parent ZIP SHA-256: `a4188315d9220e6ce81896deb1d3133227cc42e19c5468e19798344249059652`

## Что сделано

1. `SF4Multi.value()` теперь выдаёт TWR/XIRR и точную по валютным корзинам атрибуцию локального и FX-компонентов.
2. `SF4Multi.adaptBacktestToMulticurrency()` принимает сохранённый Backtesting Pro equity, сохраняет strategyId/positionQuantity, рассчитывает TWR/XIRR и path risk. Отсутствующие базовая валюта, flow convention и accounting flags должны задаваться явно.
3. Добавлен импорт/экспорт issuer corporate-action feed v1 с проверкой source envelope, HTTPS URI, retrievedAt и knownAt. Аутентификации источника нет.
4. Добавлен point-in-time split replay с as-of cutoff, OHLC/volume adjustment и журналом применённых/исключённых событий.
5. Добавлен instrument settlement calendar v1: строгая схема, диапазон, точные instrument keys, duplicate/order checks, coverage и snapshot diff.
6. Добавлен Web Locks exclusive writer wrapper для локальных мутаций и перечитывание persisted store внутри lock.
7. Добавлены fuzz-тесты, browser acceptance и независимые NumPy/SciPy эталоны для 10 дополнительных индикаторов.

## Критическая методика knownAt

Для исторических дневных оценок date-only cutoff теперь консервативно означает начало UTC-даты. Если нужно включить событие, опубликованное в течение сессии, передавайте точный timestamp через `fxOptions.cutoffs` или `splitReplay options.cutoffs`. Не используйте end-of-day cutoff для дневного бара, если timestamp закрытия рынка не подтверждён.

## Файлы

- `src/multicurrency-engine.js`
- `src/multicurrency-ui.js`
- `src/dividend-engine.js`
- `src/dividend-ui.js`
- `src/iss-provider.js`
- `src/stage35_4_base.html`
- `tools/build.py`
- `tools/coverage_gate_036.py`
- `tools/browser_acceptance_036.py`
- `tools/reference_stage65_3.py`
- `tests/*-036.cjs`

## Проверки

- `python tools/verify_checkpoint.py`
- `python tools/coverage_gate_036.py`
- `node tools/audit-indicators.cjs`
- `python tools/browser_acceptance_036.py`
- `python tests/browser_stage035.py`
- `python tools/verify_master.py` — после обновления metadata.

## Ограничения

- Live API не проверен.
- Native multi-tab Web Locks не проверен: browser harness использовал DOM/storage shim; Web Locks path проверялся serializing API shim.
- При отсутствии Web Locks статус `tab-local-only`; не редактировать один локальный профиль из нескольких вкладок одновременно.
- Серверная блокировка API write не подтверждена.
- 59 из 300 индикаторов имеют независимые математические эталоны.
- Все импортированные источники событий/календарей остаются unverified.

## Следующая очередь — 037

1. Импорт реальных сохранённых Backtesting runs из API/локального архива с явным маппингом метаданных.
2. Сверка ledger-based performance против Backtesting equity curve без двойного учёта.
3. Разделение local P&L на security-price, dividend, tax, fee и realized components при наличии точного event ledger.
4. Реальные исторические FX adapters с публикационным timestamp и provenance.
5. Реальные issuer event adapters с announcement/knownAt/ex-date/payment date и первичными документами.
6. Native Web Locks acceptance в поддерживаемом браузере и серверный optimistic concurrency/version check.
7. Расширение математических эталонов 59 → 100 → 150 → 300.
8. Полный browser branch coverage и миграция/rollback persistence.

Статус выпуска остаётся `CANDIDATE · NON RELEASE` до закрытия live-data, source-authenticity и concurrency blockers.
