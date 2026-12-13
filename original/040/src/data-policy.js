/* Stage 45: conservative configurable provider policy. Client-side only. */
(function(root){'use strict';const caps=Object.freeze({moex:Object.freeze({rate:10,burst:20}),alor:Object.freeze({rate:.25,burst:1}),finam:Object.freeze({rate:3,burst:3}),tbank:Object.freeze({rate:5,burst:5}),custom:Object.freeze({rate:5,burst:5}),file:Object.freeze({rate:20,burst:20})}),ids=Object.keys(caps),obj=x=>x&&typeof x==='object'&&!Array.isArray(x);
function normalize(raw={}){if(!obj(raw)||Object.keys(raw).some(k=>!['version','order','limits','strictOffline'].includes(k))||(raw.version!==undefined&&raw.version!==1)||(raw.strictOffline!==undefined&&typeof raw.strictOffline!=='boolean'))throw Error('Invalid provider policy');let order=raw.order??['alor','moex','finam','tbank','custom','file'];if(!Array.isArray(order)||order.length!==ids.length||new Set(order).size!==ids.length||order.some(x=>!ids.includes(x)))throw Error('Order must contain six unique providers');let limits={};if(!obj(raw.limits??{}))throw Error('Invalid limits');for(let [id,p] of Object.entries(raw.limits??{})){if(!ids.includes(id)||!obj(p)||Object.keys(p).some(k=>!['rate','burst'].includes(k)))throw Error('Invalid provider '+id);let c=caps[id],rate=p.rate??c.rate,burst=p.burst??c.burst;if(!Number.isFinite(rate)||rate<.01||rate>c.rate||!Number.isInteger(burst)||burst<1||burst>c.burst)throw Error('Limit outside conservative cap '+id);limits[id]={rate,burst}}return{version:1,order:[...order],limits,strictOffline:raw.strictOffline===true}}
function limit(settings,id){let p=normalize(settings?.sf4DataPolicy||{});return Object.hasOwn(caps,id)?(p.limits[id]||caps[id]):{rate:1,burst:1}}
function order(settings,enabled,serverMode,legacy){let p=normalize(settings?.sf4DataPolicy||{});const active=new Set(Array.isArray(enabled)?enabled:[]),clean=q=>[...new Set(Array.isArray(q)?q:[])].filter(x=>ids.includes(x)&&active.has(x));if(settings?.dataSourceProfile==='offline'||(settings?.dataSourceProfile==='custom'&&settings?.primaryDataSource==='file'))return clean(['file']);if(serverMode)return clean(['moex']);if(settings?.dataSourceProfile!=='custom'||settings?.dataSourceMode==='manual'||settings?.dataSourceFallback===false)return clean(legacy);let primary=settings.primaryDataSource;return clean([primary,...p.order.filter(x=>x!==primary)])}
function allowFetch(settings,url,base,serverMode=false){let p=normalize(settings?.sf4DataPolicy||{});if(!p.strictOffline||settings?.dataSourceProfile!=='offline')return true;try{const u=new URL(url,base);if(['data:','blob:','file:'].includes(u.protocol))return true;if(serverMode&&u.origin===new URL(base).origin&&u.pathname.startsWith('/api/'))return false;return false}catch(_){return false}}
// DATA-06: compare only explicitly equivalent daily series; never infer a guilty provider from two sources.
function compareSeries(series,{thresholdPct=.5,minPeers=2}={}){
 if(!Array.isArray(series)||!Number.isFinite(thresholdPct)||thresholdPct<=0||thresholdPct>100||!Number.isInteger(minPeers)||minPeers<2)throw Error('Invalid comparison policy');
 const fields=['ticker','board','currency','interval','adjustment'], groups=new Map(), rejected=[], comparisons=[], quarantine=[];
 for(const item of series){
  if(!item||!ids.includes(item.provider)||!fields.every(k=>typeof item[k]==='string'&&item[k].trim())||item.interval!=='D1'||!['raw','adjusted'].includes(item.adjustment)||!Array.isArray(item.rows)){rejected.push({provider:item?.provider??null,reason:'missing-comparable-metadata'});continue}
  const key=JSON.stringify(fields.map(k=>item[k].trim().toUpperCase()));if(!groups.has(key))groups.set(key,new Map());const dates=groups.get(key);
  for(const r of item.rows){const d=r?.date;const prices=['open','high','low','close'];if(typeof d!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(d)||!Number.isFinite(Date.parse(d))||new Date(d).toISOString().slice(0,10)!==d||!prices.every(k=>Number.isFinite(r[k])&&r[k]>0)||r.low>Math.min(r.open,r.close)||r.high<Math.max(r.open,r.close)){rejected.push({provider:item.provider,date:d??null,reason:'invalid-candle'});continue}
   if(!dates.has(d))dates.set(d,new Map());const providers=dates.get(d);if(providers.has(item.provider)){providers.set(item.provider,null);rejected.push({provider:item.provider,date:d,reason:'duplicate-provider-date'})}else providers.set(item.provider,r);
  }
 }
 const diff=(a,b)=>Math.max(...['open','high','low','close'].map(k=>100*Math.abs(a[k]-b[k])/Math.max(a[k],b[k])));
 for(const [key,dates] of groups)for(const [date,providers] of dates){const rows=[...providers].filter(([,r])=>r!==null);if(rows.length<2)continue;let maxDiff=0;for(let i=0;i<rows.length;i++)for(let j=i+1;j<rows.length;j++)maxDiff=Math.max(maxDiff,diff(rows[i][1],rows[j][1]));const suspects=[];
  if(maxDiff>thresholdPct&&rows.length>=minPeers+1)for(const [id,r] of rows){const peers=rows.filter(([other])=>other!==id);if(peers.length>=minPeers&&peers.every(([,p])=>diff(r,p)>thresholdPct)&&peers.every(([,p],i)=>peers.slice(i+1).every(([,q])=>diff(p,q)<=thresholdPct)))suspects.push(id)}
  const status=maxDiff<=thresholdPct?'agree':suspects.length===1?'outlier':'unresolved';const record={key:JSON.parse(key),date,providers:rows.map(([id])=>id),maxDiffPct:maxDiff,status};comparisons.push(record);if(status==='outlier')quarantine.push({key:record.key,date,provider:suspects[0],reason:'peer-consensus-discrepancy'});
 }
 return {status:comparisons.length?'compared':'insufficient-comparable-data',comparisons,quarantine,rejected};
}
// Cache audit deliberately refuses to infer currency or adjustment from cache keys.
function auditCache(records,options={}){
 if(!Array.isArray(records))throw Error('Invalid cache records');
 const series=[],excluded=[];
 for(const record of records){
  const m=record?.comparisonMetadata;
  if(!m||!Array.isArray(record.items)||!Number.isFinite(record.savedAt)){excluded.push({key:record?.key??null,reason:'missing-explicit-cache-metadata'});continue}
  series.push({...m,rows:record.items});
 }
 return {...compareSeries(series,options),excluded,eligibleRecords:series.length};
}
// DATA-07: explicit session calendar only; never infer trading days from weekdays.
function auditGaps(rows,sessions,{from,to}={}){
 const valid=d=>typeof d==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(d)&&Number.isFinite(Date.parse(d))&&new Date(d).toISOString().slice(0,10)===d;
 if(!Array.isArray(rows)||!Array.isArray(sessions)||!valid(from)||!valid(to)||from>to||sessions.some(d=>!valid(d))||new Set(sessions).size!==sessions.length)throw Error('Invalid session calendar or range');
 const expected=sessions.filter(d=>d>=from&&d<=to).sort(),set=new Set(expected),seen=new Set(),duplicates=[],unexpected=[],invalid=[];
 for(const row of rows){const d=row?.date;if(!valid(d)){invalid.push(d??null);continue}if(d<from||d>to)continue;if(seen.has(d))duplicates.push(d);seen.add(d);if(!set.has(d))unexpected.push(d)}
 const missing=expected.filter(d=>!seen.has(d));return {status:expected.length?'audited':'no-calendar-sessions',expected:expected.length,present:expected.length-missing.length,missing,duplicates,unexpected,invalid};
}
// DATA-07: bounded, non-mutating repair using explicit session dates and a caller-supplied fetcher.
async function repairGaps(rows,sessions,range,fetcher,{maxRequests=10,signal}={}){
 if(typeof fetcher!=='function'||!Number.isInteger(maxRequests)||maxRequests<1||maxRequests>100)throw Error('Invalid repair policy');
 const before=auditGaps(rows,sessions,range), added=[], failures=[];
 if(before.duplicates.length||before.invalid.length||before.unexpected.length)throw Error('Resolve existing calendar anomalies first');
 const check=()=>{if(signal?.aborted)throw Error('Repair cancelled')};check();
 for(const date of before.missing.slice(0,maxRequests)){check();try{const r=await fetcher(date,signal);check();if(!r||r.date!==date||!['open','high','low','close'].every(k=>Number.isFinite(r[k])&&r[k]>0)||r.low>Math.min(r.open,r.close)||r.high<Math.max(r.open,r.close)||r.high<r.low)throw Error('Invalid repair candle');added.push({...r});}catch(e){check();failures.push({date,error:String(e.message||e)})}}
 const merged=[...rows.map(r=>({...r})),...added].sort((a,b)=>a.date.localeCompare(b.date));
 return {rows:merged,added,failures,before,after:auditGaps(merged,sessions,range),deferred:before.missing.slice(maxRequests)};
}
// Validate explicit provenance before accepting a repair from a provider adapter.
function validateRepairProvenance(row, date, expected){
 const p=row?.sf4Provenance;
 if(!expected||!['provider','ticker','board','marketGroup'].every(k=>typeof expected[k]==='string'&&expected[k].trim())||!ids.includes(expected.provider))throw Error('Invalid expected provenance');
 if(!p||p.status!=='observed'||!['provider','ticker','board','marketGroup'].every(k=>p[k]===expected[k])||row.board!==expected.board||row.date!==date||p.tradeDate!==date||p.requestFrom!==date||p.requestTo!==date||!Number.isFinite(Date.parse(p.retrievedAt)))throw Error('Repair provenance mismatch');
 return row;
}
// DATA-07: distinguish observed provenance from unverified imported history.
function auditRepairInput(rows,expected){
 if(!Array.isArray(rows)||!expected||!ids.includes(expected.provider)||!['ticker','board','marketGroup'].every(k=>typeof expected[k]==='string'&&expected[k].trim()))throw Error('Invalid repair input');
 const issues=[];for(const [index,r] of rows.entries()){
  const p=r?.sf4Provenance;let reason=null;
  if(!r||!['open','high','low','close'].every(k=>Number.isFinite(r[k])&&r[k]>0)||r.low>Math.min(r.open,r.close)||r.high<Math.max(r.open,r.close))reason='invalid-original-candle';
  else if(!p||p.status!=='observed')reason='unverified-original-provenance';
  else if(!['provider','ticker','board','marketGroup'].every(k=>p[k]===expected[k])||r.board!==expected.board||p.tradeDate!==r.date||!Number.isFinite(Date.parse(p.retrievedAt))||!SFDate(p.requestFrom)||!SFDate(p.requestTo)||!SFDate(r.date)||r.date<p.requestFrom||r.date>p.requestTo)reason='original-provenance-mismatch';
  if(reason)issues.push({index,date:r?.date??null,reason});
 }return {status:rows.length&&!issues.length?'consistent-declared-provenance':'unverified',issues,independentlyVerified:false};
}
function SFDate(d){return typeof d==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(d)&&Number.isFinite(Date.parse(d))&&new Date(d).toISOString().slice(0,10)===d}
// DATA-08/09/10: explicit, point-in-time corporate action preview, never writes cache.
function actionPreview(rows,events,calendar,{ticker,board,asOf}={}){
 if(!Array.isArray(rows)||!rows.length||rows.length>5000||!Array.isArray(events)||events.length>10000||!calendar||!Array.isArray(calendar.sessions)||!SFDate(asOf)||typeof ticker!=='string'||!ticker||typeof board!=='string'||!board||calendar.board!==board||typeof calendar.source!=='string'||!calendar.source.trim())throw Error('Invalid action preview context');
 const dates=new Set(calendar.sessions);if(dates.size!==calendar.sessions.length||calendar.sessions.some(d=>!SFDate(d)))throw Error('Invalid calendar');
 let prev='';for(const r of rows){if(!r||!SFDate(r.date)||r.date<=prev||r.date>asOf||!dates.has(r.date)||r.board!==board||!['open','high','low','close'].every(k=>Number.isFinite(r[k])&&r[k]>0)||r.low>Math.min(r.open,r.close)||r.high<Math.max(r.open,r.close))throw Error('Invalid raw candle');prev=r.date;}
 const seen=new Set(),eligible=[],excluded=[];for(const e of events){if(!e||e.ticker!==ticker||e.board!==board||!SFDate(e.date)||!SFDate(e.knownAt)||!['SPLIT','DISTRIBUTION'].includes(e.type)||!Number.isFinite(e.value)||e.value<=0||typeof e.source!=='string'||!e.source.trim())throw Error('Invalid action');const key=e.date+' '+e.type;if(seen.has(key))throw Error('Duplicate action');seen.add(key);if(e.knownAt>asOf||e.date>asOf){excluded.push({...e});continue}if(!dates.has(e.date))throw Error('Action date outside supplied calendar');if(e.date<=rows[0].date||e.date>rows.at(-1).date){excluded.push({...e});continue}if(!rows.some(r=>r.date===e.date))throw Error('Missing action session candle');eligible.push({...e});}
 const raw=rows.map(r=>({...r})),splitAdjusted=raw.map(r=>{let factor=1;for(const e of eligible)if(e.type==='SPLIT'&&e.date>r.date)factor*=e.value;if(!Number.isFinite(factor)||factor<=0)throw Error('Invalid cumulative split factor');const out={...r};for(const k of ['open','high','low','close']){out[k]=r[k]/factor;if(!Number.isFinite(out[k])||out[k]<=0)throw Error('Invalid adjusted price')}if(Number.isFinite(r.volume)){out.volume=r.volume*factor;if(!Number.isFinite(out.volume))throw Error('Invalid adjusted volume')}return out});
 return {raw,splitAdjusted,eligible,excluded,calendarVerified:false,cacheWriteAllowed:false,totalReturn:null,scope:'Declared events only; split ratio = new shares / old shares; distributions not applied; no independent verification'};
}
const api=Object.freeze({caps,normalize,limit,order,allowFetch,compareSeries,auditCache,auditGaps,repairGaps,validateRepairProvenance,auditRepairInput,actionPreview});root.SF4DataPolicy=api;if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(globalThis);
