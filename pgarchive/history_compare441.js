/* Local SQL archive comparison request and rendering; never fetches provider data. */
const ArchiveDailyCompare441=(()=>{
 const labels={equal:'Совпадает по доступным полям',different:'Расхождение',onlyA:'Только A',onlyB:'Только B',notComparable:'Несопоставимо'};
 const dim={currency:'валюта',board:'режим торгов',unit:'единица цены',venue:'площадка',adjustment:'корректировка'};
 const fields={open:'открытие',high:'максимум',low:'минимум',close:'закрытие',volume:'объём',value:'оборот',trades:'число сделок'};
 const explain=r=>{
  let s=labels[r.status]||'—';
  if(r.reason){
   const legacy={currencyUnknown:'валюта неизвестна',currencyMismatch:'разные валюты',boardMismatch:'разный режим торгов',dimensionUnknownOrMismatch:'разные или неизвестные параметры'};
   s+=' · '+(legacy[r.reason]||((r.reason==='unknownDimensions'?'не подтверждены параметры: ':'разные параметры: ')+(r.dimensions||[]).map(i=>dim[i]||i).join(', ')));
  }
  if(r.differences?.length)s+=' · '+r.differences.map(i=>fields[i]||i).join(', ');
  if(r.incompleteFields?.length)s+=' · нет данных: '+r.incompleteFields.map(i=>fields[i]||i).join(', ');
  return s
 };
 function request(el){
  const s=el('sf441Origin').value.trim(),p=el('sf441Percent').value.trim().replace(',','.');
  if(s&&!/^[1-9]\d{0,15}$/.test(s)||s&&!Number.isSafeInteger(Number(s)))throw Error('Введите положительный ID снимка или оставьте поле пустым');
  if(!p)throw Error('Введите процентный допуск от 0 до 100');
  const keyA=el('sf46A').value,keyB=el('sf46B').value;
  if(!keyA||!keyB||keyA===keyB)throw Error('Выберите два разных ряда');
  return {keyA,keyB,from:el('sf46From').value,to:el('sf46To').value,tolerancePct:p,originId:s?Number(s):null};
 }
 return {explain,request};
})();
