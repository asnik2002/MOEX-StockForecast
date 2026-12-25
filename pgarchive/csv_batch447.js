const ArchiveBatch447=(()=>{
 async function prepare(files,comparison){
  if(!files.length||files.length>8)throw Error('Выберите от 1 до 8 CSV');
  if(files.some(f=>!f.size||f.size>512*1024)||files.reduce((s,f)=>s+f.size,0)>2*1024*1024)throw Error('Лимит: 512 КиБ на файл, 2 МиБ на пакет');
  const items=[];for(const f of files)items.push({comparison,base64:ArchiveCsvGap446.encode(new Uint8Array(await f.arrayBuffer()))});
  return {items};
 }
 function summary(p,files){
  if(p.kind!=='moex-d1-csv-batch-preview'||!Array.isArray(p.entries)||p.entries.length!==files.length)throw Error('Некорректный ответ проверки пакета');
  return p.entries.map((e,i)=>files[i].name+': '+(e.status==='ready'?(e.ticker||'')+' '+(e.dimensions?.board||'')+' '+(e.dimensions?.currency||'')+' · '+e.from+' — '+e.to+'; даты '+e.dates.join(', ')+'; свечей '+e.dates.length+'; без данных '+e.notInFile.length+'; SHA-256 '+e.rawSha256.slice(0,12):'отклонён: '+e.error)).join('\n');
 }
 return {prepare,summary};
})();
