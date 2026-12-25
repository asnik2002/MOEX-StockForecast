# Обновление 040.4.78 / HF1 → 040.4.78 HF2

Кандидат, Release Gate BLOCKED. Никаких новых SQL-миграций и обязательных зависимостей. Сохраните предыдущий комплект и рабочий конфиг, приостановите очередь, дождитесь отсутствия running, штатно остановите MT5 worker и Python. Сделайте и проверьте backup478.py из действующей установки (см. UPDATE_478_HF1_RU.md). Не запускайте setup/repair/upgrade повторно.

Распакуйте в отдельный каталог N:\ПО\II\MOEX-StockForecast\MOEX_040_4_78_HF2. CMD:
```cmd
cd /d "N:\ПО\II\MOEX-StockForecast\MOEX_040_4_78_HF2"
python verify.py
python start.py --check
```
Если PASS — используйте прежнюю комбинацию --providers, --global-config, --accept-global-terms, --alor-token, --pg-data-dir. Например только для MOEX и Alor: python start.py --providers moex,alor. Используйте новый Operator token, не audit token. Откройте http://127.0.0.1:8786/. Проверьте архив и очередь до возобновления. MT5 прежний Python 3.14; Python 3.15.2 для основного сервера. Нулевой бюджет.

## Обязательная локальная проверка без рабочей БД
```cmd
python -m unittest discover -s tests -p "test*.py"
python tests\static_contract.py
python tests\check_html.py
node --test tests\test_iss_audit.cjs tests\test_financial_hf1.cjs tests\test_csp_monitor_hf2.cjs
node tests\iss_coverage.cjs
node tests\iss_live_hf2.cjs
```
Последний сценарий делает только публичные запросы ISS, исполняет фактический JS-парсер, не записывает SQL. При HTTP 503 не отключайте TLS и не обходите сетевые политики. Сохраните вывод.

Для Chrome нужен Playwright (бесплатный npm-пакет), установленный Chrome или Chromium; зависимости для QA можно установить в отдельном каталоге. Если уже доступен Playwright, установка не требуется. Если он отсутствует, в CMD:
```cmd
mkdir "%TEMP%\moex_qa_playwright"
cd /d "%TEMP%\moex_qa_playwright"
npm install playwright
set "NODE_PATH=%TEMP%\moex_qa_playwright\node_modules"
cd /d "N:\ПО\II\MOEX-StockForecast\MOEX_040_4_78_HF2"
set "CHROMIUM_PATH=C:\Program Files\Google\Chrome\Application\chrome.exe"
node tests\browser_audit.cjs > browser_HF2.log 2>&1
node tests\browser_perf_hf2.cjs "..\MOEX_040_4_78_HF1\dist\MOEX_StockForecast_040_4_78.html" > perf_HF2.log 2>&1
```
Если путь HF1/Chrome отличается, укажите фактический. Browser harness изолирован: временный HTTP, file://, внешние HTTPS перехватываются; никаких соединений с рабочей БД. Perf: одинаковые 10 000 строк, 60 мутаций, p50/p95, обе версии на одном компьютере. Это синтетическая нагрузка, не измерение загрузки торгового архива. При FAIL передайте журналы, не отключайте CSP. При ручной проверке Chrome: открыть все разделы, chart frame, CSS обе темы, PDF импорт, модалки с Tab/Escape и NVDA, настройки меню, IndexedDB. В DevTools SF69CSP.mismatches, styleMismatches, frameMismatches, frameStyleMismatches, unusedHashes, unusedStyleHashes и dynamicMismatches должны быть 0 после открытия графиков до намеренных отрицательных проб. Два CSS-хэша печатных popup-шаблонов зарезервированы отдельно (reservedPopupStyles=2); проверка печати обязательна. Если frame не загружен, unusedHashes/unusedStyleHashes null не означает PASS.
Не снимать Gate автоматически. Откат: штатно остановить HF2, запустить прежнюю установку; миграций не требуется.
