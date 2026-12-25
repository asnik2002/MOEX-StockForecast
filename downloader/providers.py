"""HTTPS adapters, based on existing 040.4.75 API contracts. No credentials in DB/logs."""
import datetime as dt, json, hashlib, math, re, ssl, socket, threading, time
from urllib.request import Request, build_opener, HTTPRedirectHandler, HTTPSHandler
from urllib.parse import urlencode,quote,urlsplit
from urllib.error import HTTPError,URLError
from email.utils import parsedate_to_datetime
D=86400000; H=3600000
MOEX={'1':'M1','10':'M10','60':'H1','24':'D1','7':'W1','31':'MN1','4':'ISS-4'}
ALOR={'15':'S15','60':'M1','300':'M5','600':'M10','900':'M15','1800':'M30','3600':'H1','7200':'H2','14400':'H4','D':'D1','W':'W1','M':'MN1','Y':'Y1'}
FINAM={'M1':('M1',1,7),'M5':('M5',3,30),'M15':('M15',7,30),'M30':('M30',14,30),'H1':('H1',21,30),'H2':('H2',30,30),'H4':('H4',30,30),'H8':('H8',30,30),'D':('D1',90,365),'W':('W1',120,1825),'MN':('MN1',365,1825),'QR':('Q1',365,1825)}
TB={'5_SEC':('S5',H//2),'10_SEC':('S10',H//2),'30_SEC':('S30',H//2),'1_MIN':('M1',H*6),'2_MIN':('M2',H*12),'3_MIN':('M3',H*12),'5_MIN':('M5',D),'10_MIN':('M10',D),'15_MIN':('M15',D),'30_MIN':('M30',D),'HOUR':('H1',7*D),'2_HOUR':('H2',14*D),'4_HOUR':('H4',28*D),'DAY':('D1',90*D),'WEEK':('W1',365*D),'MONTH':('MN1',365*D)}
BASE={'moex':'https://iss.moex.com/iss/','alor':'https://api.alor.ru/md/v2/','finam':'https://api.finam.ru/v1/','tbank':'https://invest-public-api.tbank.ru/rest/tinkoff.public.invest.api.contract.v1.'}
FLOOR=int(dt.datetime(1990,1,1,tzinfo=dt.timezone.utc).timestamp()*1000)
def ms(x,local=False):
    if type(x) in (int,float):
        if not math.isfinite(x) or x<0:raise ValueError('invalid timestamp')
        return int(x*1000 if x<1e11 else x)
    v=dt.datetime.fromisoformat(str(x).replace('Z','+00:00'))
    if v.tzinfo is None:v=v.replace(tzinfo=dt.timezone(dt.timedelta(hours=3) if local else dt.timedelta()))
    return int(v.timestamp()*1000)
def iso(x):return dt.datetime.fromtimestamp(x/1000,dt.timezone.utc).isoformat().replace('+00:00','Z')
def moscow(x):return dt.datetime.fromtimestamp(x/1000,dt.timezone(dt.timedelta(hours=3))).strftime('%Y-%m-%d %H:%M:%S')
def epoch():return int(time.time()*1000)
def safe(x):
    v=str(x or 'ANY')
    if not re.fullmatch(r'[-A-Za-z0-9._:@/=+]{1,160}',v):raise ValueError('unsupported instrument identifier')
    return v
def q(x):return quote(str(x),safe='')
def num(x):
    if isinstance(x,dict):
        if 'value' in x:return num(x['value'])
        if not ('units' in x or 'nano' in x):raise ValueError('unknown decimal format')
        u=num(x.get('units',0));n=num(x.get('nano',0))
        if u is None or n is None or int(u)!=u or int(n)!=n or abs(n)>=1e9:raise ValueError('invalid quotation')
        x=u+n/1e9
    if x is None:return None
    if isinstance(x,bool):raise ValueError('boolean price')
    n=float(x)
    if not math.isfinite(n) or abs(n)>1e30:raise ValueError('invalid number')
    return n
def lower(x):return {str(k).lower():v for k,v in x.items()}
def bar(raw,local):
    r=lower(raw);t=ms(next(r[k] for k in ('begin','time','timestamp','date') if k in r),local)
    o,h,l,c=(num(r[k]) for k in ('open','high','low','close'));v=num(r.get('volume'))
    if t<0 or t>epoch()+3*D or None in (o,h,l,c) or l>min(o,c) or h<max(o,c) or l>h or (v is not None and v<0):raise ValueError('invalid OHLCV')
    return dict(t=t,o=o,h=h,l=l,c=c,v=v,final=r.get('iscomplete') if type(r.get('iscomplete')) is bool else None)
def normalize(raw,lo,hi,local=False):
    if not isinstance(raw,list) or len(raw)>20000:raise ProviderError('invalid or oversized candle response')
    out={};reject=0
    for r in raw:
        try:
            x=bar(r,local)
            if not lo<=x['t']<=hi:
                # provider may return one boundary candle; never claim coverage for malformed rows
                continue
            if x['t'] in out and out[x['t']]!=x:raise ValueError('conflicting duplicate')
            out[x['t']]=x
        except (ValueError,KeyError,TypeError,StopIteration,OverflowError,AttributeError):reject+=1
    if reject:raise ProviderError('malformed or conflicting candles: '+str(reject))
    return sorted(out.values(),key=lambda x:x['t'])
def block(d,k):
    z=d.get(k); 
    if not isinstance(z,dict) or not isinstance(z.get('columns'),list) or not isinstance(z.get('data'),list):raise ProviderError('missing ISS block '+k)
    if len(z['data'])>50000:raise ProviderError('oversized ISS page')
    if any(not isinstance(x,list) or len(x)!=len(z['columns']) for x in z['data']):raise ProviderError('invalid ISS rows')
    return [lower(dict(zip(z['columns'],x))) for x in z['data']]
class ProviderError(Exception):
    def __init__(self,message,status=0,retry=0):super().__init__(message);self.status=status;self.retry=retry
def retry_seconds(value,now=None):
    if not value:return 0
    try:return max(0,int(value))
    except (ValueError,TypeError):
        try:return max(0,int(parsedate_to_datetime(value).timestamp()-(time.time() if now is None else now)+1))
        except (ValueError,TypeError,OverflowError,AttributeError):return 60

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*a,**kw):return None
class Transport:
    def __init__(self,provider,token='',timeout=20):
        self.provider=provider;self.token=token;self.timeout=timeout;self.floor=1.0 if provider=='alor' else .5;self.delay=self.floor;self.next=0.;self.cool_until=0.;self.count=0
        self.opener=build_opener(NoRedirect(),HTTPSHandler(context=ssl.create_default_context()))
    def call(self,path,params=None,body=None,auth=True):
        u=BASE[self.provider]+path+('?' + urlencode(params) if params else '')
        if urlsplit(u).hostname!=urlsplit(BASE[self.provider]).hostname:raise ProviderError('host rejected')
        if self.cool_until>time.monotonic():raise ProviderError('provider cooldown',429,math.ceil(self.cool_until-time.monotonic()))
        if self.next>time.monotonic():time.sleep(self.next-time.monotonic())
        headers={'Accept':'application/json','User-Agent':'MOEXStockForecast-040476'}
        if body is not None:headers['Content-Type']='application/json'
        if auth and self.token:headers['Authorization']='Bearer '+self.token
        self.count+=1
        try:
            with self.opener.open(Request(u,data=json.dumps(body).encode() if body is not None else None,headers=headers),timeout=self.timeout) as r:
                raw=r.read(32*1024*1024+1)
                if len(raw)>32*1024*1024:raise ProviderError('response limit')
                data=json.loads(raw)
            if isinstance(data,dict) and (data.get('s')=='error' or data.get('error') or (str(data.get('code','')).isdigit() and int(data['code'])>=400)):raise ProviderError('provider rejected request')
            self.delay=max(self.floor,self.delay*.99);return data
        except HTTPError as e:
            retry=retry_seconds(e.headers.get('Retry-After'))
            if e.code in (429,503):
                self.delay=min(60,max(2,self.delay*2))
                retry=max(retry,60 if e.code==429 else 15)
                self.cool_until=max(self.cool_until,time.monotonic()+retry)
            raise ProviderError('HTTP '+str(e.code),e.code,retry) from None
        except URLError as e:
            why=e.reason
            label='TLS certificate/handshake' if isinstance(why,ssl.SSLError) else 'DNS' if isinstance(why,socket.gaierror) else 'network/proxy/timeout'
            raise ProviderError(label) from None
        except (TimeoutError,ssl.SSLError,socket.error):raise ProviderError('network/TLS/timeout') from None
        except (json.JSONDecodeError,UnicodeError):raise ProviderError('invalid JSON response') from None
        finally:self.next=time.monotonic()+self.delay
def item(ticker,symbol,board,market,engine='none',first1=None,firstD=None):
    if not ticker or not symbol:raise ValueError('missing instrument identifier')
    return dict(ticker=safe(ticker).upper(),symbol=safe(symbol),board=safe(board),market=safe(market),engine=safe(engine),first1=first1,firstD=firstD)
def optional_ms(x):
    try:return ms(x) if x else None
    except (ValueError,TypeError,OverflowError):return None
def meta(provider,x,f):
    sig=hashlib.sha256(json.dumps(['background476-v1',provider],separators=(',',':')).encode()).hexdigest()
    return dict(id=provider,market=x['market'],engine=x['engine'],board=x['board'],ticker=x['ticker'],symbol=x['symbol'],tf=f['tf'],native=f['native'],sig=sig)
def series(m):return '|'.join(m[k] for k in ('id','market','engine','board','ticker','symbol','tf','native','sig'))
def frame(tf,native,span,lo,hi,evidence):
    return dict(tf=tf,native=str(native),span=int(span),lo=int(lo),hi=int(hi),evidence=evidence)
def priority(f):
    return 0 if f['tf']=='D1' else 1 if f['tf'] in ('W1','MN1','Q1','Y1') else 2 if f['tf'].startswith('H') else 3 if f['tf'].startswith('M') else 4
class Adapter:
    def __init__(self,provider,secret='',transport=None):
        self.id=provider;self.net=transport or Transport(provider,secret if provider!='finam' else '');self.secret=secret;self.jwt_time=0
    def call(self,path,params=None,body=None):
        if self.id=='finam' and (not self.net.token or time.monotonic()-self.jwt_time>600):
            a=self.net.call('sessions',body={'secret':self.secret},auth=False);self.net.token=a.get('token') or a.get('access_token') or a.get('jwt') or ''
            if not self.net.token:raise ProviderError('Finam authentication did not return token',401)
            self.jwt_time=time.monotonic()
        try:return self.net.call(path,params,body)
        except ProviderError as e:
            if self.id=='finam' and e.status==401:self.net.token=''
            raise
    def plan(self):
        if self.id=='moex':
            d=self.call('index.json',{'iss.meta':'off','iss.only':'engines,markets'})
            engines={str(x['id']):x['name'] for x in block(d,'engines')}
            plan=sorted({(safe(engines.get(str(x['trade_engine_id'])) or x.get('trade_engine_name')),safe(x.get('market_name') or x.get('name'))) for x in block(d,'markets')})
            if not plan:raise ProviderError('empty ISS market directory')
            return [list(x) for x in plan]
        return ['MOEX','SPBX'] if self.id=='alor' else ['Shares','Bonds','Etfs','Futures','Currencies','Options'] if self.id=='tbank' else ['assets']
    def catalog(self,p):
        i=self.id;g=p.get('group',0);offset=p.get('offset',0);plan=p.get('plan')
        if i=='moex':
            if plan is None:plan=self.plan()
            if g>=len(plan):return [],None,0
            e,m=plan[g]
            hist=p.get('historic',False)
            if hist:
                d=self.call(f'history/engines/{q(e)}/markets/{q(m)}/listing.json',{'iss.meta':'off','start':offset})
                rows=block(d,'listing' if 'listing' in d else 'securities')
            else:
                d=self.call(f'engines/{q(e)}/markets/{q(m)}/securities.json',{'iss.meta':'off','iss.only':'securities','securities.columns':'SECID,BOARDID','start':offset})
                rows=block(d,'securities')
            fn=lambda x:item(x['secid'],x['secid'],x.get('boardid'),m,e)
            nxt=dict(group=g,offset=offset+len(rows),plan=plan) if rows else dict(group=g+1,offset=0,plan=plan)
        elif i=='alor':
            plan=['MOEX','SPBX']
            if g>=len(plan):return [],None,0
            e=plan[g];d=self.call('Securities',dict(limit=100,offset=offset,exchange=e,format='Simple'));rows=d if isinstance(d,list) else d.get('securities')
            fn=lambda x:item(x['symbol'],x['symbol'],x.get('primary_board') or x.get('primaryBoard') or x.get('instrumentGroup'),e)
            if not isinstance(rows,list):raise ProviderError('invalid Alor catalog page')
            nxt=dict(group=g,offset=offset+len(rows)) if len(rows)>=100 else dict(group=g+1,offset=0)
        elif i=='tbank':
            plan=['Shares','Bonds','Etfs','Futures','Currencies','Options']
            if g>=len(plan):return [],None,0
            e=plan[g];d=self.call('InstrumentsService/'+e,body={'instrumentStatus':'INSTRUMENT_STATUS_ALL'});rows=d.get('instruments')
            fn=lambda x:item(x['ticker'],x.get('uid') or x['figi'],x.get('classCode'),e,first1=optional_ms(x.get('first1minCandleDate')),firstD=optional_ms(x.get('first1dayCandleDate')))
            nxt=dict(group=g+1,offset=0)
        else:
            d=self.call('assets/all',{'only_active':'false','only_disabled':'false',**({'cursor':offset} if offset else {})});rows=d.get('assets')
            def fn(x):
                sym=x.get('symbol') or x['ticker'];mic=x.get('mic') or (sym.split('@')[1] if '@' in sym else 'MISX')
                return item(x.get('ticker') or sym.split('@')[0],sym if '@' in sym else sym+'@'+mic,mic,'assets')
            cursor=d.get('next_cursor') or d.get('nextCursor')
            if cursor:cursor=safe(cursor)
            nxt=dict(group=0,offset=cursor) if cursor and str(cursor)!='0' else None
        if not isinstance(rows,list) or len(rows)>50000:raise ProviderError('invalid catalog page')
        if nxt and p.get('single'):
            if nxt.get('group')!=g:nxt=None
            else:nxt={**nxt,'single':True,**({'plan':plan,'historic':p.get('historic',False)} if i=='moex' else {})}
        items=[];bad=0
        for x in rows:
            try:items.append(fn(x))
            except (ValueError,KeyError,TypeError,AttributeError):bad+=1
        return items,nxt,bad
    def path(self,x,end):
        return 'engines/'+q(x['engine'])+'/markets/'+q(x['market'])+('' if x['board']=='ANY' else '/boards/'+q(x['board']))+'/securities/'+q(x['symbol'])+'/'+end+'.json'
    def frames(self,x,lo,hi,earliest=None,exhaustive=False):
        i=self.id;f=[]
        def add(tf,native,span,a,b,ev):
            a=max(lo,a,0);b=min(hi,b)
            if a<=b:f.append(frame(tf,native,span,a,b,ev))
        if i=='moex':
            for r in block(self.call(self.path(x,'candleborders'),{'iss.meta':'off','iss.only':'borders'}),'borders'):
                v=str(r['interval'])
                if re.fullmatch('[1-9][0-9]{0,3}',v):
                    add(MOEX.get(v,'ISS-'+v),v,D*(7 if v=='1' else 35 if v=='10' else 90 if v=='60' else 366),ms(r['begin'],True),ms(r['end'],True),'ISS candleborders')
        elif i=='alor':
            for native,tf in ALOR.items():
                a=lo
                span=min(730*D,max(2*H,int(native)*1000*1000)) if native.isdigit() else 730*D
                add(tf,native,span,a,hi,'independent requested search range')
        elif i=='finam':
            for native,(tf,span,days) in FINAM.items():add(tf,native,span*D,max(lo,epoch()-D*days),hi,'configured Finam depth; not guaranteed')
        else:
            for native,(tf,span) in TB.items():
                a=x.get('firstD') if native=='DAY' else x.get('first1') if native=='1_MIN' else None
                # Minute boundary is not proof for seconds; explicit scan can override inferred boundary.
                add(tf,'CANDLE_INTERVAL_'+native,span,lo if exhaustive or not a else a,hi,'instrument metadata for exact interval' if a and not exhaustive else 'requested search range')
        return sorted(f,key=priority)
    def page(self,x,f,lo,hi,offset=0):
        i=self.id;native=f['native'];self.next_hint=None
        if i=='moex':
            d=self.call(self.path(x,'candles'),{'iss.meta':'off','iss.only':'candles','interval':native,'from':moscow(lo),'till':moscow(hi),'start':offset});raw=block(d,'candles');return normalize(raw,lo,hi,True),len(raw),bool(raw),False
        if i=='alor':
            p={'symbol':x['symbol'],'exchange':x['market'],'tf':native,'from':lo//1000,'to':hi//1000,'untraded':'false','splitAdjust':'false','format':'Simple','jsonResponse':'true'}
            if x['board']!='ANY':p['instrumentGroup']=x['board']
            d=self.call('history',p)
            if isinstance(d,dict) and d.get('s')=='no_data':
                n=optional_ms(d.get('next'));self.next_hint=n if n and n>hi else None
                return [],0,False,False
            raw=d if isinstance(d,list) else d.get('history')
            # split suspiciously full windows rather than asserting complete
            if raw==[] and isinstance(d,dict):
                n=optional_ms(d.get('next'));self.next_hint=n if n and n>hi else None
            return normalize(raw,lo,hi),len(raw),False,len(raw)>=1000
        if i=='finam':
            d=self.call('instruments/'+q(x['symbol'])+'/bars',{'timeframe':'TIME_FRAME_'+native,'interval.start_time':iso(lo),'interval.end_time':iso(hi+1)})
            raw=d.get('bars') if d.get('bars') is not None else (d.get('data') or {}).get('bars')
            if not isinstance(raw,list):raise ProviderError('invalid Finam candles')
            return normalize(raw,lo,hi),len(raw),False,len(raw)>=500
        d=self.call('MarketDataService/GetCandles',body={'instrumentId':x['symbol'],'interval':native,'from':iso(lo),'to':iso(hi),'limit':1000,'candleSourceType':'CANDLE_SOURCE_EXCHANGE'})
        raw=d.get('candles');return normalize(raw,lo,hi),len(raw),False,len(raw)>=1000
