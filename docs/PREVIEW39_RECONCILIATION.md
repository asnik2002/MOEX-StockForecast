# Preview 39 — Source Reconciliation

Baseline: 7315cd52905f0df0fdd2e710ba18fe941632fdb0.
Current line: Preview 38 plus Preview 39 candidate changes.
Release Gate: BLOCKED. All new tests NOT_RUN.

| Historical area | Current evidence | Acceptance outstanding |
|---|---|---|
| 040.1 lifecycle flush | flushAppStore reads durable state | Chromium multi-tab |
| 040.2 serialized writes | sf4WithStoreWriterLock, commitStoreMutation | IndexedDB concurrent writers |
| 040.3 cache tickets and notifications | sf4ReserveCache, sf4CommitCache, sf4InitSync | delayed provider responses |
| 040.4 entity revisions | sf4StampEntities, sf4AssertEntity | UI call sites and browser |
| 040.4.1 ABA protection | schema 2, epochs, tokens, tombstones | entity regression suite |
| 040.4.2 ledger | createLedgerReplay | analytical and differential tests |
| 040.4.3 forecast direction | numericalDirection | mathematical regression suite |
| 040.4.4 FX stress | base currency exclusion | financial regression suite |
| Backup | prepareBackupCandidate, restoreBackupAux | IndexedDB failure injection and full restore |
| Legacy server | port 8765, /api/store | separate legacy server audit |
| PostgreSQL bridge | port 8786, archive routes | isolated PG19 transaction and concurrency tests |

Historical documents and original test modules are retained under reference/legacy-040.
The original tree remains in Git history. Presence of a function is not proof of behavioral equivalence.

New suites: test_preview39_parallel_writer.py, test_preview39_provider_tickets.cjs, test_preview39_financial.cjs, test_preview39_math.cjs,
test_preview39_ledger.cjs, test_preview39_integrity.py,
test_preview39_cache_collision.py, test_preview39_entity_revisions.cjs,
test_preview39_backup.cjs. Total 62 authored scenarios across nine new suites, none executed.
Historical differential assertions are not fully replaced by analytical checks.
Mock tests do not establish real database or browser behavior.

Remaining: full source inventory, call-site audit, backup transaction tests, parallel writer fencing tests,
strict distribution manifest regeneration, version alignment, CI activation
after approval, isolated PG19, Chromium, provider and soak acceptance.
Do not merge main or modify MASTER or production database.
