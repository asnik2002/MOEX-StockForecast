from datetime import timezone
from calendar_compare442 import ZONES,annotate,boundary
from history_compare441 import MAX_SPAN
from model import digest,need
from repository441 import ArchiveDailyComparisonRepository

class CalendarArchiveRepository(ArchiveDailyComparisonRepository):
    def health(self):
        return {**super().health(),'archiveCalendarComparison':True}

    def archive_calendar_comparison(self,x):
        need(isinstance(x,dict) and x.get('calendarZone') in ZONES,'choose an archived calendar zone')
        zone=x['calendarZone']
        req={k:v for k,v in x.items() if k!='calendarZone'}
        def calendar(c,m,lo,hi,p,t):
            scope='|'.join((m['group'],m['board'],zone))
            # Session records can include preceding civil dates (overnight/holiday attribution).
            start,end=boundary(lo,-8),boundary(hi,8)
            q=c.execute("""SELECT DISTINCT ON(logical_key) logical_key,id,publication,observed_at,payload_text,digest,evidence_id
                FROM moex421.record WHERE kind='calendar' AND scope=%s AND logical_key BETWEEN %s AND %s
                AND publication<=%s AND observed_at<=%s ORDER BY logical_key,publication DESC,id DESC LIMIT %s""",
                (scope,start,end,p,t,MAX_SPAN+17)).fetchall()
            need(len(q)<=MAX_SPAN+16,'calendar result exceeded requested range')
            out=[]
            for k,rid,n,at,raw,h,eid in q:
                v=self.decode((raw,h))
                need(v['date']==k and v['market']==m['group'] and v['board']==m['board'] and v['zone']==zone
                     and v['evidenceId']==eid and digest(['calendar',scope,k,v])==rid,'calendar record identity mismatch')
                out.append({**v,'id':rid,'publication':n,'knownAt':at.astimezone(timezone.utc).isoformat()})
            return out
        report,cal=self._archive_daily_comparison(req,review_calendar=calendar)
        return annotate(report,cal,zone)
