import unittest,sys,datetime as dt,io,zipfile,hashlib,lzma,struct,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.common import ROOT
from downloader.global_adapters import GlobalAdapter,CCXTAdapter,KEYED,BIN,OBS,GLOBAL
from downloader.providers import item,ProviderError,D,frame,ms
from extended_model import series_parts
from downloader.engine import Queue,PROVIDERS
T=1704067200000
class Net:
    count=0;cool_until=0;delay=1
    def __init__(self,data):self.data=list(data);self.calls=[]
    def get(self,path,params=None,**kw):
        self.calls.append((path,params,kw));self.count+=1
        return self.data.pop(0)
def adapter(p,data,cfg=None):return GlobalAdapter(p,'test-key',cfg,Net(data))
def x(p,s='X',board='spot'):return item(s,s,board,'global',p)
def bars(p,data,n='1d',s='X',board='spot'):
    a=adapter(p,[data]);return a.page(x(p,s,board),frame('D1',n,D,T,T+D-1,'test'),T,T+D-1)[0]
class Tests(unittest.TestCase):
    def test_binance_catalog_and_bounds(self):
        a=adapter('binance',[{'symbols':[{'symbol':'BTCUSDT'}]}]+[[[T,1,3,1,2,7]] for _ in BIN])
        r,_,bad=a.catalog({'group':0,'offset':0})
        self.assertEqual(r[0]['symbol'],'BTCUSDT');self.assertEqual(bad,0)
        fs=a.frames(r[0],T,T+D)
        self.assertEqual(len(fs),len(BIN));self.assertEqual(fs[0]['tf'],'D1')
    def test_binance_bars(self):self.assertEqual(bars('binance',[[T,1,3,1,2,7]])[0]['c'],2)
    def test_bybit(self):
        self.assertEqual(bars('bybit',{'retCode':0,'result':{'list':[[str(T),'1','3','1','2','7','9']]}},'D')[0]['v'],7)
        a=adapter('bybit',[{'retCode':0,'result':{'list':[{'symbol':'BTCUSDT','launchTime':str(T)}],'nextPageCursor':'next'}}])
        self.assertEqual(a.catalog({'group':1,'offset':0})[1]['offset'],'next')
    def test_okx(self):
        self.assertTrue(bars('okx',{'code':'0','data':[[str(T),'1','3','1','2','7','9','9','1']]},'1Dutc')[0]['final'])
    def test_coinbase(self):self.assertEqual(bars('coinbase',[[T//1000,1,3,1,2,7]],'86400')[0]['h'],3)
    def test_stooq(self):self.assertEqual(bars('stooq',b'Date,Open,High,Low,Close,Volume\n2024-01-01,1,3,1,2,7\n')[0]['t'],T)
    def test_alpha(self):self.assertEqual(bars('alphavantage',{'Time Series (Daily)':{'2024-01-01':{'1. open':'1','2. high':'3','3. low':'1','4. close':'2','5. volume':'7'}}})[0]['c'],2)
    def test_twelve(self):self.assertEqual(bars('twelvedata',{'values':[{'datetime':'2024-01-01','open':'1','high':'3','low':'1','close':'2'}]},'1day')[0]['c'],2)
    def test_three_daily(self):
        for p in ('tiingo','fmp','eodhd'):
            self.assertEqual(bars(p,[dict(date='2024-01-01',open=1,high=3,low=1,close=2,volume=7)])[0]['c'],2)
    def test_alpaca(self):
        a=GlobalAdapter('alpaca',('id','secret'),transport=Net([{'bars':[{'t':'2024-01-01T00:00:00Z','o':1,'h':3,'l':1,'c':2,'v':7}]}]))
        r=a.page(x('alpaca'),frame('D1','1Day',D,T,T+D-1,'test'),T,T+D-1)
        self.assertEqual(r[0][0]['c'],2);self.assertEqual(a.net.calls[0][1]['feed'],'iex')
    def archive(self,p,data,s='X'):
        a=adapter(p,data);return a.archive(x(p,s),{},T,T+D-1)
    def test_fred(self):
        for p in ('fred','alfred'):
            r=self.archive(p,[{'count':1,'observations':[{'date':'2024-01-01','value':'1.2','realtime_start':'2024-01-02','realtime_end':'2024-02-01'}]}])
            self.assertEqual(r[0][1],'2024-01-01')
    def test_ecb(self):self.assertEqual(self.archive('ecb',[b'TIME_PERIOD,OBS_VALUE\n2024-01-01,1.1\n'],'EXR/D.USD.EUR.SP00.A')[0][2]['OBS_VALUE'],'1.1')
    def test_worldbank(self):self.assertEqual(self.archive('worldbank',[[{'pages':1},[{'date':'2024','value':10}]]],'USA/NY.GDP.MKTP.CD')[0][2]['value'],10)
    def test_eia(self):self.assertEqual(self.archive('eia',[{'response':{'total':1,'data':[{'period':'2024-01-01','value':'10'}]}}])[0][1],'2024-01-01')
    def test_cbr(self):self.assertEqual(self.archive('cbr',[b'<ValCurs><Record Date="01.01.2024"><Nominal>1</Nominal><Value>90,00</Value></Record></ValCurs>'],'R01235')[0][1],'2024-01-01')
    def test_nasdaqdata(self):self.assertEqual(self.archive('nasdaqdata',[{'dataset_data':{'column_names':['Date','Value'],'data':[['2024-01-01',2]]}}],'FRED/GDP')[0][2]['Value'],2)
    def test_sec(self):
        r=self.archive('sec',[{'facts':{'us-gaap':{'Revenue':{'units':{'USD':[{'end':'2024-01-01','val':3,'accn':'abc','filed':'2024-02-01'}]}}}}}],'0000320193')
        self.assertEqual(r[0][2]['unit'],'USD')
    def test_eurostat(self):self.assertEqual(self.archive('eurostat',[{'class':'dataset','value':{'0':3}}],'nama_10_gdp')[0][1],'2024')
    def test_oecd(self):self.assertEqual(self.archive('oecd',[b'TIME_PERIOD,OBS_VALUE\n2024,1\n'],'OECD.SDD.STES/DSD_STES@DF_CLI/.')[0][1],'2024')
    def test_cftc(self):self.assertEqual(self.archive('cftc',[[{'id':'a','report_date_as_yyyy_mm_dd':'2024-01-01T00:00:00'}]],'067651')[0][0],'a')
    def test_binance_tick_us(self):
        b=io.BytesIO()
        with zipfile.ZipFile(b,'w') as z:z.writestr('x.csv',f'1,1.2,2,2.4,{T*1000+12},True,True\n')
        data=b.getvalue();h=hashlib.sha256(data).hexdigest().encode()
        self.assertEqual(self.archive('binancevision',[data,h],'BTCUSDT')[0][2]['timestamp_us'],T*1000+12)
        with self.assertRaises(ProviderError):self.archive('binancevision',[data,b'bad'],'BTCUSDT')
    def test_duka(self):
        b=lzma.compress(struct.pack('>IIIff',123,110001,110000,1.0,2.0),format=lzma.FORMAT_ALONE)
        self.assertEqual(self.archive('dukascopy',[b],'EURUSD')[0][2]['bid'],1.1)
    def test_ccxt(self):
        class E:
            has={'fetchOHLCV':True};timeframes={'1d':'1d'}
            def load_markets(self):return {'BTC/USD':{'spot':True}}
            def fetch_ohlcv(self,*args):return [[T,1,3,1,2,7]]
        a=CCXTAdapter('bitstamp',exchange=E());items,_,_=a.catalog({});self.assertEqual(items[0]['symbol'],'BTC/USD')
        self.assertEqual(a.page(items[0],{'native':'1d'},T,T+D-1)[0][0]['c'],2)
    def test_validation(self):
        for p in GLOBAL:self.assertIn(p,PROVIDERS);self.assertEqual(series_parts(p+'|a|b|c|d|e|f|g|'+'a'*64)[0],p)
        with self.assertRaises(ProviderError):bars('binance',[[T,1,0,1,2,7]])
        with self.assertRaises(ProviderError):self.archive('fred',[{'count':2,'observations':[]}])
    def test_queue_extend_no_reset(self):
        import inspect
        src=inspect.getsource(Queue.extend)
        self.assertNotIn('DELETE',src);self.assertNotIn('UPDATE moex476.task',src);self.assertIn("r[1]!='paused'",src)
if __name__=='__main__':unittest.main()
