# MOEX StockForecast 4.0 Professional — MASTER 040

Standalone HTML application for equity analysis, forecasting, Backtesting and multi-currency portfolio analytics. Main entry point: `MOEX_StockForecast.html`.

## Build 040 additions

- **DIV-05.24 — lot-level dividend entitlement ledger.** Opening lots, BUY/SELL fills, FIFO sell allocation, splits, reversals and operation audit. Same-day event ordering must be explicit and unambiguous.
- **DIV-05.25 — broker cash reconciliation.** Compare gross dividend, withholding tax and net cash against reconstructed entitlement. Discrepancies are reported; no automatic ledger mutation is performed.
- **DIV-05.26 — settlement corrections.** Settlement-date changes are separate auditable events. A reversal recorded after record date does not retroactively rewrite an entitlement that already arose.
- **DATA-08.12 — PDF signature inspection.** Inspect `/ByteRange`, `/Contents`, `Filter`, `SubFilter`, signed-byte structure and SHA-256. CMS/PKCS#7, certificate chain, revocation and trusted timestamps are not validated; cryptographic/legal authenticity is not established.
- **DATA-08.13 — corporate-action revision history.** Append-only ANNOUNCE/CONFIRM/CORRECT/CANCEL chains with `knownAt`, `effectiveDate`, `revision` and `supersedes`.
- **DATA-10.8 — historical calendar revisions.** Replay the latest connected revision known at a selected cutoff; detect forks, orphans and missing dates.
- **FX-039.1 — Bank of Russia XML ZIP import.** Supports ZIP Stored and Deflate, UTF-8 and Windows-1251; checks CRC32, SHA-256 of original bytes, paths, sizes, entry count and XML type. ZIP64 and encrypted entries are rejected.
- **STAGE65.7 — 150 of 300 indicators** now have independent NumPy/SciPy references across three synthetic datasets: 450 series comparisons, 79,680 numeric cells, zero mismatches.
- **QA-040 — offline SHA-256 and performance.** A pure JavaScript fallback supports `file://`; a synthetic 20,000-fill replay took about 120 ms in Node.js 22.16.0 in the development container (not a Windows 11 performance guarantee).

## Using the new functions

Open **Dividend Entitlement and Audit**.

1. DIV-05.24: provide opening lots, trades, splits, settlement calendar and corporate-action dates; build the lot ledger.
2. DIV-05.25: provide broker cash rows and expected withholding; compare gross / tax / net.
3. DATA-08.12: select a PDF and inspect signature structure. PKI status remains `not-performed` in this build.
4. DATA-08.13: replay announcement/correction/cancellation history at a `knowledgeCutoff`.
5. DATA-10.8: select instrument, market, valuation date and calendar knowledge cutoff.
6. FX-039.1: upload a ZIP containing CBR XML files; the extracted batch can be imported into the multi-currency engine.

## Run

Open `MOEX_StockForecast.html` in a supported Chromium/Edge browser. No CDN or external JavaScript files are required. External APIs may require network access and browser permissions. Local CSV/JSON/XML/ZIP imports do not require live API access.

## Important limitations

- Lot reconstruction depends on user-supplied fills, opening lots and calendars. It does not prove actual rights held by a broker or depository.
- FIFO is the default; explicit SELL allocations are supported. Fractional reverse-split balances are retained; cash-in-lieu is not automatically modelled.
- Broker reconciliation is a comparison, not source authentication. A user-supplied `sourceAuthenticated` flag is not accepted as proof.
- PDF inspection validates ByteRange structure only; CMS/PKCS#7 cryptographic verification, certificate/CRL/OCSP validation and trusted timestamps are not performed.
- Corporate-action and calendar histories are structurally validated but their issuer/source origin is not authenticated automatically.
- ZIP CRC/SHA checks establish archive integrity, not the official origin of XML files.
- Live MOEX ISS, CBR and issuer API acceptance has not been completed.
- Native IndexedDB/Web Locks and cross-tab concurrency have not passed full Windows 11 acceptance; no server-side lock exists in standalone HTML.
- Independent references cover 150 of 300 indicators; 150 remain outside the reference gate.
- Full browser UI branch coverage is not measured.
- Statistical and stress calculations do not guarantee future returns.

Status: `CANDIDATE · NON RELEASE`.
See `HANDOFF_040_RU.md`, `MASTER_PLAN_040.md` and `DIV_05_24_05_26_DATA08_12_13_DATA10_8_FX_039_1_STAGE65_7_QA_040.md`.
