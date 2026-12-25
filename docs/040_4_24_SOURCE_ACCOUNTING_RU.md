# MOEX StockForecast 040.4.24 — Source Intelligence & Accounting Completeness
19.12.2026. CANDIDATE; Release Gate BLOCKED. Основа 040.4.23 сохранена. Автономный HTML без установки, SQL — необязательный локальный мост.

## Изменения
| Компонент | Контракт | Проверка |
|---|---|---|
| Качество D1 | Явный период, ISIN, рынок, доска, валюта, источники; отдельно разрывы календаря, closed/halted, незавершённые и пропущенные сессии, расхождения; точные десятичные OHLCV | Node |
| MOEX ISS | history.columns/data, BOARDID/SECID/TRADEDATE, OHLCV raw, без угадывания валюты/ISIN; HTTPS без редиректов, 1 страница | Синтетика; прямой HTTP 503 |
| ЦБ РФ | XML_daily, CharCode, Nominal, Value, дата действия; RUB за единицу, 8 знаков; без DTD/сущностей/UTF-16; курс справочный | Реальные байты за 18.12.2026, 54 валюты |
| Календарь | Проверенный JSON дат и интервалов, settlementDate, защита от пересечения, отдельные доски; атомарный документ + реестр исполнения 421 | Синтетика; SQL не принят |
| Модели | qualityModels на каждом origin сопоставляет raw свечи и проверенный календарь; блокирует неполноту | Node с фактическим ядром |
| Контекст счёта | Только добавление ISIN; неизменны прежние валюта/лот/рынок/доска; optimistic previous hash, advisory lock, прежний origin | Python, SQL отложен |
| Ожидаемый налог | Append-only, привязка к открытому требованию, gross/currency/amount/evidence; ревизии, блокировка устаревшей записи | Node + Python, SQL отложен |
| TWR/XIRR | NAV до/после вычисляется из PIT журнала с одинаковыми оценками; отсутствие границ, позднее событие, несовместимая сумма или одновременная не-денежная операция блокируют итог | Node |

## Официальные материалы
* https://www.cbr.ru/development/SXML — формат XML_daily.
* https://iss.moex.com/iss/history/engines/stock/markets/shares/boards/TQBR/securities/SBER.json?from=2026-12-10&till=2026-12-11 — прямой запрос HTTP 503.
* https://www.moex.com/n95564 — расписание 2026.
* https://www.moex.com/n106462 — расписание 2027.
* https://fs.moex.com/f/24030/podrobnyy-kalendar-2027.pdf — подробный календарь сделок и расчётов, прямое получение PDF HTTP 503.
Торговые выходные, дата торгов и дата расчётов различаются. Не выводить статус из наличия свечи или производственного календаря. rawHash доказывает целостность, не подлинность. Review-document — операторское свидетельство, не электронная подпись. MOEX требует проверку финальности оператором; CBR effective date не является датой наблюдения. CBR FX справочный, не цена исполнения. Сравнение точное без толеранса; одинаковые единицы (цена за акцию, объём в штуках), board/ISIN/currency нужно проверить. Два ряда не доказывают независимость поставщиков.

## Автономный HTML
Открыть dist/MOEX_StockForecast_040_4_24.html, включить PIT. На странице качества «Качество источников / календаря», examples424/SYNTHETIC_QUALITY.json. Выполнить, экспортировать полный JSON. Таблица отображает до 2000 строк. Все примеры синтетические, не реальные котировки.
«Прогнозы с контролем качества raw» — пакет {model,quality,modelSource}; один календарь, from/to покрывает origin; сверяется через локальную дату каждого origin. Legacy режим не получает автоматически новый контроль. 
«NAV: ревизии ожидаемого налога» — SYNTHETIC_TAX_REVISIONS.json. Явный expectedTaxes с currency/gross/amount/evidenceId/publication/knownAt. Несовпадение требования блокирует NAV.
«TWR/XIRR: вычислить NAV на границах потоков» — SYNTHETIC_LEDGER_PERFORMANCE.json. boundaries содержат origin и evidenceId; поток известен в точный момент at=knownAt=origin. Поздние исторические события и неполные оценки блокируют цепочку. Не подделывать origin. Нулевая/отрицательная база подчинена ограничениям TWR/XIRR.

