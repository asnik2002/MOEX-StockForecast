# MOEX StockForecast 040.4.18 CANDIDATE — Database Integrity & Performance
19.12.2026. Исходная 040.4.17 SHA-256 3197f11009ed5d67c918e2f5d2d2df51053037a6ce6cf434259d179a7a3dddaa не изменена. Нулевой бюджет, main/MASTER/GitHub не тронуты. Release Gate BLOCKED. Не переносить кандидат в production до живой приёмки.

## 1. Автономная программа и новый SQL
Обычный режим: открыть dist/MOEX_StockForecast_040_4_18.html в Chrome/Edge. IndexedDB, все прежние настройки и архивы сохранены. PostgreSQL опционален.
На Windows 11 с PostgreSQL 19 и pgAdmin создать отдельную БД moex418_test_20261219, роль владельца без superuser/CREATEROLE/CREATEDB и LOGIN moex416_runtime (без членства во владельце). Разрешить подключение. На пустой тестовой БД последовательно под владельцем выполнить:
1. pgarchive/schema.sql
2. pgarchive/grants.sql
3. pgarchive/upgrade_417.sql
4. pgarchive/grants_417.sql
5. pgarchive/upgrade_418.sql
6. pgarchive/grants_418.sql
Если есть 040.4.17: остановить всех писателей, сделать backup прежним инструментом 417, восстановить на НОВОЙ копии, выполнить только шаги 5–6. Не запускать повторно на рабочей БД. Миграция 418 атомарна, проверяет все старые хэши event/trade, добавляет индекс и таблицу справочника; при несовпадении откат DDL, исправлять источник, не отключать проверку. Ни DROP, ни UPDATE котировок.
Запустить из каталога пакета в разрешённом CMD:
```
python -m pip install -r pgarchive/requirements.txt
python pgarchive/server.py --check
python pgarchive/server.py
```
Ввести DSN скрыто (host=127.0.0.1 port=5432 dbname=moex418_test_20261219 user=moex416_runtime password=...). Схема версии 3 обязательна; предыдущие мосты не использовать после upgrade. Открыть http://127.0.0.1:8786/ → Настройки → БД → сохранение настроек → подключить токен из консоли. Loopback-only; без CORS, Host/Origin/token, runtime без owner/DDL/update/delete. Если корпоративные ограничения запрещают локальный сервис или Python, оставить автономный HTML. Доступ к PyPI и совместимость psycopg wheel с Python 3.15 здесь не проверялись.

## 2. Потоковая миграция
Старый формат JSON moex-archive-v1 и обычный браузерный import остаются (24 МиБ файл). Для больших архивов применяется полный NDJSON moex-full-backup-v1, экспорт прежней полной копии .moexbackup. Не конвертировать произвольно окончания строк: точные UTF-8/LF, header, каждая record, footer с SHA цепочкой/счётчиками. Не удалять исходник.
Новый CLI не использует ограничение общего файла 128 МиБ/100k записей из 417. Ограничение отдельной строки 64 МиБ и действующие лимиты отдельных типов (D1 20k свечей на ряд, event 16 МиБ) остаются. SQLite временный дисковый валидатор: индекс уникальных ключей и ID сделок; это не рабочая БД и не имитация PostgreSQL. Проверка JSON, duplicate keys, NaN, цепочка, footer, счётчики, типы, хэши. На диск записываются нормализованные данные и индексы; приватный temporary directory удаляется при штатном выходе. При аварии возможен оставшийся временный каталог — удалить вручную только после остановки процесса. Диск должен иметь большой запас (в измерении SQLite ~3x файла, далее дополнительно WAL/SQL). Можно указать --stage-dir существующий каталог на локальном NTFS.
1. Проверка файла БЕЗ БД:
```
python pgarchive/stream418.py C:\Temp\MOEX-full.moexbackup --inspect-only
```
2. Реальный SQL preview (требует работающей тестовой БД и DSN):
```
python pgarchive/stream418.py C:\Temp\MOEX-full.moexbackup
```
Сверяются ссылки bulk bars/meta, jobs/catalog, tickstate/trade с входным индексом или SQL, проверяются конфликтующие ранее записанные значения. SQL-записей нет. Отчёт содержит SHA-256 точных исходных байт (отличается от SHA chain старого формата).
3. После успешного preview:
```
python pgarchive/stream418.py C:\Temp\MOEX-full.moexbackup --apply-sha256 SHA_ИЗ_PREVIEW
```
Файл повторно проверяется на диске; SHA должен совпасть. После staging все D1/events/trades и метаданные переносятся ОДНОЙ PostgreSQL транзакцией под глобальной advisory lock, одна логическая публикация либо полный rollback. Ошибка любого пакета не создаёт видимой частичной миграции. Новый запуск повторно проверяет файл; это не возобновление наполовину опубликованного SQL. Долгая транзакция блокирует других кооперативных писателей, может потребовать значительного WAL; проводить в окне обслуживания. Доступные читатели видят только committed данные. При потере связи проверить каталог/PIT перед повтором. Повтор идентичного архива не создаёт новые рыночные ревизии. Статус очереди running переводится в paused. Старые coverage не считаются проверенными. Конфликты не замалчиваются.
**Измерено локально:** 105000 записей, 163689147 байт, staging 492572672 байт, 12.54 s, peak RSS 22784 KiB. Synthetic news fixture, парсер, индекс и readback; не измерение SQL, сети или Windows. Файл создан/удалён во временной папке. Большие производственные архивы не тестировались.

