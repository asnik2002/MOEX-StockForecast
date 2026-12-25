/* Display/download only. This module does not queue or fetch market data. */
const ArchiveReviewPlan443=(()=>{
 const provider={moex:'MOEX ISS',alor:'Alor',finam:'Finam',tbank:'T-Invest',custom:'Custom',file:'Файл'};
 function show(panel,p){
  panel.replaceChildren();
  const doc=panel.ownerDocument;
  const h=doc.createElement('p'),scope=doc.createElement('p');
  h.textContent='Дат для проверки: '+p.summary.uniqueDates+' · по поставщикам: '+p.summary.providerDates+' · диапазонов: '+p.summary.windows;
  scope.textContent=p.mode==='historical-reference'?'Исторический снимок. Перед дозагрузкой сравните текущий архив.':
   'Проверьте, торговался ли инструмент, и наличие данных у поставщика. Скачивание не запущено.';
  panel.append(h,scope);
  if(!p.windows.length){const q=doc.createElement('p');q.textContent='По известным завершённым сессиям дат для проверки нет. Неизвестные даты не оцениваются.';panel.append(q);return}
  const table=doc.createElement('table'),head=doc.createElement('thead'),body=doc.createElement('tbody');
  const line=(parent,tag,items)=>{const tr=doc.createElement('tr');for(const val of items){const c=doc.createElement(tag);c.textContent=val;tr.append(c)}parent.append(tr)};
  line(head,'th',['Поставщик','С','По','Дат','Основание','Проверка']);
  for(const w of p.windows.slice(0,100)){
   line(body,'td',[w.side+' · '+(provider[w.provider]||w.provider),w.from,w.to,w.dates.length,
    w.basis==='peer-candle-present'?'У второго поставщика свеча есть':'Свечи нет у обоих',w.checkMethod==='manual-file'?'Проверить исходный файл':'Проверить у поставщика']);
  }
  table.append(head,body);panel.append(table);
  if(p.windows.length>100){const q=doc.createElement('p');q.textContent='На экране первые 100 диапазонов. JSON содержит весь план.';panel.append(q)}
 }
 return {show};
})();
