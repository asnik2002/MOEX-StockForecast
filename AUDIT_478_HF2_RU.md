# MOEX StockForecast 040.4.78 HF2 — повторный аудит, 23.12.2026
База: полный 040.4.78 HF1. Отдельная поставка, RELEASE GATE BLOCKED. Все исправимые замечания повторно рассмотрены без удаления функциональности; фактический Chrome/live ISS остаются блокерами проверки, а не согласованными исключениями.

| ID | Изменение / результат | Доказательство и ограничения |
|---|---|---|
| NEW-01 / A11Y-01 | Удалён aria-describedby="modalBody"; сохранены aria-labelledby и восстановление фокуса | Статический тест реального HTML; NVDA/VoiceOver и Chrome не проверены. |
| NEW-02 / MAINT-03 | requireCalendarVersion отклоняет null, undefined, массивы, примитивы, неизвестную версию; отсутствие предыдущего snapshot допускается явно только в вызывающей функции | Unit на реальном ISS-коде. |
| NEW-03 / FUNC-02 | Поддержаны Z, ±HH:MM, дробные секунды; явные зоны переводятся в UTC; неуказанная зона не выдумывается | Валидация реальной даты, диапазонов, тесты эквивалентности +03:00 и Z. |
| NEW-04 / PERF-02 | Все прежние CSS-блоки объединены в единый каскадный слой sf78-base; бывшие статические inline-свойства остаются вне слоя, сохраняя приоритет нормального inline относительно base без искусственной специфичности. Удалены все искусственные тройные :not(#sf78Never...); восстановлен SVG fill="red" в PDF.js self-test (это НЕ отладочный остаток); фон iframe использует var(--bg); одиночное DOM-присваивание style в vendor заменено CSSOM | Статический тест; визуальная проверка всех CSS-каскадов и PDF обязательна. Полный архитектурный рефакторинг всех исходных CSS-блоков не подтверждён, а изменение специфичности может выявить отличия на реальном браузере. |
| NEW-05 / SEC-02 | По полному parent и декодированному chart: 0 буквальных style-атрибутов, 0 setAttribute('style',...), точные хэши 14 стилей (2 зарезервированы для печатных popup-шаблонов) | Syntax+hash+static PASS. Проверка CSSOM в живом браузере не выполнена. |
| SEC-01 | Прежний точный origin allowlist сохранён; custom origin требует отдельного разрешения | Python security tests, негативные проверки. |
| SEC-03 | Bidi/zero-width/control нормализация сохранена | ISS tests. |
| SEC-04 | Read-only SF69CSP, расширены метрики стилей и динамических изменений | Реальный диагностический код исполнен в Node с WebCrypto/детерминированным DOM-адаптером. |
| SEC-05 / TEST-02 | Exact CSP = 53 скрипта (51 + 2 iframe), 14 стилей. Мутация пробела обнаруживается | check_html.py, test_csp_hf1.py. Runtime Chrome не подтверждён. |
| SEC-06 | URL через URL parser, без query/fragment/userinfo; диагностика провайдеров отображает origin без пути; маскируются известные секреты (включая percent-encoded и JSON), Bearer/Basic и типовые поля | Unit invalid URL, credentials, query/fragment; не утверждается 100% отсутствие утечки во всех путях/экранах старого приложения. |
| SEC-07 | worker-src blob: сохранён для фактически используемых Worker (принято пользователем) | CSP test. |
| FUNC-01 | Пустые поля ISS нормализуются, обязательные даты не подменяются | Unit для календаря/settlement/dividends. |
| FUNC-03 | Уникальная строка settlement, отказ при неоднозначности/несовпадении/дате раньше сделки | Unit, live отсутствует. |
| FUNC-04 | Проверка точной полноты дат, межгодовой диапазон, дубль и pagination cap | Unit, 1000 диапазонов. |
| REL-01 | Исходная логика фокуса сохранена, статически проверена | Browser harness обновлён, реальный Chrome недоступен. |
| REL-02 | Streaming cap, bounded fallback text до JSON parse (если text доступен), JSON-only fallback после allocation, типизированная ошибка invalid UTF-8 | Тесты реального Response, размера, invalid UTF-8, HTTP, cancellation. Для не-streaming browser пик памяти до получения текста ограничить нельзя. |
| REL-03 | MutationObserver в parent и iframe отслеживает добавление/удаление/изменение script/style; динамические mismatches и CSP violations; отдельно контроль обоих типов хэша, 2 зарезервированных popup-хэша учитываются отдельно | Node test реального диагностического скрипта с WebCrypto и DOM adapter; не равно браузерному enforcement. |
| A11Y-02 | Полный текст статуса title сохранён | Статически; клавиатурная проверка ожидает Chrome. |
| A11Y-03 | aria-current и мобильный поиск сохранены | Статически; browser harness. |
| PERF-01 | Убраны 17 :has() (53 → 36), включая длинную цепочку custom provider table и body-state; явный CSS-класс table и наблюдение только видимости панелей | 10 000 строк — готовый benchmark HF1 vs HF2. Замер реального Chrome не выполнен, ускорение не заявлено. Оставшиеся scoped :has() не удалялись вслепую: нативный селектор может быть быстрее JS-полифилла. |
| MAINT-01 | Версия HF2, changelog и Gate | Манифест. |
| MAINT-02 | 16 hidden data-u457-legacy удалены, отдельный реестр всех маршрутов и прежний порядок/валидатор сохранённых пользовательских layout | Static test; браузерная регрессия маршрутов не проверена. |
| TEST-01 | 21 ISS tests; целевые 16 функций 92.51% V8 non-whitespace source, 88.34% V8 subrange; 4 golden включая прогноз; отдельный dynamic monitor | Не всего ISS-модуля, не стандартное branch/line coverage. Live ISS и Chrome E2E не выполнены. |

## Фактическое выполнение
74 Python unit, 4 static contracts, 26 JS unit (21 ISS, 4 forecast/financial, 1 dynamic observer), 53 JS syntax, exact 53/14 CSP hashes. Журналы evidence/040.4.78-HF2.
На 3 прямых HTTPS запроса MOEX ISS (dividends, calendar, settlement) HTTP 503; веб-поиск не получил JSON; облачный Chrome сообщил ERR_HTTP2_PROTOCOL_ERROR. Никакие синтетические данные не названы live.
Chromium launcher не имеет executable в среде разработки; отдельный облачный Chrome не видит loopback сервера (ERR_CONNECTION_REFUSED), file:// запрещён политикой. Запрет не обходился. E2E и профиль 10k строк не выполнены; screen reader не проверен.
pgarchive 211, downloader 8, mt5archive 3 файла побайтно идентичны HF1. SQL, рабочая база, очередь, main/MASTER не затронуты.
