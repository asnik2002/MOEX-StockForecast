from datetime import timezone
from history_compare441 import MAX_SPAN,compare,criteria
from model import need,row,digest
from repository439 import BrokerBondBatchRepository

class ArchiveDailyComparisonRepository(BrokerBondBatchRepository):
    def health(self):
        return {**super().health(),'archiveDailyComparison':True}

    def archive_daily_comparison(self,x):
        return self._archive_daily_comparison(x)

    def _archive_daily_comparison(self,x,*,review_calendar=None):
        a,b,_=criteria(x)
        lo,hi=x['from'],x['to']
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            if x['originId'] is None:
                p,t=c.execute('SELECT coalesce(max(id),0), statement_timestamp() FROM moex417.publication').fetchone()
            else:
                origin=c.execute('SELECT publication,captured_at FROM moex419.origin WHERE id=%s',(x['originId'],)).fetchone()
                need(origin,'captured origin not found');p,t=origin
            def window(key,meta):
                found=c.execute('''SELECT DISTINCT ON(r.market_day) r.market_day::text,r.payload,r.row_hash,b.publication,b.known_at
                    FROM moex416.revision r JOIN moex416.batch b ON b.id=r.batch_id AND b.series_key=r.series_key
                    WHERE r.series_key=%s AND r.market_day BETWEEN %s AND %s AND b.known_at<=%s AND b.publication<=%s AND r.retrieved_at<=%s
                    ORDER BY r.market_day,r.retrieved_at DESC,r.batch_id DESC LIMIT %s''',(key,lo,hi,t,p,t,MAX_SPAN+1)).fetchall()
                present=c.execute('SELECT 1 FROM moex416.batch WHERE series_key=%s AND known_at<=%s AND publication<=%s LIMIT 1',(key,t,p)).fetchone()
                need(present,'selected series did not exist at this snapshot')
                need(len(found)<=MAX_SPAN,'archive compare row limit')
                out=[]
                for market_day,raw,h,published,at in found:
                    normalized=row(raw,meta)
                    need(normalized['date']==market_day and digest(normalized)==h,'archive candle failed integrity check')
                    out.append({**normalized,'publication':published,'knownAt':at.astimezone(timezone.utc).isoformat()})
                return out
            left=window(x['keyA'],a);right=window(x['keyB'],b)
            cal=review_calendar(c,a,lo,hi,p,t) if review_calendar else None
        result=compare(x,left,right,{'id':x['originId'],'cutoff':t.astimezone(timezone.utc).isoformat(),'publication':p})
        return (result,cal) if review_calendar else result
