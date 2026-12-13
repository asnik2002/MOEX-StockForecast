# MASTER PLAN 039 → 040

## P0 — финансовая достоверность
- DIV-05.24: entitlement ledger с lot-level provenance, остатками после split/reverse split, корректировками и сторно.
- DIV-05.25: сверка entitlement vs broker dividend cash, withholding and payment statement.
- DIV-05.26: частичные исполнения, сделки в один день и settlement corrections.
- DIV-05.27: контроль валютных курсов на дату начисления и выплаты.

## P1 — источники и корпоративные события
- DATA-08.12: извлечение метаданных PDF/HTML, подписи, сертификаты и PKI verification status; не приравнивать hash к аутентичности.
- DATA-08.13: version chain для объявлений, исправлений, отмен и решений собраний.
- DATA-10.8: исторические instrument-calendar revision chains и point-in-time replay.
- FX-039.1: импорт ZIP-пакетов ежедневных CBR XML с manifest, duplicate and conflict report.

## P2 — математика и модель
- STAGE65.7: 150 independently referenced indicators; retain per-indicator tolerances and NaN/edge behavior.
- TWR/XIRR: property-based and randomized multi-cash-flow tests, independent scipy.optimize reference.
- Portfolio: reconcile event ledger, valuation marks and cash balances for every date.

## P3 — production QA
- Native Chrome/Edge acceptance on Windows 11.
- Native IndexedDB migration, multi-tab Web Locks and crash recovery.
- Browser branch coverage for all 30 navigation pages.
- Live MOEX ISS/CBR/issuer endpoints, CORS and CSP fallback acceptance.
- Full archive reproducibility, source manifest and rollback drill.

RELEASE remains blocked until P0, native storage, live provider acceptance and security review pass.
