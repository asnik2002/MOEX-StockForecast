# License and third-party inventory

- Repository visibility: Private.
- No public license grant is made by this import.
- The imported single-file application has no external JavaScript or CSS imports. It does reference external data-provider/API endpoints; provider terms, API permissions and legal basis require separate review.
- The original MOEX_040.zip contains a QA-only vendored Acorn copy with an accompanying ACORN_LICENSE. That QA vendor code is not included in this initial entrypoint-only import.
- Source authorship and all historical vendor attributions must be reviewed before public distribution. Keep this repository Private.

## Original archive recovery (2026-12-13)
Exact original QA-only Acorn MIT notice imported at `original/040/qa_legacy/vendor/ACORN_LICENSE` (SHA-256 76a876cf886ff9be2a8b5e2e86514fed06223c8c9f0c1e9ee9606e93841e00b7). Vendor code is not yet imported. This is not a complete dependency/license or live provider terms review.

## Dependency review during original registry/QA recovery
- Archived QA-only `qa_legacy/vendor/acorn.js` declares version 8.15.0 (241575 bytes, SHA-256 fdb08546776ec6228b03e8d02b40d4ab3255bae5f401adba7ff5dad927ac5c9c). Accompanying original MIT notice exists and is already tracked. Vendor code remains excluded pending upstream byte provenance review; no claim of exact upstream distribution identity.
- NumPy 2.3.5 (BSD-3-Clause) and SciPy 1.17.0 (BSD-3-Clause) are development-only numerical-reference dependencies. Exact local reference regeneration observed; not vendored and not required by standalone HTML. Their transitive/bundled license review remains incomplete.
- Playwright is development-only; Chromium browser not redistributed. Provider agreements and source authorship review remain open. `licenseReviewComplete` stays false.

## Registry metadata check (2026-12-14)
Official npm registry https://registry.npmjs.org/acorn/8.15.0 confirms Acorn 8.15.0, MIT, gitHead 6dc537416ad628b3959b3ff963fbdcfdb380e0a3, tarball SHA-1 a360898bc415edaac46c8241f6383975b930b816. Official tarball bytes not obtained; do not claim archived dist/acorn.js equals published package. Archived Acorn remains excluded from Git; explicit local QA input accepted only with exact archived SHA-256. No public license grant or provider terms approval.