## 3. Оптимизация пакетных операций и конкурентность
IntegrityRepository.put_many использует jsonb_to_recordset в параметризованных SELECT latest (LATERAL) и INSERT RETURNING, сравнивает набор возвращённых ключей/точного текста/hash. Для пачки обычно 2 SQL запроса вместо 2–3 запросов на запись. Пакет до 500 записей/8 МиБ приблизительного сериализованного объёма; одиночная большая запись не разделяется. Snapshot observation/latest/ticker и массовые bars идут пакетами. Trade использует один поиск идентификаторов и INSERT RETURNING на пакет; numeric(19,0) сохраняет точность ID. D1 сохранил executemany и сверку row hashes, не заявляется перевод D1 на COPY. Старый малый migrate-all выполняется прежним путём; потоковый CLI использует новые batch операции.
Согласованность: общая транзакционная блокировка 417,417, logical publication ID на транзакцию, прежний CAS tickstate/session/lastId и очереди runId/rev. Параллельный одинаковый snapshot становится duplicate, конфликт в тот же момент отклоняется. Сохранены statement timeout и lock timeout (busy писатель не должен бесконечно блокировать). Live тесты двух соединений проверяют one-winner, atomic rollback, повтор. Реальное ускорение PostgreSQL и lock behavior НЕ измерены. Прямой SQL доступ вне моста требует соблюдения того же протокола; не использовать как многопользовательский сервис.

## 4. Справочник и корпоративные действия
В новой SQL секции HTML «Справочник ISIN и корпоративных действий» доступны register, list, PIT, revision history. Используется append-only moex418.reference (kind, key, isin, publication, raw JSON, digest). ISIN 12 символов и Luhn; это контроль формата, не подтверждение принадлежности бумаги. Не загружаются вымышленные реальные справочники. Только явные метаданные с source/externalId/evidence, от оператора или проверенных им источников. Тестовые примеры ниже синтетические, не использовать как фактические биржевые сведения.
- security: isin, source, externalId, evidence, name, assetType.
- series_link: isin, source, externalId, evidence, seriesType (D1/bulk), seriesKey (точный существующий ключ), validFrom, optional validTo. Сначала зарегистрировать security. Непересекающиеся периоды одного источника могут менять ISIN. Одновременно пересекающиеся противоречивые ISIN одного источника отклоняются; противоречия между источниками сохраняются для ручного решения. Не сопоставлять по ticker автоматически. Ключ серии не переписывается.
- corporate_action: isin, source, externalId, evidence, actionType, status (announced/confirmed/cancelled), effectiveDate, optional announcementDate/recordDate/paymentDate/successorISIN. Виды dividend, coupon, redemption требуют amount в виде положительной десятичной строки и currency; split/reverse_split требуют ratioFrom/ratioTo в виде строк с правильным направлением. Merger/spin_off/rights/other сохраняют идентичность и даты, при необходимости successorISIN. Коррекция/отмена сохраняется новым revision при сохранении source/externalId; отмена не удаляет историю.
Пример формы (QA fixture, НЕ реальное утверждение о корпоративном событии):
```json
{"isin":"US0378331005","source":"qa-fixture","externalId":"test-1","evidence":"synthetic QA","name":"Synthetic fixture","assetType":"equity"}
```
Проверить регистрацию на тестовой БД, затем пример action:
```json
{"isin":"US0378331005","source":"qa-fixture","externalId":"test-action","evidence":"synthetic QA","actionType":"split","status":"announced","effectiveDate":"2026-12-20","ratioFrom":"1","ratioTo":"2"}
```
Номер публикации относится к знанию архивом, не к реальному времени публикации события. Логический PIT сохранён; точный исторический COMMIT timestamp не восстанавливается. НЕТ автоматического пересчёта OHLC, портфеля, доходности, налоговых или дивидендных прогнозов. Следующий этап — проверенная модель корректировок, separate adjusted/raw variant, полная загрузка справочников из разрешённых источников и сверка ISIN/FIGI/биржевых кодов. Никаких инвестиционных действий.

