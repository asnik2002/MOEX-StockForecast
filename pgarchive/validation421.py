"""Structural checks for append-only calendar and reviewed same-day order."""
import re
from datetime import datetime,timedelta,timezone
from model import need,day
from reference418 import isin_check
from review420 import sha
def code(x):return isinstance(x,str) and re.fullmatch(r'[A-Za-z0-9_.:-]{1,80}',x)
def stamp(x):
    need(isinstance(x,str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?(?:Z|[+-]\d{2}:\d{2})',x),'explicit offset required')
    t=datetime.fromisoformat(x.replace('Z','+00:00'));return t.astimezone(timezone.utc)
def session(x):
    d=day(x['date']);m=x['market'];b=x['board'];z=x['zone'];s=x['status'];e=x['evidenceId'];src=x['source']
    need(code(m) and code(b) and z in ('Europe/Moscow','UTC') and s in ('trading','closed','halted') and sha(e) and code(src),'invalid calendar metadata')
    ii=x['intervals'];need(isinstance(ii,list) and len(ii)<=24,'invalid interval count')
    out=dict(date=d,market=m,board=b,zone=z,status=s,evidenceId=e,source=src,intervals=[])
    if s!='trading':need(not ii and not x.get('settlementDate'),'closed session cannot trade');return out
    st=day(x['settlementDate']);need(st>=d and ii,'settlement or intervals missing');out['settlementDate']=st
    prev=None;offset=timedelta(hours=3 if z=='Europe/Moscow' else 0);base=datetime.fromisoformat(d).date()
    for i in ii:
        a,b=stamp(i['open']),stamp(i['close']);need(a<b and b-a<=timedelta(days=1) and (prev is None or a>=prev),'overlap/invalid session time')
        need((a+offset).date()>=base-timedelta(days=1) and (b+offset-timedelta(microseconds=1)).date()<=base+timedelta(days=1),'session outside date bound')
        out['intervals'].append({'open':a.isoformat(timespec='milliseconds'),'close':b.isoformat(timespec='milliseconds')});prev=b
    return out
def order(x):
    need(isin_check(x['isin']) and sha(x['evidenceId']) and x['status'] in ('confirmed','cancelled') and x.get('distinct') is True,'order metadata required')
    d=day(x['date']);m=x['members'];need(isinstance(m,list) and 2<=len(m)<=20 and all(isinstance(a,dict) and set(a)=={'key','publication'} and sha(a['key']) and type(a['publication']) is int and a['publication']>0 for a in m) and len({a['key'] for a in m})==len(m),'exact distinct revisions required')
    return dict(isin=x['isin'],date=d,evidenceId=x['evidenceId'],status=x['status'],distinct=True,members=m)
