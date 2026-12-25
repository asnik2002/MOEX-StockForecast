# 040.4.77 — обновление действующей HF1 (Windows 11)
Локальный кандидат QA, Release Gate BLOCKED. Не удаляйте старую папку, не очищайте IndexedDB и не выполняйте setup.py на существующей базе.

1. В интерфейсе HF1 нажмите «Пауза» у фоновой очереди. Дождитесь статуса paused; остановите start.py через Ctrl+C. Закройте вкладки. Не отменяйте очередь.
2. Распакуйте архив в отдельную папку:
```cmd
cd /d "N:\ПО\II\MOEX-StockForecast\MOEX_040_4_77_Universal_Global_Market_Data"
python verify.py
mkdir "N:\ПО\II\MOEX-StockForecast\Backups"
python backup476.py backup "N:\ПО\II\MOEX-StockForecast\Backups\Before_477.dump"
python backup476.py verify "N:\ПО\II\MOEX-StockForecast\Backups\Before_477.dump"
```
Если файл существует, используйте другое уникальное имя. Сохраните .dump и .dump.json вместе. Пароль moex_owner вводится скрыто. При ошибке остановитесь. Рекомендуется проверить восстановление до миграции в новой БД с именем moex476_test_restore_before477.
3. Выполните:
```cmd
python upgrade477.py
python repair477.py
python start.py --check
```
upgrade477 требует пароли runtime и owner и фразу UPGRADE db_moex_stockforecast. Создаёт только схему moex477; schema 16 и очередь moex476 остаются. repair477 потребует REPAIR ACTIVE QUEUE: это одноразово возвращает завершённые задания определения рамок Alor/TBank в pending, добавляет отсутствующие рамки при выполнении, сохраняет ранее созданные задачи, курсоры и данные. Если нет активной очереди, не нужно создавать её ради исправления. Если «running» — сперва пауза в HF1.
4. Запустите:
```cmd
python start.py
```
Для ранее настроенных источников используйте те же флаги (python start.py --help). Откройте http://127.0.0.1:8786/ в том же профиле Chrome, подключите PostgreSQL новым Operator token (не Audit token). Возобновите старую очередь кнопкой «Продолжить». Затем запустите MT5 по MT5_SETUP_RU.md, независимо от HTTP-очереди.
5. Для проверки новой версии выполните в CMD:
```cmd
python tests\test477.py
python tests\test_downloader.py
python tests\test_hf1.py
python tests\static_contract.py
python tests\check_html.py
python tests\isolated_pg.py
```
Последний тест создаёт временный изолированный кластер на случайном порту, НЕ подключается к действующей db_moex_stockforecast. Нужны PostgreSQL 19 bin, свободное место, разрешение на запуск PostgreSQL; node нужен для check_html.py. Ожидается PASS. При блокировке или ошибке предоставить полный обезличенный вывод; не обойти Gate.
6. Новый полный SQL-архив (включая новую схему и очередь HF1), после паузы фоновых задач:
```cmd
python backup477.py backup "N:\ПО\II\MOEX-StockForecast\Backups\MOEX_477_full.dump"
python backup477.py verify "N:\ПО\II\MOEX-StockForecast\Backups\MOEX_477_full.dump"
python backup477.py restore-test "N:\ПО\II\MOEX-StockForecast\Backups\MOEX_477_full.dump" --database moex477_test_restore_01
```
restore-test создаёт только новую тестовую БД; в рабочую не восстанавливает. Нужны .dump + .dump.json. Маленький JSON браузера — только IndexedDB, не SQL. Автономная HTML-версия сохраняет IndexedDB; перенос существующих данных не нужен.
7. При возврате к HF1: остановите 477 и все MT5 workers, запустите старый комплект, не удаляя moex477. HF1 не видит новые MT5 данные. Не выполняйте downgrade SQL или удаление очереди. Если нужно восстановление, сначала тестовая БД; рабочую автоматически не заменять.

## Чистая установка (только если базы ещё НЕТ)
python verify.py, python -m pip install -r requirements.txt, python setup.py, python upgrade476.py, python upgrade477.py, python start.py --check, python start.py. Отдельная база и ограниченные роли. Пользователь с существующей HF1 этот раздел пропускает.
