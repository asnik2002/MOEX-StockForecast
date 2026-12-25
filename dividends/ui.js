/* 040.4.79: read-only dividend research, separate source observations. */
(function(){'use strict';
const rootId='sf479-dividend-calendar',dbName='sf479-dividend-cache-v1';
const t=(ru,en)=>lang()==='en'?en:ru;
const txt=(tag,value)=>{const e=document.createElement(tag);e.textContent=value??'—';return e};
const db=()=>new Promise((resolve,reject)=>{const r=indexedDB.open(dbName,1);r.onupgradeneeded=()=>r.result.createObjectStore('symbols',{keyPath:'symbol'});r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error)});
async function localRead(){const d=await db();try{return await new Promise((res,rej)=>{const r=d.transaction('symbols').objectStore('symbols').getAll();r.onsuccess=()=>res(r.result);r.onerror=()=>rej(r.error)})}finally{d.close()}}
async function localSave(symbol,rows,meta={}){const d=await db();try{await new Promise((res,rej)=>{const tr=d.transaction('symbols','readwrite');const st=tr.objectStore('symbols'),r=st.get(symbol);r.onsuccess=()=>{const old=r.result?.rows||[],unique=new Map(old.map(x=>[JSON.stringify(x),x]));for(const x of rows)unique.set(JSON.stringify(x),x);st.put({...r.result,...meta,symbol,rows:[...unique.values()],received:new Date().toISOString()})};tr.oncomplete=res;tr.onerror=()=>rej(tr.error)})}finally{d.close()}}
function normalizeMoex(symbol,r){const date=r.registryclosedate;if(typeof date!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(date)||new Date(date+'T00:00:00Z').toISOString().slice(0,10)!==date||r.value==null||r.value===''||!Number.isFinite(Number(r.value))||Number(r.value)<0||!/^([A-Z]{3})$/.test(String(r.currencyid).toUpperCase())||(r.secid&&r.secid!==symbol))throw Error('Invalid MOEX dividend row');return {symbol,record:date,payment:null,lastBuy:null,declared:null,amount:String(r.value),currency:['SUR','RUR'].includes(String(r.currencyid).toUpperCase())?'RUB':String(r.currencyid).toUpperCase(),status:'observed',source:'MOEX ISS'}}
async function fetchBlock(path,block,signal){const ac=new AbortController(),abort=()=>ac.abort(),timer=setTimeout(abort,60000);signal?.addEventListener('abort',abort,{once:true});if(signal?.aborted)abort();try{const r=await fetch('https://iss.moex.com/iss/'+path,{signal:ac.signal,credentials:'omit',redirect:'error',cache:'no-store'});if(!r.ok)throw Error('MOEX HTTP '+r.status);const j=await r.json(),b=j[block];if(!b||!Array.isArray(b.columns)||!Array.isArray(b.data)||b.data.length>50000)throw Error('Invalid ISS block');return b.data.map(x=>{if(!Array.isArray(x)||x.length!==b.columns.length)throw Error('Invalid ISS row');return Object.fromEntries(b.columns.map((c,i)=>[c.toLowerCase(),x[i]]))})}finally{clearTimeout(timer);signal?.removeEventListener('abort',abort)}}
const eventDate=r=>r.record||r.payment||r.lastBuy||r.declared||'';
function localCompanies(entries,query,today){
 const q=query.toLowerCase(),out=[];
 for(const x of entries){
  if(![x.symbol,x.name,x.isin].some(v=>String(v||'').toLowerCase().includes(q)))continue;
  const r=x.rows.filter(r=>r.status!=='cancelled'&&Number(r.amount)>0).sort((a,b)=>eventDate(a).localeCompare(eventDate(b)));
  if(!r.length)continue;
  const last=r.at(-1),next=k=>r.map(v=>v[k]).filter(d=>d&&d>=today).sort()[0]||null;
  out.push({symbol:x.symbol,name:x.name||x.symbol,isin:x.isin,count:r.length,first:eventDate(r[0]),record:eventDate(last),payment:r.map(v=>v.payment).filter(Boolean).sort().at(-1)||null,nextRecord:next('record'),nextPayment:next('payment'),lastAmount:last.amount,currency:last.currency,lastRecord:last.record,lastBuy:last.lastBuy,source:last.source})
 }
 return out.sort((a,b)=>a.name.localeCompare(b.name)||a.symbol.localeCompare(b.symbol));
}
const offline=()=>typeof sf47ReadOnly==='function'&&sf47ReadOnly();
const moscowDay=(d=new Date())=>{const parts=new Intl.DateTimeFormat('en-CA',{timeZone:'Europe/Moscow',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(d);const get=k=>parts.find(x=>x.type===k).value;return get('year')+'-'+get('month')+'-'+get('day')};
let localScanOwner=null,localPaused=false,localRetryAfter=0,localFullAt=0,localLastError='';
function mount(v){if(v.querySelector('#'+rootId))return;const panel=document.createElement('section');panel.id=rootId;panel.className='card';panel.innerHTML=`<h2>${t('Компании с дивидендами','Dividend-paying securities')}</h2>
<p>${t('Список строится автоматически из реальных дивидендных событий по акциям. Историческое событие не гарантирует будущих выплат. В MOEX даты выплаты могут отсутствовать; T-Invest доступен при настроенном токене.','The list is built automatically from actual dividend observations. Historical events do not guarantee future payments. MOEX payment dates may be unavailable; T-Invest requires a configured token.')}</p>
<div class="row"><label class="field">${t('Источник','Source')}<select data-d="provider"><option value="moex">MOEX ISS</option><option value="tbank">T-Invest</option></select></label><label class="field">${t('Поиск компании / тикера / ISIN','Company / ticker / ISIN')}<input data-d="query"></label><button data-d="companies">${t('Все компании','All companies')}</button><button data-d="upcoming">${t('Ближайшие 90 дней','Next 90 days')}</button><button data-d="prev">←</button><button data-d="next">→</button><button data-d="export">CSV</button></div>
<p data-d="statusOut" role="status" aria-live="polite"></p><p data-d="info" role="status"></p><div class="table-wrap" data-d="table"></div>
<details><summary>${t('Управление загрузкой и периодом истории','Download management and history range')}</summary>
<div class="row"><label class="field">${t('С','From')}<input data-d="from" type="date" value="1900-01-01"></label><label class="field">${t('По','To')}<input data-d="to" type="date" value="2100-12-31"></label><button data-d="read">${t('Показать историю','Show history')}</button></div>
<div class="row"><label class="field">${t('Тикеры (необязательно, MOEX)','Optional tickers (MOEX)')}<input data-d="symbols" placeholder="SBER, GAZP, LKOH"></label><button data-d="start">${t('Обновить каталог / повторить ошибки','Refresh catalogue / retry failures')}</button><button data-d="pause">${t('Пауза','Pause')}</button><button data-d="resume">${t('Продолжить','Resume')}</button><button data-d="status">${t('Статистика','Statistics')}</button></div>
<p>${t('Отсечка не является датой выплаты. Неизвестные даты не рассчитываются искусственно.','Record date is not payment date. Missing dates are not inferred.')}</p></details>
<details><summary>${t('Сценарий денежных поступлений по показанным событиям','Cash flow scenario for displayed events')}</summary><p>${t('Введите количество бумаг и налог для сценария; только события с известной датой выплаты. Не подтверждает право на доход.','Enter quantities and scenario tax; known payment dates only. Does not establish entitlement.')}</p><label class="field">SBER=100; LKOH=10<input data-d="holding"></label><label class="field">${t('Налог, % (сценарий)','Tax, % (scenario)')}<input type="number" min="0" max="100" value="0" data-d="tax"></label><button data-d="calc">${t('Рассчитать','Calculate')}</button><pre data-d="cash"></pre></details>`;
const head=[...v.children].find(n=>n.classList.contains('pagehead'));v.insertBefore(panel,head?head.nextSibling:v.firstChild);const e=k=>panel.querySelector('[data-d="'+k+'"]'),sql=()=>pg416.active(),divApi=(a,x={})=>pg416.request('dividends/'+a,x,pageRequestSignal());
let offset=0,rows=[],more=false,total=0,companyMode=true,busy=false,controller=null,exact=null,readSeq=0,polling=false,ensured=null,filterTimer=null;
const message=(s)=>{if(panel.isConnected)e('statusOut').textContent=s};
async function status(){
 if(!sql()){e('provider').querySelector('[value=tbank]').disabled=true;if(!busy)message(offline()?t('Только локальный архив. Автозагрузка отключена.','Archive only. Automatic download disabled.'):t('Автономно: сохранённый каталог IndexedDB.','Standalone: cached catalogue in IndexedDB.')+(localLastError?' · '+localLastError:''));return null}
 const r=await divApi('status'),p=e('provider').value,c=r.coverage?.[p]||{discovered:0,checked:0,failed:0};
 const active=r.jobs.some(j=>j[0]===p&&['pending','running'].includes(j[1]));
 message((r.paused?t('Пауза','Paused'):active?t('Автоматический сбор','Automatic scan'):t('Очередь не активна','Queue idle'))+' · '+t('Проверено ','Checked ')+c.checked+'/'+c.discovered+' · '+t('Ошибок ','Failed ')+c.failed+' · '+r.worker+(r.errors.length?' · '+r.errors.map(x=>x.join(' ')).join('; '):''));
 e('provider').querySelector('[value=tbank]').disabled=!r.providers.includes('tbank');return r
}
function display(){if(companyMode){
 const table=document.createElement('table'),head=document.createElement('thead'),h=document.createElement('tr'),body=document.createElement('tbody');
 for(const c of [t('Компания / тикер','Company / ticker'),'ISIN',t('Сумма последнего события на акцию','Latest observed amount per share'),t('Валюта','Currency'),t('Последняя отсечка события','Latest event record'),t('Ближайшая отсечка','Next record'),t('Ближайшая выплата (источник)','Next payment (source)'),t('Последняя известная дата выплаты','Latest known payment date'),t('Наблюдений','Observations'),t('Источник','Source')])h.append(txt('th',c));head.append(h);table.append(head);
 for(const r of rows){const tr=document.createElement('tr'),button=txt('button',(r.name&&r.name!==r.symbol?r.name+' / ':'')+r.symbol);button.addEventListener('click',()=>{e('query').value=r.name||r.symbol;exact=r.symbol;companyMode=false;e('from').value='1900-01-01';e('to').value='2100-12-31';read().catch(err=>message(err.message))});const td=document.createElement('td');td.append(button);tr.append(td);
 for(const val of [r.isin,r.lastAmount,r.currency,r.lastRecord,r.nextRecord,r.nextPayment,r.payment,r.count,r.source])tr.append(txt('td',val));body.append(tr)}
 table.append(body);e('table').replaceChildren(table);e('info').textContent=t('Компаний с наблюдениями: ','Securities with observations: ')+total+' · '+t('Страница ','Page ')+(offset/100+1)+(rows.length?'':t(' · Нет сохранённых дивидендных событий. Список заполнится после получения данных источника.',' · No stored dividend observations yet. The list will populate as source data arrives.'));e('prev').disabled=!offset;e('next').disabled=!more;return
}const table=document.createElement('table'),head=document.createElement('thead'),tr=document.createElement('tr');for(const s of [t('Компания / тикер','Company / ticker'),'ISIN',t('На акцию','Per share'),t('Валюта','Currency'),t('Отсечка','Record'),t('Последняя покупка','Last buy'),t('Выплата (источник)','Payment (source)'),t('Объявлено','Declared'),t('Статус','Status'),t('Источник','Source')])tr.append(txt('th',s));head.append(tr);table.append(head);const body=document.createElement('tbody');for(const r of rows){const tr=document.createElement('tr');for(const val of [r.name?r.name+' / '+r.symbol:r.symbol,r.isin,r.amount,r.currency,r.record,r.lastBuy,r.payment,r.declared,r.status==='cancelled'?t('Отменено','Cancelled'):t('Наблюдение','Observation'),r.source])tr.append(txt('td',val));body.append(tr)}table.append(body);e('table').replaceChildren(table);e('info').textContent=t('Событий на странице: ','Events on page: ')+rows.length+' · '+t('Страница ','Page ')+(offset/100+1)+(rows.length?'':t(' · Данных нет: запустите загрузку или измените фильтр.',' · No data: scan or change filters.'));e('prev').disabled=!offset;e('next').disabled=!more}
async function read(reset=true){
 if(reset)offset=0;const seq=++readSeq,provider=e('provider').value,query=e('query').value,from=e('from').value,to=e('to').value,mode=companyMode,selected=exact,page=offset;
 if(!from||!to||from>to)throw Error(t('Неверный период','Invalid date range'));
 let result;
 if(mode){
  if(sql())result=await divApi('companies',{provider,query,offset:page});
  else{const all=localCompanies(await localRead(),query,moscowDay());result={rows:all.slice(page,page+100),total:all.length,more:all.length>page+100}}
 }else if(sql())result=await divApi('read',{provider,query:selected?'':query,symbol:selected,from,to,offset:page});
 else{
  if(provider!=='moex')throw Error('T-Invest: PostgreSQL required');const q=query.toLowerCase(),all=(await localRead()).flatMap(x=>x.rows.map(r=>({...r,name:x.name,isin:x.isin,received:x.received}))).filter(r=>(selected?r.symbol===selected:[r.symbol,r.name,r.isin].some(v=>String(v||'').toLowerCase().includes(q)))&&eventDate(r)>=from&&eventDate(r)<=to).sort((a,b)=>eventDate(b).localeCompare(eventDate(a))||a.symbol.localeCompare(b.symbol));result={rows:all.slice(page,page+100),more:all.length>page+100}
 }
 if(seq!==readSeq||!panel.isConnected)return;
 rows=result.rows;more=result.more;total=result.total??rows.length;display()
}
function symbols(){let v=e('symbols').value.trim().toUpperCase().split(/[ ,;\n]+/).filter(Boolean);if(v.length>1000||v.some(x=>!/^[-A-Z0-9._:]{1,100}$/.test(x)))throw Error('Invalid symbol list');return [...new Set(v)]}
async function scanLocal(list,force=false){
 if(offline()){message(t('Только локальный архив: загрузка запрещена.','Archive only: download disabled.'));return}if(e('provider').value!=='moex')throw Error('T-Invest: PostgreSQL required');
 if(busy||localScanOwner||(!force&&(localPaused||Date.now()<localRetryAfter||Date.now()-localFullAt<86400000)))return;
 busy=true;localPaused=false;localLastError='';controller=new AbortController();const signal=controller.signal;localScanOwner=controller;
 let done=0,errors=0,completed=false,full=!list.length;
 try{
  const cached=new Map((await localRead()).map(x=>[x.symbol,x])),meta=new Map();
  if(full){let start=0;const seen=new Set();
   for(let page=0;page<1000;page++){if(signal.aborted||!panel.isConnected||offline())return;
    const r=await fetchBlock('engines/stock/markets/shares/securities.json?iss.only=securities&securities.columns=SECID,SHORTNAME,ISIN&start='+start,'securities',signal);
    if(!r.length)break;const before=seen.size;
    for(const x of r)if(typeof x.secid==='string'&&/^[-A-Za-z0-9._:]{1,100}$/.test(x.secid)){seen.add(x.secid);meta.set(x.secid,{name:x.shortname||x.secid,isin:x.isin||null})}
    if(seen.size===before)throw Error('Repeated catalogue page');start+=r.length;message(t('Каталог: ','Catalogue: ')+seen.size);await new Promise(r=>setTimeout(r,2000));if(page===999)throw Error('Catalogue page limit')
   }list=[...seen]
  }
  for(const symbol of list){
   if(signal.aborted||!panel.isConnected||offline())return;
   const old=cached.get(symbol),m=meta.get(symbol)||{};
   if(!force&&old?.received&&Date.now()-Date.parse(old.received)<86400000){if(m.name&&old.name!==m.name)await localSave(symbol,[],m);done++;continue}
   try{const r=await fetchBlock('securities/'+encodeURIComponent(symbol)+'/dividends.json?iss.only=dividends','dividends',signal);await localSave(symbol,r.map(x=>normalizeMoex(symbol,x)),m);done++}catch(err){if(signal.aborted)return;errors++;localLastError=symbol+' · '+err.message;message(localLastError);if(/HTTP (429|503)/.test(err.message)){localRetryAfter=Date.now()+60000;return}}
   message(t('Проверено ','Checked ')+done+'/'+list.length+' · '+t('ошибок ','errors ')+errors);
   if(companyMode&&offset===0)await read(false);
   await new Promise(r=>setTimeout(r,2000))
  }completed=true;if(full&&!errors)localFullAt=Date.now();
 }finally{busy=false;if(localScanOwner===controller)localScanOwner=null;if(errors||!completed&&!signal.aborted)localRetryAfter=Date.now()+60000;
  if(panel.isConnected){message((completed?t('Проход завершён','Pass finished'):t('Проход остановлен','Pass stopped'))+': '+done+'/'+list.length+' · '+t('ошибок ','errors ')+errors);await read(false)}}
}
const bind=(key,fn)=>e(key).addEventListener('click',async()=>{try{await fn()}catch(err){message(err.message)}});
bind('start',async()=>{const list=symbols();if(sql()){await divApi('start',{providers:[e('provider').value],symbols:list});await status();await read(false)}else await scanLocal(list,true)});
bind('pause',async()=>{if(sql()){await divApi('pause');await status()}else{localPaused=true;controller?.abort()}});
bind('resume',async()=>{if(sql()){await divApi('resume');ensured=null;await tick()}else{localPaused=false;await scanLocal(symbols())}});
bind('status',status);bind('companies',()=>{companyMode=true;exact=null;e('query').value='';return read()});bind('read',()=>{companyMode=false;exact=null;return read()});bind('prev',async()=>{offset=Math.max(0,offset-100);await read(false)});bind('next',async()=>{if(more){offset+=100;await read(false)}});
bind('upcoming',async()=>{companyMode=false;exact=null;e('query').value='';const d=new Date(),h=new Date(d.getTime()+90*86400000);e('from').value=moscowDay(d);e('to').value=moscowDay(h);await read()});
bind('calc',()=>{if(companyMode)throw Error(t('Откройте историю событий','Open event history'));const qty=new Map();for(const s of e('holding').value.split(';').filter(x=>x.trim())){const [k,v]=s.split('=');if(!k||!Number.isFinite(Number(v))||Number(v)<0)throw Error('Invalid holding');qty.set(k.trim().toUpperCase(),Number(v))}const tax=Number(e('tax').value);if(!Number.isFinite(tax)||tax<0||tax>100)throw Error('Invalid tax');const sum={},groups=new Map();for(const r of rows){const k=[r.symbol,r.record,r.payment,r.currency].join('|');groups.set(k,(groups.get(k)||0)+1)}for(const r of rows){if(!r.payment||r.status==='cancelled')continue;if(groups.get([r.symbol,r.record,r.payment,r.currency].join('|'))>1)throw Error(t('Неоднозначные события: расчёт заблокирован','Ambiguous events: calculation blocked'));const k=r.payment.slice(0,7)+' '+r.currency;sum[k]=(sum[k]||0)+Number(r.amount)*(qty.get(r.symbol.toUpperCase())||0)*(1-tax/100)}e('cash').textContent=Object.entries(sum).sort().map(([k,v])=>k+': '+v.toFixed(2)).join('\n')||t('Нет событий с известной выплатой','No events with known payment date')});
bind('export',()=>{const keys=companyMode?['symbol','name','isin','count','first','record','payment','lastAmount','currency','lastRecord','nextRecord','nextPayment','source']:['symbol','name','isin','amount','currency','record','lastBuy','payment','declared','status','source','received'];const csv=x=>'"'+String(x??'').replace(/^[=+@-]/,"'$&").replaceAll('"','""')+'"';const blob=new Blob(['\ufeff'+keys.join(';')+'\n'+rows.map(r=>keys.map(k=>csv(r[k])).join(';')).join('\n')],{type:'text/csv;charset=utf-8'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='dividends479.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)});
e('query').addEventListener('input',()=>{exact=null;clearTimeout(filterTimer);filterTimer=setTimeout(()=>read().catch(err=>message(err.message)),200)});
e('provider').addEventListener('change',()=>{exact=null;companyMode=true;ensured=null;read().then(tick).catch(err=>message(err.message))});
async function tick(){
 if(polling||!panel.isConnected)return;polling=true;
 try{
  if(sql()){
   const p=e('provider').value;
   // In archive-only profile never trigger new network requests automatically.
   if(!offline()&&ensured!==p){const r=await divApi('ensure',{provider:p});if(!r.paused)ensured=p}
   await status();if(companyMode)await read(false)
  }else if(!busy){await status();if(companyMode)await read(false);if(!offline())scanLocal([]).catch(err=>{localLastError=err.message;message(err.message)})}
 }catch(err){message(err.message)}finally{polling=false}
}
read().catch(err=>message(err.message)).finally(tick);
const timer=setInterval(()=>{if(!panel.isConnected){clearInterval(timer);clearTimeout(filterTimer);controller?.abort();return}tick()},15000)
}
function boot(){
 const v=document.querySelector('#view');if(!v)return;
 const update=()=>{
  if(!v.querySelector('#dv-status'))return;
  const panel=v.querySelector('#'+rootId);if(!panel){mount(v);return}
  const head=[...v.children].find(n=>n.classList.contains('pagehead')),target=head?head.nextSibling:v.firstChild;
  if(target!==panel)v.insertBefore(panel,target)
 };

 new MutationObserver(update).observe(v,{childList:true,subtree:true});update()
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',boot,{once:true});else boot();
})();
