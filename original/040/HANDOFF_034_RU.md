# HANDOFF — MOEX StockForecast 4.0 Professional 034

## Текущая контрольная точка

`MOEX_StockForecast_034_FX_RISK_HISTORICAL_VAR_CANDIDATE`

Родитель: `MOEX_StockForecast_033_PORTFOLIO_CONSTRAINTS_COMBINED_STRESS_CANDIDATE`.

## Реализовано

1. DIV-05.8 — мультивалютный стресс портфеля с ценовыми, валютными и дивидендными шоками; разложение P/L и контроль сверки.
2. DIV-05.9 — исторические drawdown, VaR и Expected Shortfall с end-of-period external-flow adjustment.
3. DATA-08.1 — MOEX ISS dividend-history adapter с пагинацией, таймаутом, проверкой host и ограничениями пригодности событий.
4. DATA-08.2 — versioned snapshot diff для корпоративных событий без выдумывания historical knownAt.
5. DATA-10.1 — официальный фондовый календарь MOEX ISS, year-split pagination и отдельный current-session settlement-code endpoint.
6. DATA-10.2 — история изменений официального календаря.
7. STAGE65.7 — независимые NumPy/SciPy fixtures для 49 индикаторов.

## Важные ограничения

- Live MOEX ISS requests в среде разработки заблокированы DNS (`Temporary failure in name resolution`). Реальные данные не загружены.
- Browser integration проверена на mocked HTTPS responses; это не live API acceptance.
- ISS dividend-history endpoint не даёт в этом адаптере ex-date, paymentDate и historical publication timestamp; эти события помечены как непригодные для Total Return/Backtesting до дополнительного подтверждения.
- Settlement-code endpoint описан MOEX как справочник текущей сессии. Не экстраполировать его на исторические даты и не предполагать T+1 для всех инструментов.
- FX marks пользовательские; источник не аутентифицируется. No implicit FX cross-rates.
- VaR/ES — исторические эмпирические метрики, не прогноз и не гарантия будущих потерь.
- Независимая формульная проверка покрывает 49/300 индикаторов; остальные ещё не сертифицированы.
- Branch coverage не измерено. Межсессионная блокировка MASTER не проверена.

## Следующие задачи 035

- Исторические/официальные FX adapters с as-of и known-at provenance.
- Интеграция multi-currency stress и path risk непосредственно с Backtesting equity series.
- DATA-08: полный корпоративный actions feed (ex-date, payment date, announcement/known-at), если доступны официальный endpoint и схема/доступ.
- DATA-10: инструментально-зависимые settlement-date shifts и календарь нерасчётных дней по валютам.
- STAGE65.7: расширить независимый reference coverage с 49 до 300 индикаторов и увеличить parameter edge cases.
- Branch coverage, performance gates, persisted scenario versioning.
- Live API acceptance после устранения DNS/network policy restriction.

Продолжать строго от 034. Не создавать параллельный MASTER. RELEASE не присваивать без live-source, browser acceptance, branch coverage и полного indicator certification.
