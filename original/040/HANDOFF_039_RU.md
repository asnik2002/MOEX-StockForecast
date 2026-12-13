# Передача разработки — MASTER 039

## Продолжать только от

`MOEX_StockForecast_039_ENTITLEMENT_RECONSTRUCTION_ISSUER_EVIDENCE_CANDIDATE`

Parent 038 сохранён. Конкурирующие ветки не создавать. Release=false.

## Что реализовано

- DIV-05.21: восстановление количества акций, имеющих право на дивиденд, из начальной позиции, исполненных сделок, ex-date/record-date, settlement calendar и дроблений.
- DIV-05.22: классификация расхождений и предложения по исправлению; автоматического применения нет.
- DIV-05.23: XIRR с ACT/365F, ACT/360, ACT/ACT-ISDA и 30E/360; настраиваемые scan steps/tolerance/log bounds.
- DATA-08.11: безопасный импорт/получение документов эмитентов с allowlist, redirect block, content bounds и SHA-256.
- DATA-10.7: аудит исторических календарных снимков, пропусков и конфликтов.
- FX-038.1: пакетный импорт CBR XML с dedup/conflict check и консервативным knownAt.
- STAGE65.7: 120/300 индикаторов независимо сопоставлены с NumPy/SciPy.
- Исправлен дубликат навигационного `logs`; `compare` восстановлен. Сейчас 30 уникальных page IDs.

## Важные ограничения

- Восстановленное право на дивиденд основано на пользовательских данных и заявленной полноте; это не брокерская сверка.
- Документный SHA-256 не удостоверяет издателя и юридическую подлинность.
- CBR XML не содержит historical publication timestamp; batch knownAt = время импорта.
- Live APIs не прошли acceptance.
- Native IndexedDB/Web Locks и многовкладочная запись не проверены.
- 180 индикаторов остаются вне независимых эталонов.

## Повторная проверка

```bash
python tools/build.py
python tools/verify_checkpoint.py
python tools/coverage_gate_039.py
python tools/verify_master.py
python tests/browser_entitlement_039.py
python tools/create_manifest_039.py
python tools/verify_manifest_039.py
python tools/verify_version.py
```

После изменения любого файла обязательно повторно собрать HTML, выполнить тесты, пересчитать manifest/SHA-256, обновить `MASTER_VERSION.json` и `PROJECT_STATE.json`, пересоздать ZIP и проверить его после распаковки.

## Следующие приоритеты

1. DIV-05.24 — entitlement ledger с lot-level traceability и corporate-action reversal.
2. DIV-05.25 — сверка начисленного дивиденда с фактическим broker cash/withholding statement.
3. DATA-08.12 — PDF signature/metadata inspection и независимая сверка документов (без заявления об аутентификации при отсутствии PKI validation).
4. DATA-10.8 — инструментально-специфические snapshot revision chains.
5. STAGE65.7 — расширить эталоны с 120 до 150 индикаторов.
6. QA-040 — полноценный Chrome/Edge test на рабочем Windows, native IndexedDB/Web Locks, multi-tab conflict and crash recovery.
7. QA-040 — live API acceptance после восстановления сетевого доступа.
