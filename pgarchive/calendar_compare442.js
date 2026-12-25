/* UI captions for SQL-only calendar diagnostics; no assumptions about instrument trading. */
const ArchiveCalendarCompare442=(()=>{
 const label={
  potentialGapBoth:'Завершённая сессия · нет свечей A и B',
  potentialGapA:'Завершённая сессия · нет свечи A',
  potentialGapB:'Завершённая сессия · нет свечи B',
  presentBoth:'Завершённая сессия · свечи A и B',
  nonTrading:'По календарю торгов не было',
  dataOnNonTrading:'Свечи на дате без торгов · проверьте',
  calendarUnknown:'Нет записи календаря',
  calendarConflict:'Сессии календаря пересекаются',
  sessionUnclosed:'Сессия ещё не завершена к снимку',
  future:'Дата после снимка'
 };
 function describe(r){
  const prefix=label[r.coverageStatus]||'';
  return [prefix,r.status!=='noCandles'?ArchiveDailyCompare441.explain(r):''].filter(Boolean).join(' · ');
 }
 function summary(c){
  return ' · по календарю: без свечей у обоих '+c.potentialGapBoth+
   ', только у A нет '+c.potentialGapA+', только у B нет '+c.potentialGapB+
   ', нет торгов '+c.nonTrading+', статус неизвестен '+c.calendarUnknown+
   ', конфликт календаря '+c.calendarConflict+', свечи вне торгов '+c.dataOnNonTrading+
   ', незавершённых '+c.sessionUnclosed+', будущих '+c.future;
 }
 return {describe,summary};
})();
