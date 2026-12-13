# Intake continuation 3

Baseline 33ca34f83443acc6e2dcc675c578f75cd7447932: prior CI 49125041043 fully passed. Restored exact original QA_040.json and PERFORMANCE_038.json. QA_040 reports 421 manifest entries, 427 archive files, 118 Node test files and 27 legacy suites. ZIP and manifest bytes still unavailable; historical results are not reproduced by GitHub. No separate source modules recovered.

New tests execute existing inline math modules in Node and native browser application methods in isolated Chromium with external HTTP blocked. Checks cover indicators, causal prefixes, invalid parameters, dated XIRR, ambiguous roots, TWR, exact-date FX, real IndexedDB, concurrent file imports via Web Locks, duplicate merge, backup download/restore and prototype rejection. These are new QA, not original tests. The original runtime is byte-identical.

Potential defect from source inspection: flushAppStore persists the tab-local store without refreshing under the writer lock; commitBackupCandidate also has no shared writer lock. Concurrent imports are scoped separately from stale-tab visibility/close/restore races. Do not interpret passing concurrent imports as proof of full lifecycle safety. Keep release=false; reproduce and resolve lifecycle races in a separately versioned runtime candidate with full provenance before any promotion.
