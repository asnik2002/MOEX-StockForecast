# Candidate 040.2 — NON-RELEASE
Baseline 040.1 4004ca13f6f04fc7803edc245d329ec5748926bf, original 040 unchanged. Build tools/build-040-2.mjs pins generated parent SHA, exact anchors and CSP. Generated HTML is not tracked.

## Direct snapshot audit
Original main script: standalone full store POST; backtest create/delete; security add; fundamentals add; notification read; forecast save/verify/optimize; screener preset upsert/delete; sector mapping; anomaly config/ack; theme/language; server mirror; central writer and saveLocalStore. 040.1 had already moved theme/language to central writer in standalone mode. 040.2 moves remaining standalone direct snapshot calls to locked mutations, saveLocalStore becomes read barrier, full-store legacy POST checks the last observed durable snapshot (whole-document optimistic conflict, not silent merge). The raw writer remains central and in three server-only paths; server concurrency is not certified. Explicit restore is full replacement. Same logical profile edits based on stale UI closures are not all independently conflict-checked. Legacy conflict requires reload/retry. No Web Locks: original warning/tab-local fallback; not cross-tab safe. Older HTML tabs must not edit the same storage simultaneously.

## Cache/backup
History and disk range writes serialize with application writer lock; history reads prefer durable DB over stale in-memory cache when available. Export obtains current durable app state and history under lock; no stale memory export if authoritative state unreadable. Aux LocalStorage writers in separate components and in-flight remote cache fetches remain separate risks, range-memory cache and cross-tab view refresh are not fully reconciled. No claim of atomic multi-store plus LocalStorage power-loss guarantee.

## QA
New tests exercise actual forecast saves, backtest deletion, portfolio mutation/validation, legacy conflict, concurrent theme/language, cache and backup, and independent forecast reference calculations. Synthetic only. Original archive, manifest and standalone source modules remain missing. Release remains BLOCKED and main untouched.
