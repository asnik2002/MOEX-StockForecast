# MASTER PLAN 040 → 041

## Completed in 040

- DIV-05.24 lot-level dividend entitlement ledger.
- DIV-05.25 broker cash reconciliation.
- DIV-05.26 settlement corrections and explicit intraday ordering.
- DATA-08.12 PDF signature metadata/ByteRange inspection (metadata only, not PKI verification).
- DATA-08.13 append-only corporate-action revision chain.
- DATA-10.8 instrument-specific historical calendar revision replay.
- FX-039.1 offline CBR XML ZIP import with Stored/Deflate and Windows-1251.
- STAGE65.7 independent references expanded to 150/300 indicators.
- QA-040 offline SHA-256 fallback, randomized lot-ledger properties, Chromium component acceptance, source coverage and archive extraction gates.

## Next cycle 041

### P0 — financial correctness

1. DIV-05.27 — corporate-action entitlement ledger for cash dividends, stock splits, reverse splits and rights distributions, with per-event lot attribution.
2. DIV-05.28 — broker statement import adapters (CSV/XLSX/JSON) with strict schema validation and explicit field mapping; no credentials or broker API claims.
3. DIV-05.29 — reconciliation case lifecycle: open, reviewed, accepted, rejected, resolved; append-only user decisions.
4. DIV-05.30 — fractional share and cash-in-lieu events, only when supported by broker evidence.
5. DIV-05.31 — cross-currency broker cash reconciliation with dated FX evidence and no implicit rates.

### P1 — evidence and calendar integrity

6. DATA-08.14 — CMS/PKCS#7 verification through a vetted local/native provider or documented OS trust integration; no home-grown certificate trust.
7. DATA-08.15 — signed issuer evidence package manifest and evidence chain export.
8. DATA-10.9 — instrument/board/settlement mode coverage matrix and conflict-resolution review UI.
9. FX-039.2 — archive duplicate and conflict report with batch rollback/commit preview.

### P2 — mathematical and operational QA

10. STAGE65.7 — extend independent NumPy/SciPy references from 150 to 180 indicators.
11. QA-041 — Windows 11 Chromium/Edge full-app acceptance, native IndexedDB/Web Locks and real two-tab conflict tests.
12. QA-041 — crash recovery, interrupted import, corrupted archive and 24-hour soak tests.
13. QA-041 — full UI branch coverage and keyboard/accessibility regression.

## Release blockers carried forward

- Live MOEX ISS, CBR and issuer API acceptance not completed.
- Native Windows browser storage/concurrency acceptance not completed.
- PDF cryptographic signature and trust-chain validation not implemented.
- 150/300 indicators remain outside independent reference coverage.
- Server-side concurrency is not available in standalone HTML.

Do not promote to RELEASE until the blockers are independently tested and documented.
