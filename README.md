# MOEX StockForecast 4.0

**Candidate 040 — NON-RELEASE.** This repository starts the source intake of the verified MOEX 040 candidate. The imported application entry point is `app/MOEX_StockForecast_040.html`.

The candidate includes dividend lot-entitlement reconstruction, broker cash reconciliation, point-in-time corporate-action revisions, instrument calendar replay, offline CBR XML ZIP intake and 150 independent indicator references.

## Verification limits

The 040 archive verification reports 311/311 Node tests, 398/398 legacy checks, CSP and coverage PASS, and isolated browser-component acceptance. It does not establish live API correctness, native Windows storage/concurrency, PKI authenticity or full application browser acceptance. Release remains disabled.
