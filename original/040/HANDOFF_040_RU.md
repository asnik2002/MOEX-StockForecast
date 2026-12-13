# Передача разработки — MASTER 040

## Контрольная точка

Текущий кандидат: `MOEX_StockForecast_040_LOT_ENTITLEMENT_BROKER_RECONCILIATION_CANDIDATE`.
Родитель: `MOEX_StockForecast_039_ENTITLEMENT_RECONSTRUCTION_ISSUER_EVIDENCE_CANDIDATE`.

Родительский архив 039 SHA-256: `72dad05c4846764d12bb33f0b0382aef520b2ef2d2ea847dea8d04f125ace8bc`.
Родительский HTML SHA-256: `2efa9755791a3bc166c86eb55567eabf807c7fe046bed8263f11bdb517c92f67`.

## Что реализовано в 040

1. DIV-05.24 — лотовый журнал прав на дивиденды с FIFO, явными allocations, split/reverse-split, сторно и аудитом.
2. DIV-05.25 — сверка брокерского gross/withholding/net без автоматического изменения журнала.
3. DIV-05.26 — точный порядок событий в торговый день и отдельные settlement corrections.
4. DATA-08.12 — структурная проверка PDF ByteRange/Contents и хеш подписанных байтов. PKI/CMS не проверяется.
5. DATA-08.13 — append-only история ANNOUNCE/CONFIRM/CORRECT/CANCEL.
6. DATA-10.8 — point-in-time replay ревизий календаря конкретного инструмента.
7. FX-039.1 — безопасный офлайн импорт ZIP с XML ЦБ РФ (Stored/Deflate, UTF-8/Windows-1251, CRC32/SHA-256).
8. STAGE65.7 — 150 независимых NumPy/SciPy эталонов из 300.
9. QA-040 — pure JS SHA-256 fallback для offline/file://, property-тесты и benchmark 20 000 исполнений (около 120 мс в контейнере).

## Важные технические правила

- Не считать `historyCoverage.complete` подтверждением брокера: это заявление о полноте пользовательского файла.
- Не принимать `sourceAuthenticated: true` из JSON за доказательство аутентификации.
- Не прибавлять broker cash к результату Backtesting повторно; DIV-05.25 — только сверка.
- Не считать структурно корректный PDF ByteRange действительной криптографической подписью.
- Не считать CRC/SHA ZIP доказательством официального происхождения XML.
- Не применять сторно, зарегистрированное после record date, для переписывания права на дату record date.
- Не допускать автоматическое округление дробных акций после reverse split; cash-in-lieu пока не моделируется.

## Команды локальной проверки

```bash
python tools/build.py
python tools/verify_checkpoint.py
python tools/coverage_gate_040.py
python qa_legacy/tests/csp_hash_check.py
python tests/browser_entitlement_040.py
python tools/create_manifest_040.py
python tools/verify_manifest_040.py
python tools/verify_version.py
python tools/package_040.py
python tools/verify_archive_040.py
```

## Блокеры выпуска

- Live API acceptance для MOEX ISS/ЦБ РФ/эмитентов не выполнена.
- Полная приёмка Windows 11 и native multi-tab IndexedDB/Web Locks не выполнена.
- Серверная блокировка конкурирующей записи отсутствует в standalone HTML.
- CMS/PKI и цепочки сертификатов PDF не проверяются.
- 150 индикаторов остаются без независимых эталонов.

Статус: `CANDIDATE · NON RELEASE`. Следующую работу начинать от MASTER 040, не создавать параллельную ветку и не менять этот мастер без проверки кандидата.
