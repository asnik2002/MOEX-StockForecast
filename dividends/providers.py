"""Source observations, not inferred payment or entitlement. Dates remain semantically distinct."""
import datetime as dt
from decimal import Decimal, InvalidOperation
import re
from downloader.providers import Transport, block, q, ProviderError
def date(x):
    if x is None or x=='':return None
    if not isinstance(x,str):raise ValueError('invalid date')
    if len(x)>10:dt.datetime.fromisoformat(x.replace('Z','+00:00'))
    return dt.date.fromisoformat(x[:10]).isoformat()
def amount(x):
    if isinstance(x,bool):raise ValueError('invalid amount')
    if isinstance(x,dict):
        u=Decimal(str(x.get('units',0)));n=Decimal(str(x.get('nano',0)))
        if u!=u.to_integral_value() or n!=n.to_integral_value() or abs(n)>=10**9:raise ValueError('invalid money')
        x=u+n/Decimal(10**9)
    v=Decimal(str(x))
    if not v.is_finite() or v<0 or v>10**15:raise ValueError('invalid amount')
    return format(v.normalize(),'f')
def identifier(x):
    if not isinstance(x,str) or not re.fullmatch(r'[A-Za-z0-9._:-]{1,100}',x):raise ValueError('invalid symbol')
    return x
def currency(x):
    v=str(x or '').upper()
    if not re.fullmatch(r'[A-Z]{3}',v):raise ValueError('invalid currency')
    return {'SUR':'RUB','RUR':'RUB'}.get(v,v)
def observation(provider,symbol,raw):
    if provider=='moex':
        r={k.lower():v for k,v in raw.items()}
        if r.get('secid') and r['secid']!=symbol:raise ValueError('symbol mismatch')
        rec=date(r['registryclosedate']);val=amount(r['value']);cur=currency(r['currencyid'])
        if not rec:raise ValueError('missing record date')
        return dict(record=rec,payment=None,lastBuy=None,declared=None,amount=val,currency=cur,status='observed',source='MOEX ISS')
    m=raw['dividendNet'];rec=date(raw.get('recordDate'));pay=date(raw.get('paymentDate'));decl=date(raw.get('declaredDate'));last=date(raw.get('lastBuyDate'))
    if not any((rec,pay,decl,last)):raise ValueError('missing event date')
    typ=str(raw.get('dividendType') or '')
    return dict(record=rec,payment=pay,lastBuy=last,declared=decl,amount=amount(m),currency=currency(m.get('currency')),status='cancelled' if typ.lower()=='cancelled' else 'observed',source='T-Invest',dividendType=typ[:80])
class Adapter:
    def __init__(self,provider,token=''):
        self.provider=provider;self.t=Transport(provider,token,timeout=60);self.t.floor=self.t.delay=2
    def catalogue(self,start):
        if self.provider=='moex':
            raw=self.t.call('engines/stock/markets/shares/securities.json',{'iss.only':'securities','securities.columns':'SECID,SHORTNAME,ISIN','start':start})
            rows=block(raw,'securities')
            return [(identifier(x['secid']),str(x.get('shortname') or x['secid'])[:250],x.get('isin'),x['secid']) for x in rows],start+len(rows) if rows else None
        raw=self.t.call('InstrumentsService/Shares',body={'instrumentStatus':'INSTRUMENT_STATUS_ALL'})
        rows=raw['instruments']
        if not isinstance(rows,list) or len(rows)>50000:raise ValueError('invalid catalogue')
        return [(identifier(x['uid']),str(x.get('ticker',''))+' · '+str(x.get('name',''))[:200],x.get('isin'),x['uid']) for x in rows],None
    def events(self,symbol,ref,cursor):
        if self.provider=='moex':
            raw=self.t.call('securities/'+q(ref)+'/dividends.json',{'iss.only':'dividends','start':cursor})
            rows=block(raw,'dividends')
            return [observation('moex',symbol,x) for x in rows],None
        year=cursor or 1990
        end=dt.datetime.now(dt.timezone.utc).year+1
        raw=self.t.call('InstrumentsService/GetDividends',body={'instrumentId':ref,'from':f'{year}-01-01T00:00:00Z','to':f'{year}-12-31T23:59:59Z'})
        rows=raw['dividends']
        if not isinstance(rows,list) or len(rows)>50000:raise ValueError('invalid dividends')
        return [observation('tbank',symbol,x) for x in rows],year+1 if year<end else None
