"""Read-only global data clients. No trading endpoints, no credentials in queue.
Catalogs for entitlement-based providers are explicit user lists.
"""
import struct,lzma,math
import csv, datetime as dt, io, json, time, re, hashlib, zipfile, xml.etree.ElementTree as ET
from .providers import (Transport,ProviderError,BASE,D,H,epoch,iso,ms,frame,item,q,normalize,num,safe,priority)
from .global_ids import CRYPTO,EQUITY,OBS,GLOBAL
from urllib.request import Request
from urllib.parse import urlencode,urlsplit
from urllib.error import HTTPError,URLError
from .providers import retry_seconds
URLS={
'binance':'https://api.binance.com/','bybit':'https://api.bybit.com/','okx':'https://www.okx.com/',
'coinbase':'https://api.exchange.coinbase.com/','stooq':'https://stooq.com/',
'alphavantage':'https://www.alphavantage.co/','twelvedata':'https://api.twelvedata.com/',
'tiingo':'https://api.tiingo.com/','fmp':'https://financialmodelingprep.com/','eodhd':'https://eodhd.com/',
'fred':'https://api.stlouisfed.org/','alfred':'https://api.stlouisfed.org/',
'ecb':'https://data-api.ecb.europa.eu/','worldbank':'https://api.worldbank.org/',
'eia':'https://api.eia.gov/','cbr':'https://www.cbr.ru/','nasdaqdata':'https://data.nasdaq.com/',
'sec':'https://data.sec.gov/','binancevision':'https://data.binance.vision/','alpaca':'https://data.alpaca.markets/',
'eurostat':'https://ec.europa.eu/','oecd':'https://sdmx.oecd.org/','cftc':'https://publicreporting.cftc.gov/','dukascopy':'https://datafeed.dukascopy.com/'}
KEYED={'stooq','alphavantage','twelvedata','tiingo','fmp','eodhd','fred','alfred','eia','nasdaqdata','alpaca'}
# Conservative application caps, not a promise of provider entitlement.
DELAY={'alphavantage':15,'twelvedata':15,'stooq':3,'fred':2,'alfred':3,'eia':2,'eodhd':4,'fmp':4,'tiingo':4,'sec':1,'dukascopy':2,'oecd':4,'cftc':3}
CCXT=tuple(x for x in CRYPTO if x not in URLS)
DEFAULTS={'stooq':['aapl.us','msft.us','spy.us','eurusd','xauusd'],
 'alphavantage':['IBM','AAPL'],'twelvedata':['AAPL','MSFT','EUR/USD'],'tiingo':['aapl','msft'],
 'fmp':['AAPL','MSFT'],'eodhd':['AAPL.US','MSFT.US'],
 'fred':['GDP','CPIAUCSL','DGS10','DCOILWTICO'],'alfred':['GDP','CPIAUCSL'],
 'ecb':['EXR/D.USD.EUR.SP00.A','EXR/D.GBP.EUR.SP00.A'],
 'worldbank':['USA/NY.GDP.MKTP.CD','CHN/NY.GDP.MKTP.CD','WLD/SP.POP.TOTL'],
 'eia':['PET.RWTC.D'],'cbr':['R01235','R01239','R01375'],
 'nasdaqdata':['FRED/GDP'],'sec':['0000320193','0000789019'],'binancevision':['BTCUSDT','ETHUSDT'],'alpaca':['AAPL','MSFT'],'eurostat':['nama_10_gdp'],
 'oecd':['OECD.SDD.STES/DSD_STES@DF_CLI/.'], 'cftc':['067651'],'dukascopy':['EURUSD','GBPUSD','USDJPY']}
def date(t):return iso(t)[:10]
def since(s):return ms(s+'T00:00:00Z')
def rows_array(xs):
    if not isinstance(xs,list):raise ProviderError('expected response array',400)
    return xs
def from_array(r,coinbase=False):
    if coinbase:return dict(time=r[0],open=r[3],high=r[2],low=r[1],close=r[4],volume=r[5])
    return dict(time=int(r[0]),open=r[1],high=r[2],low=r[3],close=r[4],volume=r[5])
def csv_rows(data):
    try:
        rows=csv.DictReader(io.StringIO(data.decode('utf-8-sig')))
        if not rows.fieldnames:raise ValueError()
        return list(rows)
    except (UnicodeError,ValueError,csv.Error):raise ProviderError('invalid CSV',400) from None
