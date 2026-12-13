const test=require('node:test');
const assert=require('node:assert/strict');
const D=require('../src/dividend-engine.js');
const feed={schema:'moex-stockforecast.issuer-corporate-action-feed',schemaVersion:1,source:{id:'ISSUER-A',name:'Issuer disclosure feed',uri:'https://issuer.example/events',provider:'issuer',retrievedAt:'2026-03-01T12:00:00Z'},events:[{id:'DIV-A',ticker:'AAA',type:'DIVIDEND',amount:10,currency:'RUB',announcementDate:'2026-02-20',knownAt:'2026-02-20T09:00:00Z',exDate:'2026-03-10',recordDate:'2026-03-11',paymentDate:'2026-03-20'}]};
test('DATA-08.5 feed adapter validates source envelope and preserves explicit knownAt and missing-date semantics',()=>{
 const r=D.importIssuerCorporateActionFeed(feed);assert.equal(r.events[0].knownAt,feed.events[0].knownAt);assert.equal(r.events[0].paymentDate,'2026-03-20');assert.equal(r.source.originVerified,false);assert.equal(r.summary.withKnownAt,1);assert.equal(r.events[0].knownAt,feed.events[0].knownAt);assert.equal(Object.hasOwn(r.events[0],'backtestEligible'),false);
 const round=D.importIssuerCorporateActionFeed(D.exportIssuerCorporateActionFeed(r));assert.equal(round.events[0].knownAt,feed.events[0].knownAt);
});
test('DATA-08.5 feed adapter refuses HTTP, future knownAt, source mismatch and unrecognized event fields',()=>{
 assert.throws(()=>D.importIssuerCorporateActionFeed({...feed,source:{...feed.source,uri:'http://issuer.example/events'}}),/HTTPS/);
 assert.throws(()=>D.importIssuerCorporateActionFeed({...feed,events:[{...feed.events[0],knownAt:'2026-03-02T00:00:00Z'}]}),/later than feed retrieval/);
 assert.throws(()=>D.importIssuerCorporateActionFeed({...feed,events:[{...feed.events[0],source:'other'}]}),/does not match/);
 assert.throws(()=>D.importIssuerCorporateActionFeed({...feed,events:[{...feed.events[0],paymentDate:'2026-03-20',extra:'x'}]}),/Invalid corporate action/);
 assert.throws(()=>D.importIssuerCorporateActionFeed('{bad json'),/Invalid corporate-action feed JSON/);
});
test('DATA-08.6 split replay applies only effective splits known at each as-of date',()=>{
 const rows=[
  {date:'2026-01-01',open:99,high:101,low:98,close:100,volume:1000},
  {date:'2026-01-02',open:49,high:51,low:48,close:50,volume:2000},
  {date:'2026-01-03',open:50,high:52,low:49,close:51,volume:2100}
 ];
 const splits=[
  {id:'SPLIT-KNOWN',ticker:'AAA',effectiveDate:'2026-01-02',ratio:2,knownAt:'2026-01-01T09:00:00Z',source:'issuer notice'},
  {id:'SPLIT-LATE',ticker:'AAA',effectiveDate:'2026-01-02',ratio:2,knownAt:'2026-01-03T09:00:00Z',source:'late correction'}
 ];
 const r=D.replaySplitAdjustmentsAsOf(rows,splits,['2026-01-01','2026-01-02','2026-01-03'],{cutoffs:['2026-01-01T00:00:00Z','2026-01-02T00:00:00Z','2026-01-03T12:00:00Z']});
 assert.equal(r.snapshots[0].adjustedRows[0].close,100);
 assert.equal(r.snapshots[1].adjustedRows[0].close,50);
 assert.equal(r.snapshots[1].adjustedRows[0].volume,2000);
 assert.ok(r.snapshots[1].excludedSplits.some(x=>x.id==='SPLIT-LATE'));
 assert.equal(r.snapshots[2].adjustedRows[0].close,25);
 assert.equal(r.snapshots[2].adjustedRows[1].close,50);
});
test('DATA-08.6 split replay rejects duplicate IDs, future as-of bars and excessive workload',()=>{
 const rows=[{date:'2026-01-01',close:100},{date:'2026-01-02',close:50}];
 const e={id:'S1',ticker:'AAA',effectiveDate:'2026-01-02',ratio:2,knownAt:'2026-01-01T09:00:00Z',source:'issuer'};
 assert.throws(()=>D.replaySplitAdjustmentsAsOf(rows,[e,{...e} ],['2026-01-02']),/Invalid split replay event/);
 assert.throws(()=>D.replaySplitAdjustmentsAsOf(rows,[e],['2026-01-03']),/exact bar dates/);
 assert.throws(()=>D.replaySplitAdjustmentsAsOf(rows,[e],['2026-01-01','2026-01-02'],{maxPairs:2}),/workload/);
 assert.throws(()=>D.replaySplitAdjustmentsAsOf([...rows].reverse(),[e],['2026-01-02']),/unsorted/);
});

test('DATA-08.6 date-only split replay excludes same-day announcements unless an explicit cutoff is supplied',()=>{
 const rows=[{date:'2026-05-01',close:100},{date:'2026-05-02',close:50}];const split={id:'S-DAY',ticker:'AAA',effectiveDate:'2026-05-02',ratio:2,knownAt:'2026-05-02T09:00:00Z',source:'issuer'};
 const safe=D.replaySplitAdjustmentsAsOf(rows,[split],['2026-05-02']);assert.equal(safe.snapshots[0].adjustedRows[0].close,100);assert.equal(safe.snapshots[0].excludedSplits[0].reason,'not-known-at-cutoff');
 const close=D.replaySplitAdjustmentsAsOf(rows,[split],['2026-05-02'],{cutoffs:['2026-05-02T12:00:00Z']});assert.equal(close.snapshots[0].adjustedRows[0].close,50);
});
