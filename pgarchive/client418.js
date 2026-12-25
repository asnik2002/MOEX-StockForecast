function pg418Mount(v){
 const el=id=>v.querySelector('#'+id),status=x=>{el('pg418Status').textContent=x},show=x=>{el('pg418Result').textContent=JSON.stringify(x,null,2)};
 const call=(route,body)=>{if(!pg417.active())throw Error('Подключите PostgreSQL 040.4.18');return pg417.req(route,body)};
 const run=fn=>async()=>{try{await fn()}catch(e){status('Ошибка: '+redactSensitiveText(e.message))}};
 el('pg418Register').onclick=run(async()=>{const kind=el('pg418Kind').value,record=JSON.parse(el('pg418Record').value);show(await call('reference/register',{kind,record}));status('Запись проверена; прежние котировки не изменены')});
 el('pg418List').onclick=run(async()=>{const value=el('pg418Publication').value.trim(),publication=value===''?null:Number(value);if(publication!==null&&(!Number.isSafeInteger(publication)||publication<0))throw Error('Неверная публикация');const x=await call('reference/list',{kind:el('pg418Kind').value,isin:el('pg418ISIN').value.trim().toUpperCase()||null,publication,after:el('pg418After').value.trim(),limit:100});show(x);el('pg418Publication').value=String(x.publication);if(x.next)el('pg418After').value=x.next;status('Записей: '+x.items.length+(x.next?' · доступна следующая страница':' · конец списка'))});
 el('pg418History').onclick=run(async()=>{show(await call('reference/revisions',{kind:el('pg418Kind').value,key:el('pg418Key').value.trim(),after:Number(el('pg418RevisionAfter').value||0),limit:100}));status('История ревизий по явному ключу')});
 el('pg418Reset').onclick=()=>{el('pg418Publication').value='';el('pg418After').value='';status('Следующий поиск — текущая публикация')};
}
