"""Explicit calendar evidence with IANA clocks. No network access or inferred holidays.

Published schedule profiles are NOT actual historical trading-session attestations.
Imported calendars are operator supplied and never independently authenticated.
"""
from datetime import date,datetime,timedelta,timezone
from zoneinfo import ZoneInfo,ZoneInfoNotFoundError
import hashlib,json,re
from chartpro.calendar import millis,EPOCH
DAY=timedelta(days=1)
MAX_DAYS=366
PROFILES={
 'NYSE-CORE-2026':('XNYS','https://www.nyse.com/trade/hours-calendars'),
 'NASDAQ-CORE-2026':('XNAS','https://www.nasdaq.com/market-activity/stock-market-holiday-schedule'),
 'JPX-CASH-2026':('XTKS','https://www.jpx.co.jp/english/corporate/about-jpx/calendar/ ; https://www.jpx.co.jp/english/equities/trading/domestic/01.html'),
 'XETRA-CORE-2026-PARTIAL':('XETR','https://www.cashmarket.deutsche-boerse.com/cash-en/Trading-calendar-and-trading-hours-22048 ; https://cashmarket.deutsche-boerse.com/resource/blob/4481276/1b643791fcb4d60bdd7f25efad3f4626/data/deutsche-boerse-trading-calendar-2026.pdf'),
 'HKEX-CONTINUOUS-2026':('XHKG','https://www.hkex.com.hk/-/media/HKEX-Market/Services/Circulars-and-Notices/Participant-and-Members-Circulars/SEHK/2025/ce_SEHK_CT_075_2025.pdf ; https://www.hkex.com.hk/services/trading-hours-and-severe-weather-arrangements/trading-hours/securities-market?sc_lang=en'),
}
CLOSED=set('2026-01-01 2026-01-19 2026-02-16 2026-04-03 2026-05-25 2026-06-19 2026-07-03 2026-09-07 2026-11-26 2026-12-25'.split())
EARLY={'2026-11-27','2026-12-24'}
JPX_CLOSED=set('2026-01-01 2026-01-02 2026-01-03 2026-01-12 2026-02-11 2026-02-23 2026-03-20 2026-04-29 2026-05-03 2026-05-04 2026-05-05 2026-05-06 2026-07-20 2026-08-11 2026-09-21 2026-09-22 2026-09-23 2026-10-12 2026-11-03 2026-11-23 2026-12-31'.split())
HKEX_CLOSED=set('2026-01-01 2026-02-17 2026-02-18 2026-02-19 2026-04-03 2026-04-06 2026-04-07 2026-05-01 2026-05-25 2026-06-19 2026-07-01 2026-10-01 2026-10-19 2026-12-25'.split())
HKEX_EARLY={'2026-02-16','2026-12-24','2026-12-31'}
XETRA_CLOSED=set('2026-01-01 2026-04-03 2026-04-06 2026-05-01 2026-12-24 2026-12-25 2026-12-31'.split())
ZONES={'XNYS':'America/New_York','XNAS':'America/New_York','XLON':'Europe/London',
       'XETR':'Europe/Berlin','XHKG':'Asia/Hong_Kong','XTKS':'Asia/Tokyo','XMOS':'Europe/Moscow'}

def iso_date(s):
    try:
        d=date.fromisoformat(s)
        if d.isoformat()!=s:raise ValueError()
        return d
    except (TypeError,ValueError):raise ValueError('Invalid calendar date') from None

def zone(name):
    if not isinstance(name,str) or not re.fullmatch(r'[A-Za-z0-9_+/-]{1,80}',name) or '..' in name:raise ValueError('Invalid IANA zone')
    try:return ZoneInfo(name)
    except (ZoneInfoNotFoundError,ValueError):raise ValueError('IANA time zone unavailable; install tzdata') from None

def local_ms(raw,z):
    if not isinstance(raw,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::00)?(?:Z|[+-]\d{2}:\d{2})',raw):raise ValueError('Session requires ISO minute with explicit offset')
    t=datetime.fromisoformat(raw.replace('Z','+00:00'))
    # Round trip rejects nonexistent local wall times and incorrect DST offsets;
    # an explicit offset disambiguates a repeated fall-back hour.
    local=t.astimezone(z)
    if local.replace(tzinfo=None)!=t.replace(tzinfo=None) or local.utcoffset()!=t.utcoffset():raise ValueError('Session offset inconsistent with IANA zone')
    return millis(raw),t.date()

def profile_document(profile,series):
    if profile not in PROFILES:raise ValueError('Unknown scheduled calendar')
    venue,source=PROFILES[profile];name=ZONES[venue];z=zone(name)
    holidays=JPX_CLOSED if venue=='XTKS' else HKEX_CLOSED if venue=='XHKG' else XETRA_CLOSED if venue=='XETR' else CLOSED
    records=[];d=date(2026,1,1)
    # 30 December has an exchange warning of potentially different hours.
    # Refuse the unknown date instead of constructing a fictitious normal session.
    end=date(2026,12,29) if venue=='XETR' else date(2026,12,31)
    while d<=end:
        key=d.isoformat();closed=d.weekday()>=5 or key in holidays
        intervals=[]
        if not closed:
            if venue=='XTKS':times=[('09:00','11:30'),('12:30','15:30')]
            elif venue=='XHKG':times=[('09:30','12:00')]+([] if key in HKEX_EARLY else [('13:00','16:00')])
            elif venue=='XETR':times=[('09:00','17:30')]
            else:times=[('09:30','13:00' if key in EARLY else '16:00')]
            intervals=[dict(open=datetime.fromisoformat(key+'T'+a).replace(tzinfo=z).isoformat(),
                            close=datetime.fromisoformat(key+'T'+b).replace(tzinfo=z).isoformat()) for a,b in times]
        records.append(dict(date=key,status='closed' if closed else 'trading',intervals=intervals))
        d+=DAY
    return dict(schema=1,series=series,venue=venue,zone=name,source=source,records=records)

