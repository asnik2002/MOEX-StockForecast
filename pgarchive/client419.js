const Financial419=(()=>{
 const check=(ok,m)=>{if(!ok)throw Error(m)},num=v=>typeof v==='number'&&Number.isFinite(v),date=d=>typeof d==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(d)&&Number.isFinite(Date.parse(d))&&new Date(d).toISOString().slice(0,10)===d;
 const time=t=>{check(typeof t==='string'&&/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?(?:Z|[+-]\d{2}:\d{2})$/.test(t)&&date(t.slice(0,10))&&Number.isFinite(Date.parse(t)),'Требуется UTC/date-time с часовым поясом');return Date.parse(t)};
 function isin(s){if(typeof s!=='string'||!/^[A-Z]{2}[A-Z0-9]{9}[0-9]$/.test(s))return false;return [...s].map(c=>/[A-Z]/.test(c)?String(c.charCodeAt(0)-55):c).join('').split('').reverse().reduce((a,c,i)=>{let x=Number(c)*(i%2?2:1);return a+Math.floor(x/10)+x%10},0)%10===0}
 function calculate(x,origin){
  const {rows,actions,mode}=x,cut=time(origin.cutoff),day=new Date(cut).toISOString().slice(0,10),pub=origin.publication;
  check(isin(x.isin)&&['raw','split','total-return'].includes(mode)&&Number.isSafeInteger(pub)&&pub>=0&&Array.isArray(rows)&&rows.length<=20000&&Array.isArray(actions)&&actions.length<=5000,'Некорректный пакет');
  const select=(items,key,validate)=>{const map=new Map;for(const r of items){check(Number.isSafeInteger(r.publication)&&r.publication>=0,'Нет публикации');if(time(r.knownAt)>cut||r.publication>pub)continue;if(!validate(r))continue;let k=key(r),old=map.get(k);if(!old||r.publication>old.publication)map.set(k,r);else if(r.publication===old.publication)check(JSON.stringify(r)===JSON.stringify(old),'Конфликт ревизий')}return [...map.values()]};
  const raw=select(rows,r=>r.date,r=>{check(date(r.date),'Некорректная дата');if(r.date>=day||(r.retrievedAt&&time(r.retrievedAt)>cut))return false;check(r.isin===x.isin&&r.adjustment==='raw'&&!r.migration&&r.unit==='price'&&typeof r.seriesKey==='string'&&r.seriesKey&&/^[A-Z]{3}$/.test(r.currency),'Только исходные ряды с явным ISIN и единицей price');check(['open','high','low','close'].every(k=>num(r[k])&&r[k]>0)&&r.low<=Math.min(r.open,r.close)&&r.high>=Math.max(r.open,r.close)&&(r.volume==null||num(r.volume)&&r.volume>=0),'Некорректная свеча');return true}).sort((a,b)=>a.date.localeCompare(b.date));
  check(raw.length&&raw.every(r=>r.seriesKey===raw[0].seriesKey&&r.currency===raw[0].currency),'Нет PIT данных или смешаны источники');
  const latest=select(actions,a=>a.key,a=>{let r=a.action;check(typeof a.key==='string'&&a.key&&r&&r.isin===x.isin&&date(r.effectiveDate)&&['announced','confirmed','cancelled'].includes(r.status)&&(!r.announcementDate||date(r.announcementDate)),'Некорректное действие');return true});
  const events=new Map,factors=[];
  for(const a of latest){let r=a.action,d=r.effectiveDate;if(r.status!=='confirmed'||d>day||d<=raw[0].date||(r.announcementDate||'')>day)continue;if(!events.has(d))events.set(d,[]);events.get(d).push(a)}
  if(mode!=='raw')for(const [d,es] of [...events].sort()){check(es.length===1,'Неоднозначные действия одной даты');const a=es[0],r=a.action;let p=1,v=1;const dec=s=>{check(typeof s==='string'&&/^(?:0|[1-9][0-9]{0,17})(?:\.[0-9]{1,12})?$/.test(s)&&Number(s)>0,'Положительная десятичная строка обязательна');return Number(s)};
   if(['split','reverse_split'].includes(r.actionType)){let from=dec(r.ratioFrom),to=dec(r.ratioTo);check(r.actionType==='split'?to>from:to<from,'Направление split');check(raw.some(q=>q.date>=d),'Нет свечи после split');p=from/to;v=to/from}
   else if(r.actionType==='dividend'){if(mode==='split')continue;let prev=raw.filter(q=>q.date<d).at(-1),cash=dec(r.amount);check(prev&&raw.some(q=>q.date>=d)&&r.currency===raw[0].currency&&cash<prev.close,'Невозможно рассчитать дивиденд');p=(prev.close-cash)/prev.close}
   else throw Error('Неподдерживаемое действие: '+r.actionType);
   factors.push({date:d,priceFactor:p,volumeFactor:v,key:a.key,publication:a.publication})
  }
  const adjusted=raw.map(r=>{let p=1,v=1;for(const f of factors)if(r.date<f.date){p*=f.priceFactor;v*=f.volumeFactor}let a={date:r.date};for(const k of ['open','high','low','close','volume']){a[k]=r[k]==null?null:r[k]*(k==='volume'?v:p);check((k==='volume'&&a[k]===null)||(num(a[k])&&Math.abs(a[k])<=1e100&&(k==='volume'?a[k]>=0:a[k]>0)),'Переполнение')}return a});
  return {raw,adjusted,manifest:{algorithm:'419-equity-v1-js',mode,isin:x.isin,cutoff:origin.cutoff,publication:pub,actions:factors,seriesKey:raw[0].seriesKey,trust:'user-supplied timestamps; not verified'}}
 }
 function models(variant){
  const a=variant.adjusted.map(r=>Number(r.close));check(a.length>=5&&a.every(v=>num(v)&&v>0),'Не менее 5 свечей');let mean=a.slice(-20).reduce((s,x)=>s+x,0)/Math.min(20,a.length);
  const [forecast,slope]=linregForecast(a,1),rets=a.slice(1).map((v,i)=>Math.log(v/a[i])),avg=rets.reduce((s,x)=>s+x,0)/rets.length,vol=Math.sqrt(rets.reduce((s,x)=>s+(x-avg)**2,0)/(rets.length-1)*252);
  check([forecast,slope,mean,vol].every(num),'Невозможно рассчитать модель');return {observations:a.length,latestClose:a.at(-1),sma20:mean,logLinearNext:forecast,logSlope:slope,annualizedLogVolatility:vol}
 }
 function walk(x){check(Array.isArray(x.origins)&&x.origins.length>=1&&x.origins.length<=100,'1–100 origins');let prev=-Infinity,marker=-1;return x.origins.map(o=>{let t=time(o.cutoff);check(t>prev&&o.publication>=marker,'Origins must increase');prev=t;marker=o.publication;let v=calculate(x,o);return {cutoff:o.cutoff,publication:o.publication,manifest:v.manifest,models:models(v)}})}
 return {isin,calculate,models,walk}
})();
function pg419Mount(v){
 const el=id=>v.querySelector('#'+id),show=x=>{el('pg419Result').textContent=JSON.stringify(x,null,2)},status=x=>{el('pg419Status').textContent=x},req=(p,b)=>{if(!pg417.active())throw Error('Подключите PostgreSQL 040.4.19');return pg417.req('financial/'+p,b)},run=fn=>async()=>{try{await fn()}catch(e){status('Ошибка: '+redactSensitiveText(e.message))}};
 let pending=null,result=null;
 const body=()=>JSON.parse(el('pg419Input').value);
 el('pg419File').onchange=()=>{pending=null;el('pg419Commit').disabled=true};
 el('pg419Preview').onclick=run(async()=>{let f=el('pg419File').files[0];if(!f||f.size>8*1024*1024)throw Error('Файл до 8 МиБ');let bytes=new Uint8Array(await f.arrayBuffer()),s='';for(let i=0;i<bytes.length;i+=8192)s+=String.fromCharCode(...bytes.subarray(i,i+8192));let b={provider:el('pg419Provider').value,base64:btoa(s),context:JSON.parse(el('pg419Context').value),preview:true};let r=await req('evidence',b);pending={...b,preview:false,evidenceId:r.evidenceId};show(r);el('pg419Commit').disabled=false;status('Предпросмотр: источник не аутентифицирован; проверьте файл и отклонённые строки')});
 el('pg419Commit').onclick=run(async()=>{if(!pending)throw Error('Сначала предпросмотр');show(await req('evidence',pending));el('pg419Commit').disabled=true;pending=null;status('Исходные байты и наблюдения сохранены')});
 el('pg419Lookup').onclick=run(async()=>{show(await req('observations',body()));status('Справочные наблюдения; совпадения FIGI не выбираются автоматически')});
 el('pg419Review').onclick=run(async()=>{show(await req('action',body()));status('Сохранена проверенная оператором ревизия; источник не верифицирован автоматически')});
 el('pg419Origin').onclick=run(async()=>{show(await req('origin',{}));status('Зафиксирован текущий SQL origin; нельзя создавать задним числом')});
 el('pg419SQL').onclick=run(async()=>{let r=await req('variant',body());result={...r,models:Financial419.models(r)};show(result);status('SQL PIT: исходный и скорректированный ряды отдельно; полнота действий не доказана')});
 el('pg419Variant').onclick=run(async()=>{let r=await req('variant/get',body());result={...r,models:Financial419.models(r)};show(result);status('Отдельный SQL вариант, контроль SHA-256')});
 el('pg419Local').onclick=run(async()=>{let x=body(),r=Financial419.calculate(x,x.origins[0]);result={...r,models:Financial419.models(r),walk:Financial419.walk(x)};show(result);status('Локальный сценарий: отметки времени не подтверждены, SQL не использован')});
 el('pg419Export').onclick=run(async()=>{if(!result)throw Error('Сначала расчёт');let a=document.createElement('a'),u=URL.createObjectURL(new Blob([JSON.stringify(result,null,2)],{type:'application/json'}));a.href=u;a.download='MOEX_040_4_19_PIT_variant.json';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)});
}
