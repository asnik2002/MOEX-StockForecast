# MASTER PLAN 038 — daily reconciliation, XIRR diagnostics and settlement/FX

## Completed in 038

- DIV-05.18 daily Backtesting/ledger reconciliation with explicit cash-flow policy and per-date point-in-time corporate-action filtering.
- DIV-05.19 XIRR diagnostics for unique root, multiple roots/sign changes, no opposite signs, no root in search range, weak conditioning and residual acceptance.
- DIV-05.20 exact trade settlement and FX date bridge with explicit knowledge cutoff and staleness.
- DATA-08.10 append-only corporate-action lifecycle ANNOUNCE/CONFIRM/CORRECT/CANCEL with document references.
- DATA-10.6 structural coverage audit of official trading calendar; source authenticity remains separate.
- STAGE65.7 independent references expanded 80 → 102 indicators.
- QA-038 performance and browser scenarios.

## Release blockers

- Live CBR/MOEX ISS/issuer APIs not verified.
- Issuer documents and accounting completeness not authenticated.
- Native IndexedDB/Web Locks and server concurrency not verified.
- 198/300 indicators outside independent references.
- Browser UI branch coverage not measured.

## MASTER 039 priorities

P0:
- DIV-05.21: corporate-action aware position entitlement reconstruction from dated fills and split history.
- DIV-05.22: reconciliation discrepancy classification and deterministic remediation proposals (no auto-apply).
- DIV-05.23: XIRR root search interval/precision UX and explicit convention (ACT/365 vs alternatives).

P1:
- DATA-08.11: issuer-document ingestion with safe URL allowlist, content hash, retrieval timestamp and source revision.
- DATA-10.7: historical calendar snapshot completeness and settlement-code coverage report.
- FX-038.1: CBR historical XML import batch with non-backdated knownAt and deduplication.

P2:
- STAGE65.7: expand 102 → 120 independent references.
- QA-039: real Chrome/Edge multi-tab IndexedDB/Web Locks acceptance on user workstation.
- QA-039: stress/soak and 20k × 1k workload only if algorithm and resource budget are revised.

P3:
- Live provider acceptance and release candidate gate.