def period_bounds(d,period):
    if period=='W1':
        a=d-timedelta(days=d.weekday());return a,a+timedelta(days=6)
    if period=='MN1':
        a=d.replace(day=1);end=(a.replace(day=28)+timedelta(days=4)).replace(day=1)-DAY;return a,end
    return d,d

def local_date_range(lo,hi,z):
    try:return ((EPOCH+timedelta(milliseconds=lo)).astimezone(z).date(),
                (EPOCH+timedelta(milliseconds=hi)).astimezone(z).date())
    except OverflowError:raise ValueError('Calendar range outside supported dates') from None

def select_period_days(days,record_dates,lo,hi,period):
    """Select full groups by trading date, not UTC duration; require every date."""
    touched=[d for d in days if any(a<=hi and b>lo for a,b in d['intervals'])]
    if not touched:return []
    if period=='D1':return touched
    periods={period_bounds(iso_date(d['date']),period) for d in touched}
    known=set(record_dates)
    for a,b in periods:
        if any((a+i*DAY).isoformat() not in known for i in range((b-a).days+1)):
            raise ValueError('Calendar does not cover entire trading period')
    return [d for d in days if period_bounds(iso_date(d['date']),period) in periods]

def imported_calendar(doc,series,lo,hi,period='D1',profile=None):
    if not isinstance(doc,dict) or set(doc)!={'schema','series','venue','zone','source','records'} or type(doc['schema']) is not int or doc['schema']!=1 or doc['series']!=series:
        raise ValueError('Calendar schema or series mismatch')
    venue=doc['venue'];source=doc['source'];name=doc['zone']
    if not isinstance(venue,str) or not re.fullmatch('[A-Z0-9_-]{2,32}',venue):raise ValueError('Invalid calendar venue')
    if not isinstance(source,str) or not 1<=len(source)<=500 or any(ord(c)<32 or ord(c)==127 for c in source):raise ValueError('Invalid calendar source reference')
    if venue in ZONES and name!=ZONES[venue]:raise ValueError('Calendar venue/zone mismatch')
    z=zone(name);records=doc['records']
    if not isinstance(records,list) or not 1<=len(records)<=MAX_DAYS:raise ValueError('Invalid calendar record count')
    dates=[];days=[];flat=[]
    for r in records:
        if not isinstance(r,dict) or set(r)!={'date','status','intervals'}:raise ValueError('Invalid calendar record')
        d=iso_date(r['date'])
        if dates and d!=dates[-1]+DAY:raise ValueError('Calendar days not contiguous')
        dates.append(d)
        status=r['status'];values=r['intervals']
        if not isinstance(values,list) or len(values)>12 or status not in ('trading','closed','halted') or bool(values)!=(status=='trading'):raise ValueError('Invalid calendar status')
        pairs=[]
        for interval in values:
            if not isinstance(interval,dict) or set(interval)!={'open','close'}:raise ValueError('Invalid calendar interval')
            a,ad=local_ms(interval['open'],z);b,bd=local_ms(interval['close'],z)
            # Contract permits at most one preceding local date, e.g. overnight
            # futures/FX sessions, and end on assigned date or following one.
            if a<0 or a>=b or b-a>48*3600000 or not d-DAY<=ad<=d or not ad<=bd<=d+DAY:raise ValueError('Invalid session date attribution')
            pairs.append([a,b]);flat.append([a,b])
        if pairs:days.append(dict(date=d.isoformat(),intervals=sorted(pairs)))
    if any(a['intervals'][-1][1]>b['intervals'][0][0] for a,b in zip(days,days[1:])):raise ValueError('Interleaved trading dates')
    flat.sort()
    if any(a[1]>b[0] for a,b in zip(flat,flat[1:])):raise ValueError('Overlapping calendar sessions')
    a,b=local_date_range(lo,hi,z)
    # Neighbor dates required to exclude unlisted overnight session attribution.
    # Published core-only profiles have no overnight sessions.
    pad=timedelta(0) if profile else DAY
    if dates[0]>a-pad or dates[-1]<b+pad:raise ValueError('Calendar coverage incomplete (including adjacent attribution days)')
    selected=select_period_days(days,[d.isoformat() for d in dates],lo,hi,period)
    sessions=sorted(pair for d in selected for pair in d['intervals'] if pair[0]<=hi and pair[1]>lo)
    fingerprint=hashlib.sha256(json.dumps(doc,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()
    mode='published-schedule' if profile else 'operator-calendar'
    proof=dict(mode=mode,venue=venue,zone=name,source=source,profile=profile,fingerprint=fingerprint,sessionDays=selected,
        coverageFrom=dates[0].isoformat(),coverageTo=dates[-1].isoformat(),
        trust='published planned core session schedule; not actual session attestation' if profile else 'operator-supplied calendar; not independently authenticated')
    return sessions,proof
