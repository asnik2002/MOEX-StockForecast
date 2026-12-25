// Optional full archive adapter: all API calls stay same-origin; file:// remains local.
const pg417=(()=>{
 const active=()=>pg416.active(),req=(p,x,s)=>pg416.request(p,x,s);
 const get=k=>req('event/get',{namespace:k.split(':')[0],key:k});
 const put=x=>req('event/put',{record:x});
 const ticks=(old,next,chunk)=>req('ticks/commit',{expected:old?[old.session,old.lastId]:null,next,chunk});
 const bulkGet=()=>req('bulk/get',{});
 const bulkCommit=(job,meta,rows,completed,covered)=>req('bulk/commit',{job,meta,rows,completed,covered});
 const lookup=(id,ticker)=>req('bulk/lookup',{id,ticker});
 const read=(series,from,to,limit)=>req('bulk/read',{series,from,to,limit});
 const covered=async(series,lo,hi)=>!!(await req('event/get',{namespace:'bulk/meta',key:series}))?.covered?.some(w=>w[0]<=lo&&w[1]>=hi);
 const catalog=async key=>{const x=await req('event/get',{namespace:'bulk/catalog',key});if(!x)throw Error('Нет страницы каталога SQL');return x.items};
 return {active,req,get,put,ticks,bulkGet,bulkCommit,lookup,read,covered,catalog};
})();
function pg417Mount(v,refresh){
 const el=id=>v.querySelector('#'+id),status=x=>{el('pg417Status').textContent=x},show=x=>{el('pg417Result').textContent=JSON.stringify(x,null,2)},check=()=>{if(!pg417.active())throw Error('Подключите PostgreSQL')};
 let backup=null,preview=null,marker=null;
 const run=fn=>async()=>{try{check();await fn()}catch(e){status('Ошибка: '+redactSensitiveText(e.message))}};
 el('pg417File').onchange=async()=>{backup=preview=null;el('pg417Apply').disabled=true;try{const f=el('pg417File').files[0];if(!f)return;if(f.size>24*1024*1024)throw Error('Лимит 24 МиБ исходного файла');const txt=await f.text();try{backup=JSON.parse(txt)}catch(e){backup=txt}status('Файл выбран: '+f.name)}catch(e){status(e.message)}};
 el('pg417Preview').onclick=run(async()=>{if(!backup)throw Error('Выберите файл');preview=null;el('pg417Apply').disabled=true;preview=await pg417.req('migrate-all',{backup,preview:true});show(preview);el('pg417Apply').disabled=false;status('Предпросмотр, записи не изменены')});
 el('pg417Apply').onclick=run(async()=>{if(!preview||!backup)throw Error('Сначала предпросмотр');if(!confirm('Перенести записи в PostgreSQL? Исходный архив остаётся неизменным.'))return;el('pg417Apply').disabled=true;const x=await pg417.req('migrate-all',{backup,preview:false,sha256:preview.sha256});show(x);preview=null;status('Импорт завершён');await refresh()});
 el('pg417Marker').onclick=run(async()=>{marker=(await pg417.req('marker',{})).publication;el('pg417Pub').value=String(marker);status('Зафиксирована публикация '+marker)});
 function publication(){const s=el('pg417Pub').value.trim();if(!s)return null;const n=Number(s);if(!Number.isSafeInteger(n)||n<0)throw Error('Неверная публикация');return n}
 el('pg417List').onclick=run(async()=>{const x=await pg417.req('event/list',{namespace:el('pg417Namespace').value,publication:publication(),after:el('pg417After').value,limit:25});show(x);el('pg417Pub').value=String(x.publication);status('Записей: '+x.items.length+' · следующий ключ: '+(x.next||'конец'))});
 el('pg417Get').onclick=run(async()=>{show(await pg417.req('event/get',{namespace:el('pg417Namespace').value,key:el('pg417Key').value,publication:publication()}))});
 el('pg417Register').onclick=run(async()=>{const instrument=JSON.parse(el('pg417Instrument').value);show(await pg417.req('instrument/register',{instrument}));status('Метаданные зарегистрированы отдельно, существующие котировки не переписаны')});
 el('pg417Trade').onclick=run(async()=>{show(await pg417.req('trades/read',{provider:'moex',market:'stock/shares',ticker:el('pg417TradeTicker').value.trim().toUpperCase(),session:el('pg417TradeDay').value,after:el('pg417TradeAfter').value||'0',publication:publication(),limit:100}))});
 el('pg417History').onclick=run(async()=>{show(await pg417.req('event/revisions',{namespace:el('pg417Namespace').value,key:el('pg417Key').value,after:Number(el('pg417Pub').value||0),limit:100}))});
 el('pg417Daily').onclick=run(async()=>{const p=publication();if(p===null)throw Error('Укажите номер публикации');const x=await pg417.req('read',{key:v.querySelector('#sf46A').value,publication:p});show(x?{key:x.key,count:x.rows.length,first:x.rows[0],last:x.rows.at(-1),rows:x.rows.filter(r=>r.date===v.querySelector('#pg416Day').value)}:null)});
}
