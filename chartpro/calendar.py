"""Use already reviewed calendar revisions, never infer exchange holidays.

The existing moex421 Europe/Moscow calendar contract is fixed UTC+3 and permits
attribution to seven preceding civil dates. Restrict it to the modern offset.
No new external calendar data is claimed or silently fetched.
"""
from datetime import datetime,timedelta,timezone
import hashlib,json,re
EPOCH=datetime(1970,1,1,tzinfo=timezone.utc)
MOSCOW=timezone(timedelta(hours=3))

def bounds(lo,hi):
    try:
        a=(EPOCH+timedelta(milliseconds=lo)).astimezone(MOSCOW).date()
        b=(EPOCH+timedelta(milliseconds=hi)).astimezone(MOSCOW).date()
        if a.isoformat()<'2014-10-27':raise ValueError('Archived Moscow calendar only supports current UTC+3 regime')
        return a-timedelta(days=1),b+timedelta(days=7)
    except OverflowError as e:raise ValueError('Calendar dates outside supported range') from e

def millis(value):
    t=datetime.fromisoformat(value.replace('Z','+00:00'))
    if t.utcoffset() is None:raise ValueError('Calendar requires explicit offset')
    delta=t.astimezone(timezone.utc)-EPOCH
    if delta.microseconds or delta.seconds%60:raise ValueError('Calendar sessions must align to whole minutes')
    return delta.days*86400000+delta.seconds*1000

def sessions_from_records(records,market,board,lo,hi):
    start,end=bounds(lo,hi)
    expected=[(start+timedelta(days=i)).isoformat() for i in range((end-start).days+1)]
    dates=[r.get('date') for r in records]
    if dates!=expected:raise ValueError('Reviewed calendar coverage incomplete (including adjacent attribution days)')
    intervals=[];proof=[];days=[];all_intervals=[]
    for r in records:
        if (r.get('market'),r.get('board'),r.get('zone'))!=(market,board,'Europe/Moscow'):raise ValueError('Calendar scope mismatch')
        if not all(isinstance(r.get(k),str) and re.fullmatch('[a-f0-9]{64}',r[k]) for k in ('id','evidenceId')):raise ValueError('Invalid calendar evidence')
        status=r.get('status');values=r.get('intervals')
        if not isinstance(values,list) or status not in ('trading','closed','halted') or bool(values)!=(status=='trading'):raise ValueError('Invalid calendar status')
        day_intervals=[]
        for interval in values:
            a,b=millis(interval['open']),millis(interval['close'])
            if a>=b:raise ValueError('Invalid calendar interval')
            # Preserve full boundaries for bucket alignment, not clipped request edges.
            day_intervals.append([a,b]);all_intervals.append([a,b])
            if a<=hi and b>lo:intervals.append([a,b])
        if any(a<=hi and b>lo for a,b in day_intervals):
            days.append({'date':r['date'],'intervals':sorted(day_intervals)})
        proof.append({'date':r['date'],'id':r['id'],'evidenceId':r['evidenceId'],'publication':r['publication']})
    intervals.sort();all_intervals.sort()
    if any(a[1]>b[0] for a,b in zip(all_intervals,all_intervals[1:])):raise ValueError('Overlapping calendar sessions')
    if not intervals:raise ValueError('No reviewed trading sessions in requested range')
    fingerprint=hashlib.sha256(json.dumps(proof,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return intervals,{'mode':'reviewed-archive','market':market,'board':board,'zone':'Europe/Moscow','fingerprint':fingerprint,'records':proof,'sessionDays':days,'trust':'operator-reviewed evidence; not independently authenticated'}
