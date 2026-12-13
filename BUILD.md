# Source intake build and QA

The existing single HTML remains the only runtime entry point. No server, CDN or package installation is needed to open it; live data may require provider network access. Full original build is BLOCKED until the verified archive is restored.

From a clean checkout with Node.js 22: `node tools/verify-intake.mjs`, `node --test tests/release-gate.test.mjs`. Set APP_FILE=app/MOEX_StockForecast_040.html, EXPECTED_SCRIPT_COUNT=35 and EXPECTED_ID_COUNT=18 before running `node tests/static-intake-check.mjs`. Browser smoke is new QA-only infrastructure: `npm install --no-save --no-package-lock --ignore-scripts playwright@1.56.1`, `npx --no-install playwright install chromium`, `node tests/browser-smoke.mjs`. Do not interpret smoke as full acceptance. Python 3.10+ is required only for read-only archive comparison. `node tools/release-gate.mjs` must exit 2 in this intake.
