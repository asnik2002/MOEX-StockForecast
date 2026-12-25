# MetaTrader 5: решение ошибки «No matching distribution» в 040.4.77 HF1
На скриншоте используется pythoncore-3.15-64. По опубликованным файлам официального PyPI MetaTrader5 5.0.6231 есть cp314-cp314-win_amd64, нет cp315. Попытки с любым номером версии без совместимого wheel не помогут. Обновление pip не меняет ABI. Также строка N:\... без команды cd не переводит CMD в каталог.

## 1. Установить Python 3.14 x64 параллельно (бесплатно)
В обычном CMD:
```cmd
py list
py install 3.14
py -3.14 -V
py -3.15 -V
```
Если py install не распознаётся (старый launcher), скачайте официальный Windows x64 installer Python 3.14 с https://www.python.org/downloads/windows/ либо Python Install Manager. Не удалять Python 3.15.2, не менять default PATH вручную. При корпоративной блокировке установки обратитесь к администратору: не обходить policy.

## 2. Подготовить изолированные зависимости
```cmd
cd /d "N:\ПО\II\MOEX-StockForecast\MOEX_040_4_77_HF1"
python mt5_setup_hf1.py
python mt5_setup_hf1.py --check
```
Скрипт создаёт %LOCALAPPDATA%\MOEXStockForecast\mt5-py314, проверяет CPython 3.14 x64, выполняет dry-run и установку только wheel MetaTrader5==5.0.6231, psycopg[binary]==3.3.10, numpy (зависимость), pip check. Python 3.15 и его библиотеки не меняются. Если py -3.14 не найден, можно указать фактический путь:
```cmd
python mt5_setup_hf1.py --python "C:\PATH\Python314\python.exe"
```
Если даже 3.14 не видит пакет: проверить корпоративный доступ к разрешённому PyPI/зеркалу и x64. Ошибки сети/прокси/сертификатов не обходить. Не использовать принудительную установку cp314 в cp315, неофициальные wheel или --trusted-host.

## 3. Указать реальный терминал
Запустите установленный MT5, войдите в брокерский сервер самостоятельно (инвесторский/демо доступ предпочтителен если доступен). Найдите terminal64.exe в диспетчере задач (правый клик → открыть расположение файла) либо свойствах ярлыка MT5.
```cmd
python mt5_launch_hf1.py probe --terminal "C:\PATH\terminal64.exe"
```
Скрипт печатает компанию, точное имя текущего сервера, maxbars и число символов; не печатает логин или пароль. Используйте реально выведенное имя, не предполагайте Finam-Demo или Alfa-Demo.
```cmd
python mt5_launch_hf1.py worker --terminal "C:\PATH\terminal64.exe" --server "ТОЧНОЕ ИМЯ СЕРВЕРА" --label finamfx --check
```
Затем та же команда с --new вместо --check; введите password moex416_runtime (не токен и не пароль брокера), START HISTORY. --new по умолчанию запрашивает весь доступный каталог, 21 нативный таймфрейм и тики. При остановке Ctrl+C, для продолжения --resume вместо --new. Второй брокер — отдельный CMD, другой активный terminal64.exe, имя сервера и label alfaforex. Не подключать два аккаунта одновременно к одному terminal64.exe. 
Подробности глубины истории и тестового диапазона: MT5_SETUP_RU.md. Включённые в комплект sidecar-скрипты проверены статически/на mock, реальная установка и терминалы Windows должны быть проверены на ПК пользователя.

Официальные источники:
https://pypi.org/project/MetaTrader5/5.0.6231/
https://docs.python.org/3.14/using/windows.html
https://www.mql5.com/en/docs/python_metatrader5/mt5initialize_py
