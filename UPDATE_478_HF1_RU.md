# Обновление MOEX StockForecast 040.4.78 → 040.4.78 HF1
Windows 11, PostgreSQL 19, Python 3.15.2; отдельный Python 3.14 для MT5. Release Gate BLOCKED — локальный кандидат.

1. В текущем интерфейсе остановите загрузку кнопкой «Пауза», дождитесь отсутствия running. Остановите отдельный MT5-worker штатно, затем сервер Ctrl+C. Не завершайте/очищайте очередь.
2. Из каталога действующей 040.4.78 создайте резервную копию в существующий каталог с достаточным свободным местом:
```cmd
python backup478.py backup "D:\Backups\moex_before_478_HF1.dump"
python backup478.py verify "D:\Backups\moex_before_478_HF1.dump"
```
Не удаляйте прежний комплект. Не восстанавливайте в рабочую БД. Не вводите токены в чат.
3. Распакуйте ZIP в отдельный каталог N:\ПО\II\MOEX-StockForecast\MOEX_040_4_78_HF1. В CMD:
```cmd
cd /d "N:\ПО\II\MOEX-StockForecast\MOEX_040_4_78_HF1"
python verify.py
python start.py --check
```
Если check не PASS — остановитесь. У уже установленной 040.4.78 схемы 16/1/1/1 не меняются; не запускайте setup.py, upgrade478.py или repair477.py повторно. Для исходной HF2 сначала штатное обновление по UPDATE_478_RU.md.
4. Запустите **ту же комбинацию параметров --providers, --global-config, --accept-global-terms, --alor-token, --pg-data-dir**, которую применяли ранее; пример только для базовых источников:
```cmd
python start.py --providers moex,alor
```
Не заменяйте собственный список провайдеров/конфиг примером. Если ранее изменяли global_sources.json, используйте прежний файл конфигурации явным --global-config. Пароли вводятся скрыто. Откройте http://127.0.0.1:8786/ и подключите новый Operator token (не audit token). Проверьте статистику, количество ожидающих и архив; только затем возобновите очередь. MT5 запускается прежними командами, Python 3.14.
5. Автономный HTML из dist открывается без сервера; старые данные IndexedDB зависят от origin и профиля браузера, не удаляйте и не очищайте прежний файл/хранилище. SQL-режим работает через локальный сервер.
6. Custom API: разрешите только официальный HTTPS origin, если доверяете хосту. Например:
```cmd
python start.py --providers moex,alor --allow-browser-origin https://api.example.org
```
Это пример, не рабочий поставщик; подставьте реальный origin, подтвердите ALLOW. Для автономной копии: python tools\browser_origin.py --origin https://api.example.org --output custom_local.html. Генератор создаёт отдельный файл, исходный manifest не меняется. Внешний RSS-прокси отключён; используйте прямой RSS или импорт. CSP не является сетевым firewall Python.
7. Локальные проверки без записи в БД:
```cmd
python -m unittest discover -s tests -p "test*.py"
python tests\static_contract.py
python tests\check_html.py
node --test tests\test_iss_audit.cjs tests\test_financial_hf1.cjs
```
Для реального Chrome E2E нужен Node и Playwright (бесплатный). Из отдельной папки установите npm install playwright, укажите NODE_PATH на её node_modules или используйте имеющуюся установку. В CMD:
```cmd
set "CHROMIUM_PATH=C:\Program Files\Google\Chrome\Application\chrome.exe"
node tests\browser_audit.cjs
```
Сценарий создаёт собственный временный HTTP-сервер и перехватывает внешние HTTPS-запросы, не работает с настоящей БД. Проверьте вручную графики/импорт PDF/модалки, настройки, IndexedDB и статус массовой загрузки; не отключайте CSP ради прохождения тестов. Профилирование больших таблиц и реальный ISS обязательны до снятия Gate.
8. Откат: пауза, штатно остановить сервер, запустить предыдущий 040.4.78 с прежними параметрами. HF1 не содержит новой SQL-схемы и не удаляет очереди. Не восстанавливайте backup поверх рабочей базы автоматически.