## PostgreSQL 19 (только тестовая база до приёмки)
1. Backup существующей базы. Не применять к рабочей до проверки. Бесплатный psycopg: python -m pip install -r pgarchive/requirements.txt (если отсутствует).
2. Убедиться, что создана отдельная пустая БД moex424_test_* и роль moex416_runtime с ограничениями. python tools/accept424.py --initialize-empty-test. Для ранее проверенной тестовой schema8 применить upgrade_424.sql и grants_424.sql от владельца. Не запускать старые мосты после обновления.
3. python pgarchive/server424.py --check, затем python pgarchive/server424.py. Слушает только 127.0.0.1:8786, токен сеанса в консоли. Открыть http://127.0.0.1:8786, включить SQL в настройках.
4. В существующем реестре evidence зарегистрировать review-document: проверенные байты и описание источника, board, ticker, ISIN, currency, единицы, диапазон и финальность.
5. Загрузка (без записи):
   python pgarchive/fetch424.py cbr-daily cbr_20261218 --start 2026-12-18
   python pgarchive/fetch424.py moex-history sber_20261210 --ticker SBER --board TQBR --start 2026-12-10 --end 2026-12-11
   python tools/prepare424.py moex-history raw.data context.json REVIEW_ID packet.json
   Для MOEX context {market:"shares",board,ticker,isin,currency}; CBR context {}; calendar provider reviewed-calendar, context {market,board,zone,source,evidenceId}; raw JSON — список дат {date,status,intervals:[{open,close}],settlementDate} (settlementDate только для trading).
6. PIT «SQL: предпросмотр / импорт документа источника»: packet.json, preview:true. Проверить rows. Для записи preview:false, expectedId равен хешу предпросмотра. Проверенные пакеты SQL не подмешиваются в прежние котировки. Календарь записывается атомарно в реестр исполнений. «SQL: документы на origin» {ids:[ID],originId:ID}; «SQL: контроль качества пакетов MOEX» {snapshot:{ids:[ID_календаря,ID_истории],originId:ID},quality:{from,to,isin,market,board,zone,currency}}. Только MOEX; независимое сравнение — offline quality.
7. «SQL: добавить инструменты в контекст» {context:{account,market,board,zone,evidenceId,instruments:[{isin,currency,lotSize},...]},expectedPrevious:HASH}. Список только расширяется.
8. «SQL: ревизия ожидаемого налога» {account,entitlementId,currency,gross,amount,evidenceId,expectedPrevious:null} (при ревизии ID предыдущей). Проверяется открытое требование через replay; SQL snapshot использует только собственные налоговые записи, не клиентский expectedTaxes. Старая операция local 423 сохранена; новая проверяет gross/currency.
9. backup424.py проверяет SHA raw/payload и отпечатки всех таблиц; restore только в новую пустую moex424_test_restore*. Нужны локальные pg_dump/pg_restore, DSN. Реальная приёмка не проведена.

## Остаток этапа 02
Официальное покрытие сессий/расчётов каждой доски и исторические ревизии; реальные независимые поставщики; пагинация ISS и автоматизация загрузки в основной архив; parity legacy страниц; реальные брокерские адаптеры; сложный корпоративный/мультивалютный учёт, динамическая FX-атрибуция, стратегия с корпоративными событиями; ретроспективный (не PIT) режим восстановления performance из поздно импортированных отчётов; реальная PostgreSQL миграция, backup/restore, concurrency, нагрузка, браузер Windows и IndexedDB. Этап не объявлять закрытым.
