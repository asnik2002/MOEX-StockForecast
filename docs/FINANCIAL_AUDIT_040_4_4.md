# Financial audit, candidate 040.4.4 NON-RELEASE

Windows 11 user evidence for parent 040.4.3: 8/8 mathematical suite assertions, 0 failures, 4772.0644 ms. Prior full 311/311 original suite evidence applies to 040 source + 040.4.2 ledger module, not entire 040.4.4 app.
Defect: stressPortfolio applied defaultFxShockPct to positions and net dividend assumptions denominated in the portfolio base currency; cash correctly ignored the shock for base currency. For the independent two-currency fixture (baseline 3485 RUB), +10% USD/RUB shock gives incorrect 3823.5 RUB before fix; correct 3714.5 RUB, difference 109 RUB (100 position + 9 net dividend). New formula fixes base-asset FX shock to zero, regardless of chosen base currency. No change to foreign FX overrides, price/dividend cuts, financial engine, evidence engine, ledger replay or risk routines.

12/12 synthetic tests PASS, AutoDev 74/74 PASS on Linux: RUB/USD/EUR/CNY, extreme shocks, base-only and foreign-only, manual combined scenario and decomposition, input rejection, selected fundamental ratios, XIRR four day-count conventions, ambiguous roots, TWR with flows, historical risk and ledger stress. No real market accuracy or tax-law verification. Browser NOT_RUN. Full two-module regression runner prepared; actual 311-case 040.4.4 run pending Windows. It checks pinned original, rebuilds from temporary copy and substitutes exactly the two embedded modules corresponding to 040.4.4, with CSP hashes. The resulting original-based test HTML is not the entire 040.4.4 application. Release remains BLOCKED.

Build: node tools/build-040-4-4.mjs --rebuild-parent
Local regression: python tools/MOEX_040_4_4_FullRegression.py --project-root <original repo> --qa-kit <extracted QA kit>
Synthetic differential: node --test --test-concurrency=1 tests/financial-audit-040-4-4.test.mjs
