# Передача разработки — MOEX StockForecast 4.0 Professional 035

## Контрольная точка

`MOEX_StockForecast_035_POINT_IN_TIME_FX_BACKTEST_RISK_CANDIDATE`

Родитель: `MOEX_StockForecast_034_FX_RISK_HISTORICAL_VAR_CANDIDATE`

Статус: `CANDIDATE · NON RELEASE`.

## Что сделано

1. DIV-05.11: point-in-time FX alignment по `rateDate` и `knownAt`; без look-ahead и без интерполяции; аудит выбранных курсов.
2. DIV-05.12: прямой risk bridge от сохранённого Backtesting Pro equity curve к VaR/ES/просадке с внешними потоками.
3. DATA-08.3: нормализация announcement/knownAt/ex/record/payment/effective dates и фильтрация корпоративных событий по временному cutoff.
4. DATA-08.4: версионируемые снимки событий эмитента; removed-from-feed не равен отмене; повторное появление записывается отдельно.
5. DATA-10.3: дата расчёта только по точному instrument/market/board/currency/settleCode матчу; T+N не выводится.
6. UI: панели исторических FX/Backtesting risk, corporate action timeline и instrument settlement.

## Проверенная база

- Родительский ZIP SHA-256: `1ee3fe382ea3f8e88178550bc91f609071bc81fcfe64deb49f8379238fb48646`.
- Родительский HTML SHA-256: `cf0d1a2db4b3481e5820a63005c9bafb6f0baf23c1e2508317c824cda02d3e8c`.
- 78 Node.js suites пройдены.
- 27 legacy suites / 397 проверок — результаты в `reports/LEGACY_REGRESSION.json`.
- Chromium: все 29 навигационных страниц, 3 новых сценария 035 и регрессия 034.
- 28 inline scripts / 30 CSP hashes.
- Детерминированная сборка подтверждена.

## Ограничения

- FX provider labels и `knownAt` являются входными метаданными, их происхождение не аутентифицируется.
- Для live MOEX ISS в предыдущем цикле был DNS failure; в этом цикле реальные сетевые данные не подтверждались.
- ISS dividend history не содержит надёжной полной временной шкалы announcement/ex/payment для всех событий.
- Instrument settlement resolver работает только с импортированным точным календарём; это не автоматическая загрузка официального historical settlement feed.
- Независимая математическая проверка индикаторов остаётся 49/300; покрытие ветвлений не измерено.
- Node V8 branch gate для трёх изменённых engine modules: PASS (82,78% / 66,53% / 83,69%); это не покрытие всего браузерного UI.
- Межсессионная блокировка записи MASTER не подтверждена.

## Следующая работа — 036

1. DIV-05.13: FX performance attribution / TWR/XIRR with point-in-time FX and explicit fee/tax treatment.
2. DIV-05.14: Backtesting-to-multicurrency profile adapter, including strategy id, base currency, equity curve and external flows.
3. DATA-08.5: corporate-action source adapters with issuer announcement records when schema/source supplies them; never infer missing dates.
4. DATA-08.6: split adjustment replay with as-of versions and per-bar knownAt controls.
5. DATA-10.4: imported instrument-specific settlement calendar schema validation/export and coverage checks.
6. STAGE65.7: expand independent indicator reference fixtures from 49 toward 300, prioritizing core indicators and multiple edge datasets.
7. QA: branch/condition coverage, fuzzing for imported JSON, migration/rollback tests, inter-session writer lock.
8. Live provider gate only after DNS/network access is available.

## Правило продолжения

Продолжать от этой контрольной точки. Не создавать параллельную ветку и не менять подтверждённый родительский архив. Не присваивать RELEASE до live-data, browser, math, branch coverage и writer-lock gates.
