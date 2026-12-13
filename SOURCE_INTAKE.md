# MOEX source intake — 2026-12-13

- Selected candidate: `MOEX_StockForecast_040_LOT_ENTITLEMENT_BROKER_RECONCILIATION_CANDIDATE`.
- Source archive: `MOEX_040.zip`.
- Archive SHA-256: `bf74d5bb83eb1f4b5fad871c3d8f02aafae2345cf1d91f3b00e96ff685af0c8a`.
- Archive entries: 427; ZIP CRC: PASS.
- Imported entry point SHA-256: `f19e328b899d3c0d73e3ab81c6aff18ccc65a1c2256d01f7c1e0c5ba08927bda`.
- Candidate `release=false`; status `PASS_WITH_LIMITATIONS`.
- Parent candidate: 039; parent archive SHA-256 `72dad05c4846764d12bb33f0b0382aef520b2ef2d2ea847dea8d04f125ace8bc`.

## Verification

- Version gate: PASS.
- Node test files: 118; cases: 311/311 PASS.
- Legacy suites: 27; checks: 398/398 PASS.
- CSP: PASS; 37 inline script hashes verified, no `unsafe-inline` in `script-src`.
- Coverage: PASS after separate extraction (line 100%, branch 86%, function 98%).
- Browser component: PASS for 12 audit panels, isolated Chromium harness only.
- No hard-coded API credentials, bearer tokens or password literals found in the imported HTML.

## Candidate selection note

A separate later-dated `MOEX_StockForecast_150_NON_RELEASE.zip` was not selected: its embedded `PROJECT_STATE.json` is `BLOCKED`, its expected parent SHA is null, and its integration/product-specific gates were not run. Filename/date alone is not evidence of a later valid baseline.

## Not release-approved

Live provider APIs, native Windows storage/concurrency, full navigation/browser acceptance and PKI/legal authenticity remain unverified. No MASTER promotion or release is authorized.
