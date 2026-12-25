"""Calendar-backed diagnostic coverage for the archive, never writes or fetches."""
from datetime import date,datetime,timedelta,timezone
from model import need

ZONES=('Europe/Moscow','UTC')
STATUSES=('potentialGapBoth','potentialGapA','potentialGapB','presentBoth','nonTrading','dataOnNonTrading',
          'calendarUnknown','calendarConflict','sessionUnclosed','future')
CAL=('trading','closed','halted')
def boundary(d,n):
    return date.fromordinal(max(1,min(date.max.toordinal(),date.fromisoformat(d).toordinal()+n))).isoformat()

def timestamp(s):
    t=datetime.fromisoformat(s.replace('Z','+00:00'))
    need(t.tzinfo is not None,'calendar timestamp must include a zone')
    return t.astimezone(timezone.utc)

def annotate(report,calendar,zone):
    need(zone in ZONES,'calendar zone must be Europe/Moscow or UTC')
    cutoff=timestamp(report['origin']['cutoff'])
    # The archived session validator treats Moscow as fixed UTC+3. Mirror that contract.
    civil=(cutoff+timedelta(hours=3 if zone=='Europe/Moscow' else 0)).date()
    days={r['date']:r for r in report['rows']}
    cal={r['date']:r for r in calendar}
    need(len(cal)==len(calendar),'calendar contains duplicate versions')
    intervals=[]
    for d,r in cal.items():
        need(r['status'] in CAL,'unrecognized calendar status')
        if r['status']=='trading':
            need(bool(r['intervals']),'trading calendar session without intervals')
            for i in r['intervals']:
                start,end=timestamp(i['open']),timestamp(i['close'])
                need(start<end,'invalid calendar interval')
                intervals.append((start,end,d))
    conflicts=set();furthest=None
    for i in sorted(intervals):
        if furthest and furthest[1]>i[0]:
            conflicts.update((furthest[2],i[2]))
        if furthest is None or i[1]>furthest[1]:furthest=i
    lo,hi=(date.fromisoformat(report['window'][k]) for k in ('from','to'))
    counts={k:0 for k in STATUSES};rows=[]
    for step in range((hi-lo).days+1):
        current=lo+timedelta(days=step);d=current.isoformat()
        r=days.get(d) or {'date':d,'a':None,'b':None,'status':'noCandles','reason':None,'delta':None,
                         'pct':None,'differences':[],'fields':{},'incompleteFields':[],'dimensions':[]}
        a,b=r['a'] is not None,r['b'] is not None
        c=cal.get(d)
        if current>civil:state='future'
        elif c is None:state='calendarUnknown'
        elif d in conflicts:state='calendarConflict'
        elif c['status']!='trading':state='dataOnNonTrading' if a or b else 'nonTrading'
        elif max(timestamp(i['close']) for i in c['intervals'])>cutoff:state='sessionUnclosed'
        else:state='presentBoth' if a and b else 'potentialGapB' if a else 'potentialGapA' if b else 'potentialGapBoth'
        counts[state]+=1
        proof={k:c[k] for k in ('status','id','publication','knownAt','evidenceId')} if c else None
        rows.append({**r,'coverageStatus':state,'calendar':proof})
    return {**report,'kind':'archiveCalendarComparison442','rows':rows,'coverage':{'zone':zone,'counts':counts,
        'calendarMarket':report['series']['a']['group'],'calendarBoard':report['series']['a']['board']},
        'scope':'Calendar diagnostic for every civil date; a completed board session does not prove this instrument traded. No automatic repair.'}
