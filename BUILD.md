# Source intake build and QA

The existing single HTML remains the only runtime entry point. No server, CDN or package installation is needed to open it; live data may require provider network access. Full original build is BLOCKED until the verified archive is restored.

From a clean checkout with Node.js 22: `node tools/verify-intake.mjs`, `node --test tests/release-gate.test.mjs`. Set APP_FILE=app/MOEX_StockForecast_040.html, EXPECTED_SCRIPT_COUNT=35 and EXPECTED_ID_COUNT=18 before running `node tests/static-intake-check.mjs`. Browser smoke is new QA-only infrastructure: `npm install --no-save --no-package-lock --ignore-scripts playwright@1.56.1`, `npx --no-install playwright install chromium`, `node tests/browser-smoke.mjs`. Do not interpret smoke as full acceptance. Python 3.10+ is required only for read-only archive comparison. `node tools/release-gate.mjs` must exit 2 in this intake.

## Non-release 040.2
Run `node tools/build-040-2.mjs` then `node tools/verify-generated.mjs`. Output `dist/MOEX_StockForecast_040_2.html` is the standalone candidate. Parent and source are immutable; output bytes must match the candidate manifest. Do not mix older editing tabs sharing the same IndexedDB. Generated artifacts and user data remain untracked. The candidate gate is still BLOCKED.

## Non-release 040.3
Run `node tools/build-040-3.mjs` then `node tools/verify-generated.mjs 040.3`. Output `dist/MOEX_StockForecast_040_3.html`. 040.2 verification remains available with `node tools/verify-generated.mjs 040.2`. All historical builders remain unchanged. Close older editing tabs before starting 040.3. Release remains BLOCKED.

## Non-release 040.4 (CI blocked)
Run `node tools/build-040-4.mjs` then `node tools/verify-generated.mjs 040.4`. Generated `dist/MOEX_StockForecast_040_4.html` is not checked into Git. Expected SHA is independently replayed, pending actual runner verification. Earlier builders and verification commands are preserved. Do not deploy as MASTER.
