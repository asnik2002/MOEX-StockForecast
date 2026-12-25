// PostgreSQL D1 adapter. No persistent token, no cross-origin API, no silent failover.
const pg416=(()=>{
 let token='', enabled=false;
 const available=()=>location.origin==='http://127.0.0.1:8786';
 const active=()=>enabled&&available()&&sf46Mode()!=='off';
 async function request(path,payload={},signal,override){
  if(!available())throw Error('PostgreSQL доступен только на http://127.0.0.1:8786/');
  const secret=override||token;if(!secret)throw Error('Введите токен сеанса PostgreSQL');
  const controller=new AbortController(),cancel=()=>controller.abort(),timer=setTimeout(cancel,90000);
  if(signal?.aborted)cancel();signal?.addEventListener('abort',cancel,{once:true});
  try{
   const r=await sf46NetworkFetch('/archive/v1/'+path,{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+secret},body:JSON.stringify(payload),signal:controller.signal,cache:'no-store',credentials:'omit',redirect:'error'});
   const x=await r.json();if(!r.ok)throw Error('PostgreSQL: '+(x.error||r.status));return x;
  }finally{clearTimeout(timer);signal?.removeEventListener('abort',cancel)}
 }
 async function connect(secret){if(!secret)throw Error('Введите токен');await request('health',{},undefined,secret);token=secret;enabled=true}
 function disconnect(){enabled=false;token=''}
 async function get(k,signal){if(!active())return SF46Archive.get(k);return request('read',{key:k},signal)}
 async function ingest(k,m,w,result,at,signal){
  if(!active())return SF46Archive.update(k,old=>SF46Archive.mergeSeries(old,m,w,result.rows,at,result.complete));
  // Preserve the raw normalized incoming rows rather than merging away revisions.
  const rows=result.rows.map(r=>({...r,retrievedAt:r.retrievedAt||new Date(at).toISOString()}));
  const x=await request('ingest',{meta:m,window:w,rows,at,complete:result.complete===true,quality:result.rows.quality||null},signal);
  return x.series;
 }
 function compare(a,b,from,to,tolerance){
  const result=SF46Archive.compare(a,b,from,to,tolerance);
  if(!active())return result;
  return result.map(r=>{
   if(!r.a||!r.b||r.status==='notComparable')return r;
   if(['venue','unit','adjustment','board'].some(k=>!r.a[k]||!r.b[k]||r.a[k]==='unknown'||r.b[k]==='unknown'||r.a[k]!==r.b[k]))
    return {...r,status:'notComparable',reason:'dimensionUnknownOrMismatch',delta:null,pct:null,differences:[]};
   return r;
  })
 }
 return {available,active,request,connect,disconnect,get,ingest,compare,enabled:()=>enabled};
})();
function pg416Mount(v,refresh){
 const el=id=>v.querySelector('#'+id),status=msg=>{el('pg416Status').textContent=msg},report=msg=>{el('pg416Report').textContent=typeof msg==='string'?msg:JSON.stringify(msg,null,2)};
 let backup=null,preview=null;
 const run=fn=>async()=>{try{await fn()}catch(e){status('Ошибка: '+redactSensitiveText(e.message))}};
 const render=()=>status(!pg416.available()?'Автономный HTML: IndexedDB. Для SQL откройте адрес локального сервера.':pg416.active()?'PostgreSQL активен: дневные свечи.':'PostgreSQL выключен: IndexedDB. Для подключения выберите режим БД и сохраните настройки.');
 render();
 el('pg416Connect').disabled=!pg416.available();
 el('pg416Connect').onclick=run(async()=>{if(sf46Mode()==='off')throw Error('Сначала сохраните режим БД → интернет или Только БД');let pass=el('pg416Token').value;el('pg416Token').value='';await pg416.connect(pass);render();await refresh()});
 el('pg416Disconnect').onclick=run(async()=>{pg416.disconnect();backup=preview=null;el('pg416Commit').disabled=true;report('');render();await refresh()});
 el('pg416File').onchange=run(async()=>{preview=null;backup=null;el('pg416Commit').disabled=true;const f=el('pg416File').files[0];if(!f)return;if(f.size>32*1024*1024)throw Error('Максимум 32 МиБ');backup=JSON.parse(await f.text());status('Файл прочитан. Выполните предварительную проверку.')});
 el('pg416Preview').onclick=run(async()=>{if(!pg416.active()||!backup)throw Error('Подключите PostgreSQL и выберите JSON');preview=null;el('pg416Commit').disabled=true;preview=await pg416.request('migrate',{backup,preview:true});report(preview);el('pg416Commit').disabled=!!preview.rejected.length||!preview.series;status('Предпросмотр: '+preview.series+' рядов, '+preview.rows+' свечей. Ничего не записано.')});
 el('pg416Commit').onclick=run(async()=>{if(!pg416.active()||!backup||!preview||preview.rejected.length)throw Error('Требуется успешный предпросмотр');if(!confirm('Импортировать проверенные дневные свечи? IndexedDB не изменяется.'))return;el('pg416Commit').disabled=true;const x=await pg416.request('migrate',{backup,preview:false,sha256:preview.sha256});report(x);if(!x.committed)throw Error('Импорт не выполнен');status('Импорт завершён · '+x.rows+' свечей в пакете · SHA-256 '+x.sha256);preview=null;await refresh()});
 el('pg416Revision').onclick=run(async()=>{if(!pg416.active())throw Error('Подключите PostgreSQL');report(await pg416.request('revisions',{key:el('sf46A').value,date:el('pg416Day').value,limit:100,after:Number(el('pg416After').value||0)}))});
 el('pg416AsOf').onclick=run(async()=>{if(!pg416.active())throw Error('Подключите PostgreSQL');const t=new Date(el('pg416At').value);if(!Number.isFinite(t.getTime()))throw Error('Укажите дату и время');const x=await pg416.request('read',{key:el('sf46A').value,asOf:t.toISOString()});report(x?{key:x.key,count:x.rows.length,first:x.rows[0],last:x.rows.at(-1),rows:x.rows.filter(r=>r.date===el('pg416Day').value)}:null)});
}
