const test=require('node:test');
const assert=require('node:assert/strict');
const D=require('../src/dividend-engine.js');
const events=[
 {id:'DIV-1',ticker:'AAA',type:'DIVIDEND',amount:12,currency:'RUB',announcementDate:'2026-01-02',knownAt:'2026-01-02T12:00:00Z',exDate:'2026-02-01',recordDate:'2026-02-02',paymentDate:'2026-02-15',source:'issuer notice',status:'confirmed'},
 {id:'DIV-2',ticker:'BBB',type:'DIVIDEND',amount:5,currency:'RUB',announcementDate:'2026-02-01',knownAt:'2026-02-03T09:00:00Z',exDate:'2026-03-01',recordDate:'2026-03-02',paymentDate:'2026-03-15',source:'issuer notice'},
 {id:'SPLIT-1',ticker:'CCC',type:'SPLIT',ratio:2,effectiveDate:'2026-02-10',announcementDate:'2026-01-10',knownAt:'2026-01-10T09:00:00Z',source:'issuer notice',status:'confirmed'},
 {id:'DIV-UNKNOWN',ticker:'DDD',type:'DIVIDEND',amount:1,currency:'RUB',recordDate:'2026-02-01',knownAt:null,source:'legacy feed'}
];
test('DATA-08.3 corporate action timeline keeps announcement, effective and known-at dates distinct',()=>{
 const x=D.normalizeCorporateActionTimeline(events,'2026-02-20');assert.equal(x[0].announcementDate,'2026-01-02');assert.equal(x[0].knownAt,'2026-01-02T12:00:00Z');assert.equal(x[0].effectiveDate,'2026-02-01');assert.equal(x[0].temporallyEffective,true);assert.equal(x[0].provenanceStatus,'user-supplied-unverified');
});
test('DATA-08.3 eligibility filters future-known, future-effective and unknown-knownAt events',()=>{
 const x=D.eligibleCorporateActions(events,'2026-02-20','2026-02-20T23:59:59Z');assert.deepEqual(x.eligible.map(e=>e.id),['DIV-1','SPLIT-1']);assert.deepEqual(x.excluded.map(e=>[e.id,e.reason]),[['DIV-2','not-yet-effective'],['DIV-UNKNOWN','unknown-known-at']]);
 const early=D.eligibleCorporateActions(events,'2026-02-05','2026-02-05T10:00:00Z');assert.deepEqual(early.eligible.map(e=>e.id),['DIV-1']);assert.ok(early.excluded.some(e=>e.id==='SPLIT-1'&&e.reason==='not-yet-effective'));
});
test('DATA-08.3 rejects malformed dates, event fields and inconsistent dividend chronology',()=>{
 assert.throws(()=>D.normalizeCorporateActionTimeline([{...events[0],paymentDate:'2026-01-01'}],'2026-02-20'),/Inconsistent/);
 assert.throws(()=>D.normalizeCorporateActionTimeline([{...events[2],ratio:0}],'2026-02-20'),/Invalid split ratio/);
 assert.throws(()=>D.normalizeCorporateActionTimeline([{...events[0],knownAt:'2025-12-31T10:00:00Z'}],'2026-02-20'),/knownAt precedes/);
 assert.throws(()=>D.normalizeCorporateActionTimeline([{...events[0],id:'bad',html:'x'}],'2026-02-20'),/Invalid corporate action/);
});
test('DATA-08.4 issuer action snapshots version revisions and preserve knownAt independently of observation time',()=>{
 const first=D.diffIssuerActionSnapshots(null,[events[0],events[2]],'2026-02-01T10:00:00Z');assert.equal(first.version,1);assert.equal(first.events[0].knownAt,events[0].knownAt);assert.equal(first.events[0].firstObservedAt,'2026-02-01T10:00:00Z');
 const revised={...events[0],amount:14,knownAt:'2026-02-10T10:00:00Z'};const second=D.diffIssuerActionSnapshots(first,[revised,events[2]],'2026-02-11T10:00:00Z');assert.equal(second.summary.updated,1);assert.equal(second.events.find(e=>e.id==='DIV-1').version,2);assert.equal(second.events.find(e=>e.id==='DIV-1').firstObservedAt,first.events.find(e=>e.id==='DIV-1').firstObservedAt);
 const removed=D.diffIssuerActionSnapshots(second,[revised],'2026-02-12T10:00:00Z');assert.equal(removed.summary.removedFromFeed,1);assert.equal(removed.events.find(e=>e.id==='SPLIT-1').notEvidenceOfCancellation,true);
});
test('DATA-08.4 reappearance is recorded without treating feed removal as cancellation',()=>{
 const a=D.diffIssuerActionSnapshots(null,[events[0]],'2026-02-01T10:00:00Z');const b=D.diffIssuerActionSnapshots(a,[],'2026-02-02T10:00:00Z');const c=D.diffIssuerActionSnapshots(b,[events[0]],'2026-02-03T10:00:00Z');assert.ok(c.changes.some(x=>x.type==='inserted')===false);assert.equal(c.events[0].status,'confirmed');assert.equal(c.events[0].firstObservedAt,a.events[0].firstObservedAt);
});

test('DATA-08.3 date-only corporate-action eligibility uses start-of-day cutoff unless an explicit timestamp is supplied',()=>{
 const e=[{id:'D-SAME',ticker:'AAA',type:'DIVIDEND',amount:1,currency:'RUB',announcementDate:'2026-03-02',knownAt:'2026-03-10T10:00:00Z',exDate:'2026-03-10',recordDate:'2026-03-11',paymentDate:'2026-03-20',source:'issuer'}];
 const safe=D.eligibleCorporateActions(e,'2026-03-10');assert.equal(safe.eligible.length,0);assert.equal(safe.excluded[0].reason,'future-known');
 const close=D.eligibleCorporateActions(e,'2026-03-10','2026-03-10T12:00:00Z');assert.equal(close.eligible.length,1);
});
