# 040.4.3 — candidate, non-release

2026-12-18: Windows evidence for 040.4.2 optimized ledger module: 311/311 original Node test assertions, 118 files, 0 failures/skipped/todo, 52.246 seconds. Scope: verified original 040 source with exactly one optimized ledger module and corresponding embedded portfolio script/CSP, not full candidate application. Archive 412 verified tracked / 427 entries; 15 exclusions remain. Browser NOT_RUN; release BLOCKED.

Independent synthetic Evidence model audit: 30 registered models; all finite positive, constant and multiplicative price scale cases; analytical exponential trend examples; independent rolling MAE/RMSE/MAPE; matured target weights and holdout boundary; fail-closed invalid input. On constant price 100, old 040.4.2 benchmark gives 29 of 30 models zero direction accuracy although price deviations were numerical roundoff. New benchmark, holdout and ensemble use a scale-relative numerical equivalence tolerance of 1e-12. Actual directional changes above this tolerance remain directional. This is explicitly not a price tick, market threshold, signal or configured directionBand. No change to prediction kernels, weights, price metrics or ledger. All comparisons outside directionAccuracy remain exactly equal on checked datasets. 8/8 new tests PASS; AutoDev 74/74 PASS in Linux environment. No empirical market-data accuracy validation, full financial or browser acceptance yet.

Build: node tools/build-040-4-3.mjs --rebuild-parent
Test: node --test --test-concurrency=1 tests/math-evidence-040-4-3.test.mjs
Parent and candidate hashes pinned in manifest. Old archived source and release state untouched.
