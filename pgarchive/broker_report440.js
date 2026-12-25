/* Spreadsheet report only, not a trade or ledger-import format. */
const BrokerBatchReport440=(()=>{
 const reasons={
  'document-or-preview-mismatch':'Документ или расчёт не прошёл проверку',
  'duplicate-event-id':'Повтор идентификатора события',
  'duplicate-event-order':'Одинаковое время и номер события',
  'stale-ledger-head':'Журнал изменился: обновите его версию',
  'already-recorded':'Пакет уже записан',
  'ledger-replay-rejected':'SQL не подтвердил совместную выполнимость'
 };
 const own=(o,k)=>Object.hasOwn(o,k)?o[k]:null;
 const reason=k=>own(reasons,k)||'Прочая причина';
 const states={matched:'Поля совпали',rejected:'Отклонено',conflict:'Конфликт'};
 const amounts=s=>typeof s==='string'&&/^(?:0|[1-9][0-9]{0,17})\.[0-9]{8}$/.test(s)?s:'';
 const clean=s=>String(s??'').replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\ufffe\uffff]|[\ud800-\udfff]/gu,'\ufffd');
 const esc=s=>clean(s).replace(/[<>&"']/g,c=>({'<':'&lt;','>':'&gt;','&':'&amp;','"':'&quot;',"'":'&apos;'})[c]);
 const xmlHead='<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
 const sheetNS='http://schemas.openxmlformats.org/spreadsheetml/2006/main';
 const docRel='http://schemas.openxmlformats.org/officeDocument/2006/relationships';
 const pkgRel='http://schemas.openxmlformats.org/package/2006/relationships';
 const ctNS='http://schemas.openxmlformats.org/package/2006/content-types';
 function report(r){
  if(!r||r.kind!=='brokerBondBatch439'||r.posted!==false||!Array.isArray(r.rows)||r.rows.length<1||r.rows.length>30||
     !['blocked','batch-matches-input','batch-passed-ledger-preview'].includes(r.status))throw Error('Нет результатов пакетной сверки');
  const sql=r.binding==='exact-local-reviewed-documents',confirmed=sql&&r.status==='batch-passed-ledger-preview';
  const count={matched:0,rejected:0,conflict:0};
  const items=r.rows.map((x,i)=>{
   const st=own(states,x.status);
   if(!st||x.row!==i+1)throw Error('Повреждён результат пакетной сверки');
   count[x.status]++;
   const id=typeof x.tradeId==='string'&&/^[A-Za-z0-9_.:-]{1,80}$/.test(x.tradeId)?x.tradeId:'';
   const cur=typeof x.currency==='string'&&/^[A-Z]{3}$/.test(x.currency)?x.currency:'';
   return [x.row,id,cur,amounts(x.settlementAmount),st,x.reason?reason(x.reason):''];
  });
  const summary=[
   ['Показатель','Значение'],
   ['Статус пакета',r.status==='blocked'?'Черновик не сформирован':confirmed?'SQL: общий остаток проверен':'Совпали только входные поля'],
   ['Режим',sql?'PostgreSQL: локальные документы':'Автономный: только входные поля'],
   ['Проверка общего остатка',confirmed?'Пройдена':sql?'Не подтверждена':'Не выполнялась'],
   ['Строк всего',items.length],
   ['Поля совпали',count.matched],
   ['Отклонено',count.rejected],
   ['Конфликтов',count.conflict],
   ['Причина отказа пакета',r.batchError?reason(r.batchError):r.status==='blocked'?'Проверьте лист «Строки»':''],
   ['Записей в журнале','Нет'],
   ['Назначение','Диагностический отчёт. Не для импорта в журнал.'],
   ['Точность','Сумма в листе «Строки» записана текстом, чтобы Excel не округлял исходные цифры.']
  ];
  return {summary,items:[['№','ID сделки','Валюта','К расчёту (точный текст)','Проверка строки','Причина'],...items]};
 }
 function sheet(rows,width){
  const last=String.fromCharCode(64+width.length);
  const cols=width.map((w,i)=>'<col min="'+(i+1)+'" max="'+(i+1)+'" width="'+w+'" customWidth="1"/>').join('');
  const data=rows.map((values,i)=>{
   const n=i+1;
   return '<row r="'+n+'">'+values.map((v,j)=>{
    const addr=String.fromCharCode(65+j)+n;
    return typeof v==='number'?'<c r="'+addr+'" t="n"><v>'+v+'</v></c>':
     '<c r="'+addr+'" t="inlineStr"><is><t xml:space="preserve">'+esc(v)+'</t></is></c>';
   }).join('')+'</row>';
  }).join('');
  return xmlHead+'<worksheet xmlns="'+sheetNS+'"><dimension ref="A1:'+last+rows.length+'"/>'+
   '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'+
   '<cols>'+cols+'</cols><sheetData>'+data+'</sheetData><autoFilter ref="A1:'+last+rows.length+'"/></worksheet>';
 }
 const crcTable=Uint32Array.from({length:256},(_,i)=>{let c=i;for(let j=0;j<8;j++)c=c&1?(c>>>1)^0xedb88320:c>>>1;return c>>>0});
 function zip(entries){
  const enc=new TextEncoder(),buffers=[],directory=[];let offset=0,dirSize=0;
  for(const [n,t] of entries){
   const name=enc.encode(n),data=enc.encode(t);
   let crc=0xffffffff;
   for(const b of data)crc=(crc>>>8)^crcTable[(crc^b)&255];
   crc=(crc^0xffffffff)>>>0;
   const local=new Uint8Array(30+name.length),lv=new DataView(local.buffer);
   lv.setUint32(0,0x04034b50,true);lv.setUint16(4,20,true);lv.setUint16(12,33,true);
   lv.setUint32(14,crc,true);lv.setUint32(18,data.length,true);lv.setUint32(22,data.length,true);lv.setUint16(26,name.length,true);local.set(name,30);
   const dir=new Uint8Array(46+name.length),dv=new DataView(dir.buffer);
   dv.setUint32(0,0x02014b50,true);dv.setUint16(4,20,true);dv.setUint16(6,20,true);dv.setUint16(14,33,true);
   dv.setUint32(16,crc,true);dv.setUint32(20,data.length,true);dv.setUint32(24,data.length,true);dv.setUint16(28,name.length,true);dv.setUint32(42,offset,true);dir.set(name,46);
   buffers.push(local,data);directory.push(dir);offset+=local.length+data.length;dirSize+=dir.length;
  }
  const end=new Uint8Array(22),ev=new DataView(end.buffer);
  ev.setUint32(0,0x06054b50,true);ev.setUint16(8,entries.length,true);ev.setUint16(10,entries.length,true);
  ev.setUint32(12,dirSize,true);ev.setUint32(16,offset,true);
  const all=new Uint8Array(offset+dirSize+end.length);let pos=0;
  for(const b of [...buffers,...directory,end]){all.set(b,pos);pos+=b.length}
  return all;
 }
 const type='application/vnd.openxmlformats-officedocument.spreadsheetml.';
 function workbook(r){
  const {summary,items}=report(r);
  return zip([
   ['[Content_Types].xml',xmlHead+'<Types xmlns="'+ctNS+'"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'+
    '<Override PartName="/xl/workbook.xml" ContentType="'+type+'sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="'+type+'worksheet+xml"/><Override PartName="/xl/worksheets/sheet2.xml" ContentType="'+type+'worksheet+xml"/></Types>'],
   ['_rels/.rels',xmlHead+'<Relationships xmlns="'+pkgRel+'"><Relationship Id="rId1" Type="'+docRel+'/officeDocument" Target="xl/workbook.xml"/></Relationships>'],
   ['xl/workbook.xml',xmlHead+'<workbook xmlns="'+sheetNS+'" xmlns:r="'+docRel+'"><bookViews><workbookView/></bookViews><sheets><sheet name="Сводка" sheetId="1" r:id="rId1"/><sheet name="Строки" sheetId="2" r:id="rId2"/></sheets></workbook>'],
   ['xl/_rels/workbook.xml.rels',xmlHead+'<Relationships xmlns="'+pkgRel+'"><Relationship Id="rId1" Type="'+docRel+'/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="'+docRel+'/worksheet" Target="worksheets/sheet2.xml"/></Relationships>'],
   ['xl/worksheets/sheet1.xml',sheet(summary,[29,95])],
   ['xl/worksheets/sheet2.xml',sheet(items,[8,32,12,30,22,48])]
  ]);
 }
 return {report,reason,workbook};
})();