class HTTP(Transport):
    def __init__(self,p,secret='',contact=''):
        super().__init__(p);self.secret=secret;self.contact=contact;self.floor=DELAY.get(p,1.0);self.delay=self.floor
        self.day=None;self.daily=0;self.hour=None;self.hourly=0
    def get(self,path,params=None,raw=False,headers=None):
        now=dt.datetime.now(dt.timezone.utc).date()
        if self.day!=now:self.day=now;self.daily=0
        hour=dt.datetime.now(dt.timezone.utc).replace(minute=0,second=0,microsecond=0)
        if self.hour!=hour:self.hour=hour;self.hourly=0
        cap={'alphavantage':25,'twelvedata':800,'eodhd':20,'tiingo':1000}.get(self.provider)
        if self.provider=='tiingo' and self.hourly>=50:
            self.cool_until=time.monotonic()+3600
            raise ProviderError('local hourly request cap',429,3600)
        if cap is not None and self.daily>=cap:
            self.cool_until=time.monotonic()+86400
            raise ProviderError('local daily request cap; restart does not reset provider quota',429,86400)
        if self.cool_until>time.monotonic():raise ProviderError('provider cooldown',429,int(self.cool_until-time.monotonic())+1)
        time.sleep(max(0,self.next-time.monotonic()))
        base=URLS[self.provider];u=base+path+('?' + urlencode(params,doseq=True) if params else '')
        if urlsplit(u).hostname!=urlsplit(base).hostname:raise ProviderError('host rejected',400)
        hdr={'User-Agent':self.contact if self.provider=='sec' else 'MOEXStockForecast-040478','Accept':'*/*'}
        hdr.update(headers or {})
        self.count+=1;self.daily+=1;self.hourly+=1
        try:
            with self.opener.open(Request(u,headers=hdr),timeout=self.timeout) as r:
                b=r.read(32*1024*1024+1)
                if len(b)>32*1024*1024:raise ProviderError('response exceeds 32 MiB',400)
            return b if raw else json.loads(b)
        except HTTPError as e:
            retry=retry_seconds(e.headers.get('Retry-After'))
            if e.code in (429,503):
                retry=max(retry,60);self.cool_until=time.monotonic()+retry;self.delay=min(60,self.delay*2)
            raise ProviderError('HTTP '+str(e.code),e.code,retry) from None
        except (URLError,TimeoutError,OSError):raise ProviderError('network/DNS/TLS/timeout') from None
        except (ValueError,UnicodeError):raise ProviderError('invalid response',400) from None
        finally:self.next=time.monotonic()+self.delay

# Native interval: display label and conservative minimum duration (month=28 days).
BIN={'1s':('S1',1000),'1m':('M1',60000),'3m':('M3',180000),'5m':('M5',300000),'15m':('M15',900000),'30m':('M30',1800000),
 '1h':('H1',H),'2h':('H2',2*H),'4h':('H4',4*H),'6h':('H6',6*H),'8h':('H8',8*H),'12h':('H12',12*H),
 '1d':('D1',D),'3d':('D3',3*D),'1w':('W1',7*D),'1M':('MN1',28*D)}
