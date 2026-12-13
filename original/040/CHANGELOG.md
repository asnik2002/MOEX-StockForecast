# Changelog

## 039 — Dividend entitlement, issuer evidence and XIRR conventions

- Added point-in-time dividend entitlement reconstruction from dated fills, split actions and settlement calendar.
- Added discrepancy classification and review-only remediation proposals.
- Added XIRR day-count conventions: ACT/365F, ACT/360, ACT/ACT-ISDA and 30E/360, plus search controls.
- Added issuer document intake with explicit host allowlist, redirect blocking, response limits and SHA-256 evidence.
- Added historical calendar snapshot audit.
- Added batch CBR XML import with duplicate/conflict handling and conservative import-time knownAt.
- Expanded independent indicator reference coverage from 102 to 120 of 300.
- Added a new audit page with six panels.
- Fixed duplicate `logs` navigation ID; restored the `compare` page. Navigation now has 30 unique IDs.
- Added Node V8 branch coverage gate for six target modules.
- Release remains disabled; live API and native browser storage acceptance are not verified.

## 040 — Lot entitlement, broker cash reconciliation and historical revision replay

- Added lot-level entitlement replay with FIFO SELL allocation, explicit lot allocations, splits/reverse-splits, reversal audit and settlement-date corrections.
- Added broker dividend cash reconciliation for gross, withholding and net amounts; no automatic cash-ledger mutation and no user-asserted source authentication.
- Added PDF signature metadata/ByteRange inspection with explicit non-validation of CMS/PKI and legal authenticity.
- Added append-only corporate-action revision chains and point-in-time replay.
- Added instrument-specific historical calendar revision replay with fork/orphan detection.
- Added offline ZIP importer for CBR daily XML, including Stored/Deflate, UTF-8/Windows-1251, CRC32, raw-byte SHA-256 and path/size controls.
- Added pure JavaScript SHA-256 fallback for offline `file://` contexts without WebCrypto.
- Expanded independent NumPy/SciPy indicator references from 120 to 150 of 300.
- Added deterministic randomized lot-ledger property tests and Chromium component acceptance for all new audit panels.
- Release remains disabled; live API, native Windows storage/concurrency and PKI authenticity are not verified.