## 5. Backup и restore
Новый инструмент pgarchive/backup418.py (исторический 417 для старой схемы сохранён). Нужен установленный pg_dump/pg_restore и maintenance DSN владельца. Отдельная тестовая БД, локальный NTFS (hard link при публикации файла); не использовать FAT/сетевую папку без проверки поддержки hard link. Не перезаписывает готовые файлы. Проверки SHA event/trade/reference, D1 row hashes, batch row_count и безопасности identity sequence. SQL contents fingerprint по 10 таблицам включая справочник; sequence проверяется отдельно (не MVCC). pg_dump использует exported repeatable-read snapshot. Manifest содержит format, bytes, SHA, fingerprints; требуется оба файла. Если ошибка при публикации манифеста, .partial/дамп без валидного манифеста не считать готовой копией. Не удалять старую.
```
python pgarchive/backup418.py backup C:\Temp\moex418.dump
```
Restore в НОВУЮ пустую moex418_test_restore* БД с необходимыми ролями и эксклюзивным доступом:
```
python pgarchive/backup418.py restore C:\Temp\moex418.dump
```
Проверяются SHA/размер/формат/список таблиц; имя и пустота цели; advisory session lock, отсутствие других сессий на момент проверки. pg_restore --single-transaction --exit-on-error, без --clean. Последующая сверка counts/hash, batch count и sequence. Если fail, не переключаться, новая база сохраняется для расследования. Оператор обязан исключить новые подключения в течение всей операции; advisory lock не является сетевым запретом. DSN CLI не выводится, переменные PG* очистить, credentials hidden. Live backup/restore не выполнен в данной среде.

## 6. Приёмка
```
python RUN_QA.py
```
Новые local tests: ISIN/checksum, reference schema/ratio/revision, parser/key uniqueness/corruption, batch decision, backup guard, HTML wiring/CSP. Это не тест SQL. Исторические mock-regressions обозначены отдельно. Реальные test_pg418_live.py требуют MOEX418_TEST_DSN (имя moex418_test*) и, для backup, MOEX418_BACKUP_DSN + MOEX418_RESTORE_DSN (пустая новая БД). Можно задать их локально в безопасной сессии (не включать пароли в логи/архив). 5 сценариев: concurrent batch/PIT, stream rollback/apply, trade batch, reference PIT, pg_dump/restore. При отсутствии DSN SKIP; реальные тесты не подменять mock. Запуск Python benchmark_stream.py на Linux отдельно при наличии ≥1 ГБ: генерирует 105k записей; peak RSS via resource (не поддерживается стандартным Python на Windows).
Обязательно проверить install/upgrade 417→418 на копии, constraints и SQL syntax/permissions, concurrency under real load, import huge archive into PG (not just parser), restore, Chrome/Edge standalone/loopback, IndexedDB backup/races, live ISS availability и условия хранения данных. Статус этапа 02: крупные функциональные ограничения 417 адресованы исходным кодом, полная приёмка и проверенная производительность PostgreSQL не выполнены; не объявлять закрытие аудита. Справочник не содержит автоматически подтверждённых ISIN; точный wall-clock PIT и model adjustments ещё не реализованы.