BY={k:v for k,v in zip(('1','3','5','15','30','60','120','240','360','720','D','W','M'),[BIN[k] for k in ('1m','3m','5m','15m','30m','1h','2h','4h','6h','12h','1d','1w','1M')])}
OK={k:BIN[v] for k,v in {'1m':'1m','3m':'3m','5m':'5m','15m':'15m','30m':'30m','1H':'1h','2H':'2h','4H':'4h','6Hutc':'6h','12Hutc':'12h','1Dutc':'1d','3Dutc':'3d','1Wutc':'1w','1Mutc':'1M'}.items()}
CO={str(BIN[k][1]//1000):BIN[k] for k in ('1m','5m','15m','1h','6h','1d')}
TW={k:BIN[v] for k,v in {'1min':'1m','5min':'5m','15min':'15m','30min':'30m','1h':'1h','2h':'2h','4h':'4h','1day':'1d','1week':'1w','1month':'1M'}.items()}
LAUNCH={'binance':'2017-07-01','bybit':'2018-01-01','okx':'2017-01-01','coinbase':'2015-01-01'}
class GlobalAdapter:
    def __init__(self,p,secret='',cfg=None,transport=None):
        self.id=p;self.cfg=cfg or {};self.secret=secret
        if p in KEYED and not secret and transport is None:raise ValueError('API key required for '+p)
        if p=='sec' and not self.cfg.get('contact') and transport is None:raise ValueError('SEC contact User-Agent required')
        self.net=transport or HTTP(p,secret,self.cfg.get('contact',''))
    def get(self,path,params=None,**kw):return self.net.get(path,params,**kw)
    def plan(self):return ['spot','linear','inverse'] if self.id=='bybit' else ['SPOT','SWAP','FUTURES'] if self.id=='okx' else ['universe']
    def catalog(self,p):
        i=self.id;g=p['group'];offset=p['offset'];nxt=None
        if i=='binance':
            rs=self.get('api/v3/exchangeInfo')['symbols'];fn=lambda r:item(r['symbol'],r['symbol'],'spot','crypto',i)
        elif i=='bybit':
            group=self.plan()[g];params={'category':group}
            if group!='spot':
                params.update(limit=1000)
                if offset:params['cursor']=offset
            d=self.get('v5/market/instruments-info',params)
            if d.get('retCode')!=0:raise ProviderError('Bybit catalog rejected',400)
            rs=d['result']['list'];cursor=d['result'].get('nextPageCursor')
            if cursor:nxt={'group':g,'offset':cursor,'single':True}
            fn=lambda r:item(r['symbol'],r['symbol'],group,'crypto',i,firstD=int(r['launchTime']) if r.get('launchTime') else None)
        elif i=='okx':
            group=self.plan()[g];d=self.get('api/v5/public/instruments',{'instType':group})
            if d.get('code')!='0':raise ProviderError('OKX catalog rejected',400)
            rs=d['data'];fn=lambda r:item(r['instId'],r['instId'],group,'crypto',i,firstD=int(r['listTime']) if r.get('listTime') else None)
        elif i=='coinbase':
            rs=self.get('products');fn=lambda r:item(r['id'],r['id'],'spot','crypto',i)
        else:
            rs=self.cfg.get('symbols',DEFAULTS.get(i,[]));fn=lambda r:item(r,r,'configured','observations' if i in OBS else 'global',i)
        out=[];bad=0
        for r in rows_array(rs):
            try:
                v=fn(r)
                if i in CRYPTO and self.cfg.get('symbols') and v['symbol'] not in self.cfg['symbols']:continue
                out.append(v)
            except (ValueError,TypeError,KeyError):bad+=1
        if not out and not nxt:raise ProviderError('empty or unsupported catalog',400)
        return out,nxt,bad
    def frames(self,x,lo,hi,exhaustive=False):
        i=self.id
        if i in OBS:
            # Observation/tick windows are not OHLC: preserve source records separately.
            span=D if i=='binancevision' else H if i=='dukascopy' else 365*D*10 if i in ('worldbank','fred','alfred','nasdaqdata') else 365*D
            if i=='sec':span=hi-lo+1
            if i in ('worldbank','oecd','eurostat'):span=366*D
            lower=max(lo,since(self.cfg.get('from','2017-07-01' if i=='binancevision' else '2003-01-01' if i=='dukascopy' else '1970-01-01')))
            if i=='dukascopy':
                lower=max(lower,((lower+H-1)//H)*H);hi=min(hi,(epoch()//H)*H-1)
            if i=='binancevision':
                lower=max(lower,((lower+D-1)//D)*D);hi=min(hi,(epoch()//D)*D-1)
            return [frame('TICK' if i in ('binancevision','dukascopy') else 'OBS','archive',span,lower,hi,'requested range; no completeness guarantee')] if lower<=hi else []
        mapping={'binance':BIN,'bybit':BY,'okx':OK,'coinbase':CO,'twelvedata':TW,'alpaca':{'1Day':BIN['1d'],'1Min':BIN['1m'],'5Min':BIN['5m'],'15Min':BIN['15m'],'30Min':BIN['30m'],'1Hour':BIN['1h'],'1Week':BIN['1w'],'1Month':BIN['1M']}}.get(i,{'1d':BIN['1d']})
        cap={'binance':1000,'bybit':1000,'okx':100,'coinbase':280,'twelvedata':4000,'alpaca':500}.get(i,365)
        lower=max(lo,since(self.cfg.get('from',LAUNCH.get(i,'1970-01-01'))))
        fs=[]
        for native,(tf,step) in mapping.items():
            a=lower;ev='requested search floor; not verified first bar'
            if i=='binance':
                r=self.get('api/v3/klines',{'symbol':x['symbol'],'interval':native,'startTime':max(a,1),'endTime':hi,'limit':1})
                if not rows_array(r):continue
                a=int(r[0][0]);ev='first returned kline in requested range'
            elif i in ('bybit','okx') and x.get('firstD'):
                a=max(a,x['firstD']//D*D);ev='instrument listing timestamp; timeframe depth unverified'
            elif i=='alphavantage':
                a=max(a,epoch()-160*D);ev='free compact latest 100 bars; earlier history unavailable'
            if a<=hi:fs.append(frame(tf,native,hi-a+1 if i=='alphavantage' else max(1,cap-2)*step,a,hi,ev))
        return sorted(fs,key=priority)
    def page(self,x,f,lo,hi,offset=0):
        i=self.id;s=x['symbol'];n=f['native'];k=self.secret
        if i=='binance':r=self.get('api/v3/klines',dict(symbol=s,interval=n,startTime=lo,endTime=hi,limit=1000));raw=[from_array(v) for v in rows_array(r)];cap=1000
        elif i=='bybit':
            d=self.get('v5/market/kline',dict(category=x['board'],symbol=s,interval=n,start=lo,end=hi,limit=1000))
            if d.get('retCode')!=0:raise ProviderError('Bybit request rejected',400)
            raw=[from_array(v) for v in rows_array(d['result']['list'])];cap=1000
        elif i=='okx':
            d=self.get('api/v5/market/history-candles',dict(instId=s,bar=n,after=hi+1,before=lo-1,limit=100))
            if d.get('code')!='0':raise ProviderError('OKX request rejected',400)
            raw=[{**from_array(v),'iscomplete':v[8]=='1'} for v in rows_array(d['data'])];cap=100
        elif i=='coinbase':
            raw=[from_array(v,True) for v in rows_array(self.get('products/'+q(s)+'/candles',dict(start=iso(lo),end=iso(hi),granularity=n)))];cap=300
        elif i=='stooq':
            r=csv_rows(self.get('q/d/l/',dict(s=s,i='d',d1=date(lo).replace('-',''),d2=date(hi).replace('-',''),apikey=k),raw=True))
            raw=[{a.lower():b for a,b in v.items()} for v in r];cap=100000
            if not raw:raise ProviderError('Stooq empty or access not authorized',400)
        elif i=='alphavantage':
            d=self.get('query',dict(function='TIME_SERIES_DAILY',symbol=s,outputsize='compact',apikey=k))
            if 'Time Series (Daily)' not in d:
                if 'Note' in d or 'Information' in d:self.net.cool_until=time.monotonic()+3600;raise ProviderError('Alpha Vantage quota or entitlement',429,3600)
                raise ProviderError('Alpha Vantage symbol rejected',400)
            raw=[dict(date=t,**{name:v[str(j)+'. '+name] for j,name in enumerate(('open','high','low','close','volume'),1)}) for t,v in d['Time Series (Daily)'].items()];cap=100000
        elif i=='twelvedata':
            d=self.get('time_series',dict(symbol=s,interval=n,start_date=iso(lo)[:19].replace('T',' '),end_date=iso(hi)[:19].replace('T',' '),timezone='UTC',outputsize=5000,apikey=k))
            if d.get('status')=='error':raise ProviderError('Twelve Data quota/entitlement or symbol rejected',400)
            raw=[{**v,'date':v['datetime']} for v in rows_array(d['values'])];cap=5000
        elif i=='tiingo':
            raw=rows_array(self.get('tiingo/daily/'+q(s)+'/prices',dict(startDate=date(lo),endDate=date(hi)),headers={'Authorization':'Token '+k}));cap=100000
        elif i=='fmp':
            d=self.get('stable/historical-price-eod/full',{'symbol':s,'from':date(lo),'to':date(hi),'apikey':k})
            raw=rows_array(d);cap=100000
        elif i=='eodhd':
            raw=rows_array(self.get('api/eod/'+q(s),{'from':date(lo),'to':date(hi),'period':'d','fmt':'json','api_token':k}));cap=100000
        elif i=='alpaca':
            key,secret=k
            d=self.get('v2/stocks/'+q(s)+'/bars',dict(timeframe=n,start=iso(lo),end=iso(hi),limit=10000,feed='iex',adjustment='raw'),headers={'APCA-API-KEY-ID':key,'APCA-API-SECRET-KEY':secret})
            if d.get('next_page_token'):return [],0,False,True
            raw=[dict(time=v['t'],open=v['o'],high=v['h'],low=v['l'],close=v['c'],volume=v['v']) for v in rows_array(d.get('bars') or [])];cap=10000
        else:raise ProviderError('unsupported bar provider',400)
        # Exactly full page is ambiguous, bisect rather than silently skip.
        if len(raw)>=cap:return [],len(raw),False,True
        return normalize(raw,lo,hi),len(raw),False,False
    def archive(self,x,f,lo,hi,offset=0):
        """Returns original records, stable record IDs and time labels; never fabricate OHLC."""
        i=self.id;s=x['symbol'];k=self.secret
        def result(rows,key,period):
            return [(str(key(r)),str(period(r)),r) for r in rows_array(rows)]
        if i in ('fred','alfred'):
            p=dict(series_id=s,api_key=k,file_type='json',observation_start=date(lo),observation_end=date(hi),limit=100000)
            if i=='alfred':p.update(realtime_start='1776-07-04',realtime_end='9999-12-31',output_type=1)
            d=self.get('fred/series/observations',p)
            rs=rows_array(d['observations'])
            if int(d['count'])>len(rs):raise ProviderError('observation page truncated',400)
            return result(rs,lambda r:r['date']+('/'+r['realtime_start']+'/'+r['realtime_end'] if i=='alfred' else ''),lambda r:r['date'])
        if i=='ecb':
            flow,series=s.split('/',1)
            # This adapter supports daily series only.
            if not series.startswith('D.'):raise ProviderError('ECB daily series required',400)
            rs=csv_rows(self.get('service/data/'+q(flow)+'/'+q(series),dict(startPeriod=date(lo),endPeriod=date(hi),format='csvdata'),raw=True))
            return result(rs,lambda r:r['TIME_PERIOD'],lambda r:r['TIME_PERIOD'])
        if i=='worldbank':
            country,ind=s.split('/',1)
            d=self.get('v2/country/'+q(country)+'/indicator/'+q(ind),dict(format='json',date=date(lo)[:4]+':'+date(hi)[:4],per_page=1000))
            if not isinstance(d,list) or len(d)!=2 or int(d[0]['pages'])>1:raise ProviderError('World Bank invalid/truncated response',400)
            return result(d[1] or [],lambda r:r['date'],lambda r:r['date'])
        if i=='eia':
            d=self.get('v2/seriesid/'+q(s),dict(api_key=k,start=date(lo),end=date(hi),length=5000))
            r=d['response'];rs=rows_array(r['data'])
            if int(r['total'])>len(rs):raise ProviderError('EIA response truncated',400)
            return result(rs,lambda r:r['period'],lambda r:r['period'])
        if i=='cbr':
            def ru(t):return dt.date.fromisoformat(date(t)).strftime('%d/%m/%Y')
            data=self.get('scripts/XML_dynamic.asp',dict(date_req1=ru(lo),date_req2=ru(hi),VAL_NM_RQ=s),raw=True)
            root=ET.fromstring(data)
            if root.tag!='ValCurs':raise ProviderError('CBR response rejected',400)
            rs=[dict(r.attrib,**{z.tag:z.text for z in r}) for r in root.findall('Record')]
            def period(r):return dt.datetime.strptime(r['Date'],'%d.%m.%Y').date().isoformat()
            return result(rs,period,period)
        if i=='nasdaqdata':
            a,b=s.split('/',1)
            r=self.get('api/v3/datasets/'+q(a)+'/'+q(b)+'/data.json',dict(api_key=k,start_date=date(lo),end_date=date(hi)))['dataset_data']
            rs=[dict(zip(r['column_names'],v)) for v in rows_array(r['data'])]
            col=r['column_names'][0];return result(rs,lambda v:v[col],lambda v:v[col])
        if i=='eurostat':
            # Preserve multidimensional JSON-stat snapshot with its observation period.
            # Each year is an independent request, no artificial time series.
            out=[]
            for y in range(int(date(lo)[:4]),int(date(hi)[:4])+1):
                d=self.get('eurostat/api/dissemination/statistics/1.0/data/'+q(s),dict(lang='EN',time=str(y)))
                if d.get('class')!='dataset' or 'value' not in d:raise ProviderError('Eurostat dataset unavailable or asynchronous',400)
                if len(json.dumps(d))>8*1024*1024:raise ProviderError('Eurostat dataset too large; use narrower dataset',400)
                out.append((str(y),str(y),d))
            return out
        if i=='oecd':
            agency,flow,series=s.split('/',2)
            d=self.get('public/rest/data/'+q(agency)+','+q(flow)+'/'+q(series),dict(startPeriod=date(lo)[:4],endPeriod=date(hi)[:4],dimensionAtObservation='AllDimensions',format='csvfilewithlabels'),raw=True)
            rs=csv_rows(d)
            # Stable key includes dimensions; payload retains data and units.
            return result(rs,lambda r:hashlib.sha256(json.dumps({a:b for a,b in r.items() if a not in ('OBS_VALUE','OBS_STATUS')},sort_keys=True).encode()).hexdigest(),lambda r:r['TIME_PERIOD'])
        if i=='cftc':
            if not re.fullmatch(r'[0-9A-Z]{6}',s):raise ProviderError('CFTC contract market code required',400)
            d=self.get('resource/6dca-aqww.json',{'$where':"cftc_contract_market_code='"+s+"' AND report_date_as_yyyy_mm_dd between '"+date(lo)+"T00:00:00' and '"+date(hi)+"T23:59:59'",'$limit':5000,'$order':'report_date_as_yyyy_mm_dd,id'})
            if len(rows_array(d))>=5000:raise ProviderError('CFTC result truncated',400)
            return result(d,lambda r:r['id'],lambda r:r['report_date_as_yyyy_mm_dd'])
        if i=='dukascopy':
            # Legacy public hourly endpoint only; no requester-pays bucket.
            if s not in ('EURUSD','GBPUSD','AUDUSD','NZDUSD','USDCHF','USDCAD','USDJPY','EURJPY','GBPJPY'):raise ProviderError('Dukascopy: only confirmed FX scale supported',400)
            t=dt.datetime.fromtimestamp(lo/1000,dt.timezone.utc);start=lo-lo%H
            path=f'datafeed/{s}/{t.year}/{t.month-1:02d}/{t.day:02d}/{t.hour:02d}h_ticks.bi5'
            b=self.get(path,raw=True)
            if not b:return []
            dec=lzma.LZMADecompressor();raw=dec.decompress(b,max_length=32*1024*1024)
            if not dec.eof or len(raw)%20:raise ProviderError('Dukascopy archive invalid or exceeds limit',400)
            scale=1000 if s.endswith('JPY') else 100000;out=[]
            for idx,(millis,ask,bid,av,bv) in enumerate(struct.iter_unpack('>IIIff',raw)):
                if millis>=H or not 0<bid<=ask or not all(math.isfinite(v) and v>=0 for v in (av,bv)):raise ProviderError('Dukascopy tick invalid',400)
                ts=start+millis
                if lo<=ts<=hi:out.append((str(start)+'/'+str(idx),str(ts),dict(time_ms=ts,ask=ask/scale,bid=bid/scale,ask_volume_millions=av,bid_volume_millions=bv)))
            return out
        if i=='sec':
            if not re.fullmatch(r'\d{1,10}',s):raise ProviderError('SEC CIK required',400)
            d=self.get('api/xbrl/companyfacts/CIK'+s.zfill(10)+'.json')
            rs=[]
            for taxonomy,concepts in d['facts'].items():
                for concept,info in concepts.items():
                    for unit,values in info['units'].items():
                        for r in values:
                            if date(lo)<=r.get('end','')<=date(hi):rs.append(dict(r,taxonomy=taxonomy,concept=concept,unit=unit))
            return result(rs,lambda r:'/'.join(str(r.get(z,'')) for z in ('taxonomy','concept','unit','start','end','accn','filed','frame')),lambda r:r['end'])
        if i=='binancevision':
            # Only UTC whole-day files, checksum verification and original microsecond precision.
            # Missing archive is explicit failed task, not evidence of no trades.
            day=date(lo);fname=s+'-trades-'+day+'.zip'
            path='data/spot/daily/trades/'+q(s)+'/'+q(fname)
            b=self.get(path,raw=True);checksum=self.get(path+'.CHECKSUM',raw=True).decode('ascii').split()[0]
            if hashlib.sha256(b).hexdigest()!=checksum:raise ProviderError('Binance archive checksum mismatch',400)
            with zipfile.ZipFile(io.BytesIO(b)) as z:
                entries=z.infolist()
                if len(entries)!=1 or entries[0].file_size>96*1024*1024:raise ProviderError('trade archive size limit',400)
                rs=[]
                with z.open(entries[0]) as r:
                    for v in csv.reader(io.TextIOWrapper(r,encoding='utf-8')):
                        if v[0]=='id':continue
                        if len(v)<6:raise ProviderError('invalid archive trade',400)
                        ts=int(v[4]);us=ts if ts>=10**15 else ts*1000
                        if lo<=us//1000<=hi:
                            rs.append((v[0],str(us),dict(trade_id=v[0],price=v[1],quantity=v[2],quote_quantity=v[3],timestamp_us=us,buyer_maker=v[5])))
                        if len(rs)>300000:raise ProviderError('trade file exceeds local safe row limit',400)
                return rs
        raise ProviderError('unsupported archive provider',400)

class CCXTAdapter:
    """Optional public CCXT adapters; no keys or trading methods."""
    def __init__(self,p,cfg=None,exchange=None):
        self.id=p;self.cfg=cfg or {};self.net=self;self.count=0;self.delay=2;self.cool_until=0
        if exchange is None:
            import ccxt
            exchange=getattr(ccxt,p)({'enableRateLimit':True,'timeout':20000})
        self.exchange=exchange
        if not exchange.has.get('fetchOHLCV'):raise ValueError('exchange has no OHLCV endpoint')
    def invoke(self,fn,*a,**kw):
        self.count+=1
        try:return fn(*a,**kw)
        except Exception as e:
            label=type(e).__name__
            if label in ('RateLimitExceeded','DDoSProtection'):
                self.cool_until=time.monotonic()+120;raise ProviderError('CCXT rate limit',429,120) from None
            raise ProviderError('CCXT '+label,400 if label in ('BadSymbol','NotSupported','PermissionDenied','AuthenticationError') else 0) from None
    def plan(self):return ['markets']
    def catalog(self,p):
        rs=self.invoke(self.exchange.load_markets);out=[];bad=0
        for s,r in rs.items():
            if not r.get('spot'):continue
            if self.cfg.get('symbols') and s not in self.cfg['symbols']:continue
            try:out.append(item(s,s,'spot','crypto',self.id))
            except ValueError:bad+=1
        if not out:raise ProviderError('empty CCXT spot catalog',400)
        return out,None,bad
    def frames(self,x,lo,hi,exhaustive=False):
        fs=[]
        for n in self.exchange.timeframes or {}:
            if n not in BIN:continue
            tf,step=BIN[n];a=max(lo,since(self.cfg.get('from','2015-01-01')))
            if self.id=='kraken':a=max(a,epoch()-700*step)
            if a<=hi:fs.append(frame(tf,n,200*step,a,hi,'Kraken recent only' if self.id=='kraken' else 'CCXT requested search floor; exchange depth unknown'))
        return sorted(fs,key=priority)
    def page(self,x,f,lo,hi,offset=0):
        r=self.invoke(self.exchange.fetch_ohlcv,x['symbol'],f['native'],lo,300)
        raw=[from_array(v) for v in rows_array(r)]
        # Exchange can ignore since; distinguish that from a verified gap.
        if raw and min(int(v['time']) for v in raw)>hi:raise ProviderError('CCXT returned later history; requested depth unverified',400)
        if len(raw)>=300 and max(int(v['time']) for v in raw)<hi:raise ProviderError('CCXT history page may be truncated',400)
        if raw and max(int(v['time']) for v in raw)<lo:raise ProviderError('CCXT ignored requested range',400)
        return normalize(raw,lo,hi),len(raw),False,False

def build(p,secret='',cfg=None):
    return CCXTAdapter(p,cfg) if p in CCXT else GlobalAdapter(p,secret,cfg)
