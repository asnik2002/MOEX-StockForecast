# MOEX StockForecast 4.0 Professional — Master Plan 036 → 037

## 036 — выполнено

- DIV-05.13 currency-bucket TWR/XIRR attribution.
- DIV-05.14 strict saved Backtesting adapter.
- DATA-08.5 issuer corporate-action feed v1 import/export.
- DATA-08.6 point-in-time split replay with explicit cutoffs.
- DATA-10.4 versioned instrument settlement calendar validation/import/export/diff.
- QA-036.1 deterministic malformed-input fuzzing.
- QA-036.2 import/export round-trip tests.
- QA-036.3 Web Locks writer integration and persisted-store refresh (native multi-tab acceptance still open).
- STAGE65.7: 59 independent NumPy/SciPy indicator references.

## 037 — next implementation

### P0 — accounting correctness
1. Import actual saved Backtesting run objects and map only explicit source fields.
2. Compare ledger-based valuations against Backtesting equity at matching dates.
3. Reject mismatch beyond configurable tolerance; never silently combine duplicated commissions/dividends/taxes.
4. Add fee/tax/dividend inclusion reconciliation by transaction/event IDs.
5. Add TWR/XIRR tests with multiple external flows and multiple currencies.

### P1 — data provenance
6. Real FX provider adapters with source-specific publication timestamps and retrieval timestamps.
7. Issuer corporate-action adapters with raw document reference, announcement timestamp, ex-date, record date, payment date and correction history.
8. Settlement calendar source validation and exact instrument coverage reports.
9. Keep live adapters disabled/clearly marked unavailable when DNS/CORS/authentication prevents verification.

### P2 — concurrency and recovery
10. Native multi-tab Web Locks acceptance in supported Chrome/Edge secure context.
11. Server-side optimistic concurrency (`version`/ETag or equivalent) and conflict rejection.
12. Crash/reload migration tests, snapshot restore and safe rollback.
13. Single-writer lock status visible in UI; warn if only tab-local serialization is available.

### P3 — indicator certification
14. Expand independent references from 59 to 100, then 150, then all 300.
15. Add property-based parameter-boundary tests and independent formula review.
16. Separate mathematical parity, numeric tolerance, warm-up/NaN behavior and look-ahead tests.

### P4 — browser/release gate
17. Full navigation/feature tests on native Chromium and Edge.
18. Browser branch coverage for touched UI.
19. Live API acceptance after network access is available.
20. Release checklist and reproducible clean archive.

## Release blockers

- No verified live MOEX/FX/issuer data in the current execution environment.
- Source authenticity and calendar completeness remain unverified.
- Only 59/300 indicators have independent reference coverage.
- Native cross-tab and server-side concurrent writer behavior remain unverified.
