const test=require('node:test');
const assert=require('node:assert/strict');
const D=require('../src/dividend-engine.js');
const event=(amount=10)=>({ticker:'SBER',isin:'RU0009029540',recordDate:'2026-06-01',amount,currency:'RUB',exDate:null,paymentDate:null,knownAt:null,usableForTotalReturn:false});
test('DATA-08.2 snapshot diff tracks insertions and never invents historical knownAt',()=>{
 const s=D.diffCorporateActionSnapshots(null,[event()], '2026-12-12T10:00:00Z');assert.equal(s.version,1);assert.equal(s.summary.inserted,1);assert.equal(s.events[0].firstObservedAt,'2026-12-12T10:00:00Z');assert.equal(s.events[0].knownAt,null);assert.equal(s.events[0].backtestEligible,false);
});
test('DATA-08.2 snapshot diff records updates and removals without claiming cancellation',()=>{
 const a=D.diffCorporateActionSnapshots(null,[event()], '2026-12-12T10:00:00Z');
 const b=D.diffCorporateActionSnapshots(a,[event(12)], '2026-12-13T10:00:00Z');assert.equal(b.summary.updated,1);assert.equal(b.events[0].version,2);assert.equal(b.events[0].firstObservedAt,a.events[0].firstObservedAt);assert.equal(b.events[0].knownAt,null);
 const c=D.diffCorporateActionSnapshots(b,[], '2026-12-14T10:00:00Z');assert.equal(c.summary.removedFromFeed,1);assert.equal(c.events[0].notEvidenceOfCancellation,true);assert.equal(c.events[0].status,'removed-from-feed');
});
test('DATA-08.2 rejects duplicate or malformed snapshot records',()=>{
 assert.throws(()=>D.diffCorporateActionSnapshots(null,[event(),event()],'2026-12-12T10:00:00Z'),/duplicate/);
 assert.throws(()=>D.diffCorporateActionSnapshots(null,[{...event(),recordDate:'2026-02-30'}],'2026-12-12T10:00:00Z'),/Invalid or duplicate current/);
 assert.throws(()=>D.diffCorporateActionSnapshots({schema:'wrong'},[],'2026-12-12T10:00:00Z'),/Unsupported previous/);
});
test('DATA-08.2 repeated removals are not duplicated and reappearing records are versioned',()=>{
 const a=D.diffCorporateActionSnapshots(null,[event()], '2026-12-12T10:00:00Z');
 const b=D.diffCorporateActionSnapshots(a,[], '2026-12-13T10:00:00Z');
 const c=D.diffCorporateActionSnapshots(b,[], '2026-12-14T10:00:00Z');
 assert.equal(c.changes.length,0);assert.equal(c.summary.removedFromFeed,0);assert.equal(c.events[0].status,'removed-from-feed');
 const d=D.diffCorporateActionSnapshots(c,[event()], '2026-12-15T10:00:00Z');
 assert.equal(d.changes[0].type,'reappeared-in-feed');assert.equal(d.events[0].status,'active');assert.equal(d.events[0].version,2);assert.equal(d.events[0].knownAt,null);
});
