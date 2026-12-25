/* 426: execution-date FX basis, settlement effects, evidence-bound hypothetical fills. */
const Financial427Execution=(()=>{
 const P=Financial422,S=Financial427Sessions,V=Financial425,U=100000000n,{dec,str}=P,when=S.when,mul=(a,b)=>{let n=a*b,sg=n<0n?-1n:1n;return sg*((n*sg+U/2n)/U)};
 const ck=(v,m)=>{if(!v)throw Error(m)},sha=v=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v),cur=v=>/^[A-Z]{3}$/.test(v)&&!['XXX','XTS','UNK','ZZZ'].includes(v);
 const round=(a,b)=>(a+b/2n)/b;
 async function execution(x){
  const o=x.origin,cut=when(o.cutoff),b=x.baseCurrency,age=x.maxAgeHours??120;ck(cur(b)&&Number.isSafeInteger(o.publication)&&o.publication>=0&&Number.isFinite(age)&&age>0&&age<=720,'FX policy');ck(Array.isArray(x.fx)&&x.fx.length<=100000&&Array.isArray(x.accounts)&&x.accounts.length<=100,'Execution bounds');
  const pool=new Map;
  for(const r of x.fx){ck(cur(r.currency)&&r.currency!==b&&r.base===b&&sha(r.evidenceId)&&Number.isSafeInteger(r.publication)&&r.publication>=0&&when(r.at)<=when(r.knownAt)&&dec(r.rate)>0n,'FX reference invalid');if(r.publication>o.publication||when(r.knownAt)>cut)continue;let k=r.currency+'|'+when(r.at)+'|'+r.publication,old=pool.get(k);ck(!old||old.rate===r.rate&&old.evidenceId===r.evidenceId&&old.knownAt===r.knownAt,'FX revision conflict');pool.set(k,r)}
  const rates=[...pool.values()],rate=(c,t)=>{if(c===b)return {rate:'1',evidenceId:null};let r=rates.filter(r=>r.currency===c&&when(r.knownAt)<=t&&when(r.at)<=t).sort((a,b)=>when(b.at)-when(a.at)||b.publication-a.publication)[0];ck(r&&t-when(r.at)<=age*3600000,'Missing or stale historical FX '+c);return r};
  let accounts=[],seen=new Set;
  for(const a of x.accounts){
   ck(typeof a.id==='string'&&a.id.length&& !seen.has(a.id),'Duplicate account');seen.add(a.id);
   const native=await S.ledger(a.ledger,o),lots=new Map,pending=new Map,grants=new Map,journal=[];let realized=0n,settlement=0n,conversion=0n,fxBasis=0n,income=0n;
   const pos=i=>{if(!lots.has(i))lots.set(i,[]);return lots.get(i)}, qty=i=>pos(i).reduce((s,l)=>s+l.q,0n);
   const add=(i,q,n,b)=>pos(i).push({q,n,b});
   const consume=(i,q)=>{let n=0n,b=0n;ck(q>0n&&qty(i)>=q,'Insufficient lot');while(q){let l=pos(i)[0],k=q<l.q?q:l.q,nn=round(l.n*k,l.q),bb=round(l.b*k,l.q);n+=nn;b+=bb;l.n-=nn;l.b-=bb;l.q-=k;q-=k;if(!l.q)pos(i).shift()}return {n,b}};
   for(const e of a.ledger.events){let t=when(e.at);if(e.publication>o.publication||when(e.knownAt)>cut||t>cut)continue;let c=e.currency,i=e.isin,ty=e.type,z={id:e.id,type:ty,currency:c,at:e.at,evidenceId:e.evidenceId};let rr;const tr=n=>{rr=rate(c,t);z.fxEvidenceId=rr.evidenceId;z.fxRate=rr.rate;return mul(n,dec(rr.rate))};
    if(['BUY','SELL','BOND_BUY','BOND_SELL'].includes(ty)){let side=ty.endsWith('BUY')?'BUY':'SELL',q=dec(e.quantity),clean=mul(q,dec(e.price)),bond=ty.startsWith('BOND_'),aci=bond?dec(e.accruedInterest):0n,gross=clean+aci,net=side==='BUY'?gross+dec(e.fee):gross-dec(e.fee),val=tr(net);pending.set(e.id,{val,net,side});z.tradeBase=str(val);z.feeBase=str(tr(dec(e.fee)));if(bond)Object.assign(z,{cleanGross:str(clean),accruedInterest:str(aci),accruedInterestBase:str(tr(aci)),dirtyGross:str(gross),fee:str(dec(e.fee)),settlementAmount:str(net)});if(side==='BUY')add(i,q,net,val);else{let k=consume(i,q),local=net-k.n,pnl=val-k.b,fx=pnl-tr(local);realized+=pnl;fxBasis+=fx;Object.assign(z,{nativeRealized:str(local),baseRealized:str(pnl),fxBasisEffect:str(fx),baseCost:str(k.b)})}}
    else if(ty==='SETTLE'){let p=pending.get(e.tradeId);ck(p,'Missing trade');let v=tr(dec(e.amount)),d=p.side==='BUY'?p.val-v:v-p.val;settlement+=d;z.settlementBase=str(v);z.settlementFXEffect=str(d);pending.delete(e.tradeId)}
    else if(ty==='FX'){let v=tr(dec(e.amount)),r=rate(e.toCurrency,t),w=mul(dec(e.toAmount),dec(r.rate)),d=w-v;conversion+=d;Object.assign(z,{paidBase:str(v),receivedBase:str(w),conversionEffect:str(d),toFXEvidenceId:r.evidenceId,toFXRate:r.rate})}
    else if(['DEPOSIT','WITHDRAW','FEE','TAX'].includes(ty)){let v=tr(dec(e.amount));z.amountBase=str(v);if(ty==='FEE'||ty==='TAX')income-=v}
    else if(ty==='DIVIDEND_PAY'||ty==='COUPON_PAY'){let v=tr(dec(e.gross)-dec(e.tax));income+=v;z.netBase=str(v)}
    else if(ty==='DIVIDEND_ENTITLEMENT'||ty==='COUPON_ENTITLEMENT'){ck(qty(i)===dec(e.entitledQuantity),'Entitlement quantity not reconciled to explicit record-date holdings')}
    else if(ty==='BOND_AMORTIZATION'){
     const q=dec(e.entitledQuantity),f=dec(e.basisFraction),net=mul(q,dec(e.perShare))-dec(e.tax);
     let nv=0n,bv=0n;for(let l of pos(i)){let a=mul(l.n,f),b=mul(l.b,f);l.n-=a;l.b-=b;nv+=a;bv+=b}
     let v=tr(net),local=net-nv,pnl=v-bv,fx=pnl-tr(local);realized+=pnl;fxBasis+=fx;
     Object.assign(z,{entitledQuantity:str(q),basisFraction:str(f),amortizationBase:str(v),nativeCost:str(nv),baseCost:str(bv),nativeRealized:str(local),baseRealized:str(pnl),fxBasisEffect:str(fx)});
    }
    else if(ty==='REDEMPTION'){let q=dec(e.quantity),net=mul(q,dec(e.perShare))-dec(e.tax),k=consume(i,q),v=tr(net),local=net-k.n,pnl=v-k.b,fx=pnl-tr(local);realized+=pnl;fxBasis+=fx;Object.assign(z,{redemptionBase:str(v),nativeRealized:str(local),baseRealized:str(pnl),fxBasisEffect:str(fx),baseCost:str(k.b)})}
    else if(['SPLIT','REVERSE_SPLIT','MERGER','SPIN_OFF','RIGHTS_GRANT','RIGHTS_EXERCISE'].includes(ty)){let n=dec(e.ratioTo),d=dec(e.ratioFrom),j=e.successorISIN;const exact=q=>{ck(q*n%d===0n,'Fractional action');return q*n/d};
     if(ty==='SPLIT'||ty==='REVERSE_SPLIT'){for(let l of pos(i))l.q=exact(l.q)}
     else if(ty==='MERGER'){let q=qty(i),k=consume(i,q);add(j,exact(q),k.n,k.b)}
     else if(ty==='RIGHTS_EXERCISE'){let g=grants.get(e.actionId);ck(g&&g.right===i&&g.parent===j,'Exercise lacks matching reviewed rights grant');let q=dec(e.quantity),k=consume(i,q),newq=exact(q),sub=mul(newq,dec(e.subscriptionPrice));add(j,newq,k.n+sub,k.b+tr(sub))}
     else{let f=dec(e.basisFraction),q=0n,nn=0n,bb=0n;for(let l of pos(i)){q+=exact(l.q);let n=mul(l.n,f),b=mul(l.b,f);l.n-=n;l.b-=b;nn+=n;bb+=b}add(j,q,nn,bb);if(ty==='RIGHTS_GRANT')grants.set(e.actionId,{parent:i,right:j})}
    }journal.push(z)
   }
   let positions=native.positions.map(p=>{let q=qty(p.isin),n=pos(p.isin).reduce((s,l)=>s+l.n,0n),b=pos(p.isin).reduce((s,l)=>s+l.b,0n);ck(str(q)===p.quantity&&str(n)===p.basis,'Native basis reconciliation failed');return {...p,baseBasis:str(b)}});accounts.push({id:a.id,positions,cash:native.cash,pending:native.pending,entitlements:native.entitlements,journal,realizedTradeBase:str(realized),tradeFXBasisEffect:str(fxBasis),settlementFXEffect:str(settlement),conversionReferenceEffect:str(conversion),netIncomeBase:str(income),nativeHash:native.runHash})
  }
  const result={kind:'execution427-core',baseCurrency:b,origin:o,accounts,scope:'Explicit broker events and reference FX; trade FIFO base cost, settlement bridge and conversion benchmark; no cash-lot FX realization, tax advice or authentication of broker documents'};return {...result,runHash:await Financial420.hash(result)}
 }
 async function scenario(x){
  ck(Array.isArray(x.orders)&&x.orders.length<=1000,'Orders bounds');let map=new Map,checked=[];
  for(const a of x.accounts)for(const e of a.ledger.events)if(['BUY','SELL','BOND_BUY','BOND_SELL'].includes(e.type)&&e.publication<=x.origin.publication&&when(e.knownAt)<=when(x.origin.cutoff)&&when(e.at)<=when(x.origin.cutoff)){ck(!e.type.startsWith('BOND_'),'D1 scenarios do not model bond accrued interest');map.set(a.id+'|'+e.id,e);}
  for(const q of x.orders){let k=q.account+'|'+q.eventId,e=map.get(k);ck(e,'Unknown or duplicate scenario order');map.delete(k);let a=q.asset;ck(a.isin===e.isin,'Scenario ISIN');let quality={[a.isin]:q.quality};await V.qualityMarket({assets:[a],quality,origin:q.decision});await V.qualityMarket({assets:[a],quality,origin:x.origin});
   let r=await S.simulateOrder({...a,origin:q.decision,laterOrigin:x.origin,signal:q.signal});ck(r.status==='hypothetical-fill'&&r.side===e.type&&r.executedAt===e.at&&r.scheduledSession===e.sessionDate&&r.settlementDate===e.settlementDate&&r.currency===e.currency&&dec(r.quantity)===dec(e.quantity)&&dec(r.price)===dec(e.price)&&dec(r.fee)===dec(e.fee),'Scenario fill does not match reviewed execution');checked.push({account:q.account,eventId:e.id,fill:r})
  }ck(!map.size,'Every visible trade requires PIT order evidence');
  return {kind:'scenario426',fills:checked,accounting:await execution(x),scope:'Hypothetical D1 fills; corporate actions, funding, settlement and conversion explicitly supplied; no real orders'};
 }
 return {execution,scenario}
})();
