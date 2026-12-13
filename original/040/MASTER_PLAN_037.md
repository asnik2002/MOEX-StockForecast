# MASTER PLAN 037 — Backtesting / ledger reconciliation

## Objective

Finish the financial consistency bridge between saved Backtesting runs and the multi-currency event ledger without double counting dividends, taxes, commissions or external flows.

## Completed in 037

- DIV-05.15 exact Backtesting-to-ledger reconciliation with explicit accounting flags and ledger coverage.
- DIV-05.16 additive event attribution; realized gross P&L as a memo subcomponent.
- DIV-05.17 multi-currency external-flow tests for TWR/XIRR and ambiguous-root handling.
- Saved Backtesting run import from local API and JSON file.
- DATA-08/FX-037 Bank of Russia XML_daily.asp adapter with fixed host, redirect, size, date and schema checks.
- CBR local XML file import with conservative retrieval-time `knownAt`.
- STAGE65.7 independent NumPy/SciPy references 59 → 80 indicators.
- QA-037 fuzz/property tests, browser UI tests, migration and rollback tests.

## Release blockers

- No live MOEX/CBR/issuer API verification.
- CBR XML_daily does not provide historical publication timestamp; fetched history cannot be backdated for point-in-time use.
- Accounting and ledger completeness metadata are user-declared.
- Browser file/http navigation blocked in this environment; native IndexedDB/Web Locks not verified.
- No server-side optimistic concurrency backend.
- 220 of 300 indicators remain outside independent references.
- Browser UI branch coverage not measured.

## MASTER 038 priorities

P0: portfolio-level daily reconciliation, robust XIRR diagnostics, exact settlement/FX calendar bridge.  
P1: timestamped issuer primary documents, event corrections/cancellations, historical official calendar revisions.  
P2: expand independent indicator references 80 → 120; native browser persistence/concurrency and performance acceptance.  
P3: live provider acceptance and Release Candidate gate.
