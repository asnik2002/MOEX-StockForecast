/* 425 — multi-source coverage, dynamic currency bridge, currency-separated strategy. */
const Financial425=(()=>{
 const ck=(v,m)=>{if(!v)throw Error(m)},S=100000000n,dec=Financial422.dec,str=Financial422.str,when=Financial422Sessions.when,hash=Financial420.hash,sha=v=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v),cur=v=>typeof v==='string'&&/^[A-Z]{3}$/.test(v)&&!['XXX','XTS','UNK','ZZZ'].includes(v);
 const mul=(a,b)=>{let n=a*b,g=n<0n?-1n:1n;return g*((n*g+S/2n)/S)};
 const div=(a,b)=>{ck(a>0n&&b>0n,'positive FX leg');return (a*S+b/2n)/b};
 const canon=x=>JSON.stringify(x,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)?Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
 const visible=(r,o)=>{ck(Number.isSafeInteger(r.publication)&&r.publication>=0,'publication');return r.publication<=o.publication&&when(r.knownAt)<=when(o.cutoff)};
 function rate(x,c,o){
  if(c===x.baseCurrency)return {rate:S,ref:null};
  let cut=when(o.cutoff),age=x.maxAgeHours??120;ck(age>0&&age<=720,'FX age policy');
  let latest=null;
  for(let r of x.fx||[]){if(r.currency!==c||r.base!==x.baseCurrency||!visible(r,o))continue;
   ck(sha(r.evidenceId)&&dec(r.rate)>0n&&when(r.at)<=when(r.knownAt),'FX mark evidence');
   let t=when(r.at);if(t>cut||cut-t>age*3600000)continue;
   if(!latest||t>when(latest.at)||t===when(latest.at)&&r.publication>latest.publication)latest=r;
   else if(t===when(latest.at)&&r.publication===latest.publication)ck(canon(r)===canon(latest),'conflicting FX revision');
  }
  ck(latest,'missing or stale FX '+c);return {rate:dec(latest.rate),ref:latest};
 }
 // Explicit same-provider same-effective-time cross-rate. Returns derived evidence, never execution prices.
 async function cross(x){
  ck(cur(x.baseCurrency)&&cur(x.commonBase)&&x.baseCurrency!==x.commonBase&&Array.isArray(x.legs)&&x.legs.length>=2&&x.legs.length<=10000,'cross-rate scope');
  let groups=new Map;
  for(let r of x.legs){if(!visible(r,x.origin))continue;
   ck(cur(r.currency)&&r.base===x.commonBase&&r.currency!==x.commonBase&&typeof r.source==='string'&&r.source.length>0&&sha(r.evidenceId)&&when(r.at)<=when(r.knownAt)&&when(r.at)<=when(x.origin.cutoff)&&dec(r.rate)>0n,'cross leg');
   let k=JSON.stringify([r.source,when(r.at)]),m=groups.get(k)||new Map,a=m.get(r.currency);
   if(!a||r.publication>a.publication)m.set(r.currency,r);else if(r.publication===a.publication)ck(canon(r)===canon(a),'cross leg conflict');groups.set(k,m)
  }
  let out=[];
  for(let m of groups.values()){let b=m.get(x.baseCurrency);if(!b)continue;
   for(let c of m.keys()){if(c===x.baseCurrency)continue;let a=m.get(c),v=div(dec(a.rate),dec(b.rate));ck(v>0n,'cross precision underflow');out.push({currency:c,base:x.baseCurrency,rate:str(v),at:a.at,knownAt:new Date(Math.max(when(a.knownAt),when(b.knownAt))).toISOString(),publication:Math.max(a.publication,b.publication),evidenceId:await hash([a,b]),derivedFrom:[a,b],source:a.source})}
   let v=div(S,dec(b.rate));ck(v>0n,'inverse precision underflow');out.push({currency:x.commonBase,base:x.baseCurrency,rate:str(v),at:b.at,knownAt:b.knownAt,publication:b.publication,evidenceId:await hash([b,'inverse']),derivedFrom:[b],source:b.source})
  }
  ck(out.length,'no common time/source FX pairs');return {kind:'cross-fx',marks:out,scope:'Derived reference cross-rates, latest knowledge of both legs; not broker execution.'}
 }
 async function referenceFX(x,snapshot){
  ck(cur(x.baseCurrency)&&Array.isArray(snapshot.packets)&&snapshot.packets.length<=30,'reference FX snapshot');
  let legs=[];
  for(let p of snapshot.packets){ck(p.provider==='cbr-daily'&&sha(p.id)&&sha(p.reviewEvidenceId)&&sha(p.rawHash),'CBR reviewed packet required');
   if(!visible(p,snapshot.origin))continue;
   for(let r of p.rows){ck(r.base==='RUB'&&r.kind==='official-reference-not-execution'&&cur(r.currency)&&r.currency!=='RUB'&&dec(r.rate)>0n,'CBR normalized row');
    let at=r.date+'T00:00:00+03:00',t=when(at);if(t>when(snapshot.origin.cutoff))continue;
    legs.push({currency:r.currency,base:'RUB',rate:r.rate,at,knownAt:new Date(Math.max(t,when(p.knownAt))).toISOString(),observedAt:p.knownAt,publication:p.publication,evidenceId:p.reviewEvidenceId,source:'CBR-reference',packetId:p.id,rawHash:p.rawHash})
   }
  }
  ck(legs.length,'no effective reviewed CBR observations');
  if(x.baseCurrency==='RUB')return {kind:'cross-fx',marks:legs,scope:'CBR reference marks; availability is max(effective time, observation); not execution.'};
  return cross({baseCurrency:x.baseCurrency,commonBase:'RUB',origin:snapshot.origin,legs})
 }
 async function gate(a,q,o,src){
  ck(a.isin===q.isin&&a.market===q.market&&a.board===q.board&&a.zone===q.zone&&canon(a.calendar)===canon(q.calendar)&&q.sources.includes(src),'quality identity/calendar mismatch');
  let to=Financial422Sessions.marketDate(when(o.cutoff),q.zone);ck(to>=q.from&&to<=q.to,'origin outside quality coverage');
  let r=await Financial424.quality({...q,to,origin:o});ck(r.complete,'source quality blocked '+a.isin+' '+o.cutoff);
  let m=new Map;for(let z of q.rows){if(z.source!==src||!visible(z,o))continue;let p=m.get(z.date);if(!p||p.publication<z.publication)m.set(z.date,z)}
  let v=Financial422Sessions.series(a,o);ck(v.raw.length===r.eligible,'model/source range mismatch');
  for(let z of v.raw){let p=m.get(z.date);ck(p&&z.date>=q.from&&z.date<=to&&z.currency===q.currency&&z.publication===p.publication&&z.knownAt===p.knownAt&&['open','high','low','close','volume'].every(k=>Number(p[k])===z[k]),'model/source row mismatch')}
  return r.runHash
 }
 async function qualityMarket(x){
  ck(Array.isArray(x.assets)&&x.assets.length>=1&&x.assets.length<=30,'assets');let checked=[];
  for(let a of x.assets){let q=x.quality[a.isin];ck(q,'missing quality pack');checked.push({isin:a.isin,qualityHash:await gate(a,q.quality,x.origin,q.source)})}
  return {...await Financial422.market(x,x.origin),checked}
 }
 async function qualityModels(x){
  ck(Array.isArray(x.model.origins)&&x.model.origins.length>0&&x.model.origins.length<=100,'origins');let checked=[];
  for(let o of x.model.origins)checked.push({origin:o,qualityHash:await gate(x.model,x.quality,o,x.modelSource)});
  return {kind:'quality-models',quality:checked,model:await Financial422Sessions.models(x.model.origins.map(o=>({x:x.model,o})),x.model.options||{})}
 }
 async function exposure(x,o){
  let p=await Financial424.accrued({...x,origin:o});ck(p.complete,'incomplete NAV');let m=new Map;
  function add(c,n){m.set(c,(m.get(c)||0n)+n)}
  for(let a of p.base.accounts){
   for(let c of a.ledger.cash)add(c.currency,dec(c.settled,true));
   for(let z of a.ledger.pending)add(z.currency,(z.side==='BUY'?-1n:1n)*dec(z.amount));
   for(let z of a.positions)add(z.currency,mul(dec(z.quantity),dec(z.mark.price)))
  }
  for(let e of p.entitlements){ck(e.expectedTax!==null,'tax estimate missing');add(e.currency,dec(e.gross)-dec(e.expectedTax))}
  return {m,p}
 }
 async function attribution(x){
  ck(Array.isArray(x.boundaries)&&x.boundaries.length>=2&&x.boundaries.length<=100&&cur(x.baseCurrency),'boundaries');
  // Reuse the exact-flow and late-event gate before decomposing NAV.
  let performance=await Financial424.ledgerPerformance(x),prior=null,intervals=[];
  for(let b of x.boundaries){let o=b.origin,a=await exposure(x,o);
   if(prior){let f=new Map;for(let account of a.p.base.accounts)for(let z of account.flows)if(when(z.at)===when(o.cutoff))f.set(z.currency,(f.get(z.currency)||0n)+dec(z.amount,true));
    let currencies=[...new Set([...prior.m.keys(),...a.m.keys(),...f.keys()])].sort(),details=[],local=0n,fx=0n,cross=0n,bridge=0n;
    for(let c of currencies){let q0=prior.m.get(c)||0n,q1=(a.m.get(c)||0n)-(f.get(c)||0n);if(q0===0n&&q1===0n)continue;let r0=rate(x,c,prior.o),r1=rate(x,c,o),d=q1-q0,dr=r1.rate-r0.rate,l=mul(d,r0.rate),v=mul(q0,dr),z=mul(d,dr),change=mul(q1,r1.rate)-mul(q0,r0.rate);
     local+=l;fx+=v;cross+=z;bridge+=change;details.push({currency:c,startNative:str(q0),endBeforeFlowNative:str(q1),externalFlowNative:str(f.get(c)||0n),startRate:str(r0.rate),endRate:str(r1.rate),localEffect:str(l),fxEffect:str(v),interaction:str(z),roundingResidual:str(change-l-v-z),startEvidence:r0.ref,endEvidence:r1.ref})}
    let point=performance.points[intervals.length+1],change=dec(point.beforeNav)-dec(performance.points[intervals.length].afterNav),res=change-local-fx-cross;
    intervals.push({origin:o,localEffect:str(local),fxEffect:str(fx),interaction:str(cross),roundingResidual:str(res),componentRounding:str(bridge-local-fx-cross),navAggregationRounding:str(change-bridge),netChange:str(change),externalFlow:point.externalFlow,details})
   }prior={...a,o}
  }
  let out={kind:'dynamic-fx',baseCurrency:x.baseCurrency,intervals,performance,scope:'Endpoint native net assets (cash, pending, positions, accrued dividends); exact external flow boundaries. Local effect includes trades, corporate events and internal FX conversions; not trade-level realized FX. Interaction explicit, rounding reconciled.'};return {...out,runHash:await hash(out)}
 }
 async function strategy(x){
  ck(cur(x.baseCurrency)&&Array.isArray(x.sleeves)&&x.sleeves.length>=2&&x.sleeves.length<=10&&Array.isArray(x.cycles)&&x.cycles.length>=2&&x.cycles.length<=50,'multi-currency sleeves/cycles');
  let seen=new Set,listings=new Set,results=[],initial=0n,points=x.cycles.map(c=>({origin:c.evaluation,nav:0n,sleeves:[]}));
  for(let sleeve of x.sleeves){ck(cur(sleeve.currency)&&!seen.has(sleeve.currency),'unique sleeve currency');seen.add(sleeve.currency);ck(Array.isArray(sleeve.assets)&&sleeve.assets.length>=2,'assets');
   let proofs=[];for(let a of sleeve.assets){let k=JSON.stringify([a.isin,a.market,a.board]);ck(!listings.has(k),'duplicate listing across sleeves');listings.add(k);let q=sleeve.quality?.[a.isin];ck(q,'quality pack required');for(let c of x.cycles)for(let o of [c.decision,c.evaluation])proofs.push({isin:a.isin,origin:o,qualityHash:await gate(a,q.quality,o,q.source)})}
   let r=await Financial423.strategy({...sleeve,cycles:x.cycles}),rr=rate(x,sleeve.currency,x.cycles[0].decision);initial+=mul(dec(r.startingNAV),rr.rate);
   for(let [i,c] of r.cycles.entries()){let f=rate(x,sleeve.currency,c.evaluation),v=mul(dec(c.endingNAV),f.rate);points[i].nav+=v;points[i].sleeves.push({currency:sleeve.currency,nativeNAV:c.endingNAV,rate:str(f.rate),baseNAV:str(v),evidence:f.ref})}
   results.push({currency:sleeve.currency,initialRate:str(rr.rate),initialEvidence:rr.ref,proofs,result:r})
  }
  ck(initial>0n,'initial NAV');let out={kind:'multi-currency-strategy',baseCurrency:x.baseCurrency,initialNAV:str(initial),points:points.map(p=>({...p,nav:str(p.nav)})),sleeves:results,totalReturn:Number(points.at(-1).nav)/Number(initial)-1,scope:'Independent pre-funded currency sleeves, no automatic FX trades/cross-sleeve reallocation. Existing conservative execution and corporate-action refusal retained; hypothetical fills only.'};return {...out,runHash:await hash(out)}
 }
 async function parity(x,snapshot){return Financial424.quality({...x,origin:snapshot.origin,rows:snapshot.rows.filter(r=>r.isin===x.isin&&r.market===x.market&&r.board===x.board&&r.currency===x.currency&&x.sources.includes(r.source)),calendar:snapshot.calendar})}
 return {cross,referenceFX,qualityMarket,qualityModels,attribution,strategy,parity};
})();
