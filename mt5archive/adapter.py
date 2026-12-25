"""Read-only MetaTrader5 API facade. No account login or trade methods."""
import datetime as dt, hashlib,json,math
from collections import Counter
D=86400000
FRAMES=('M1','M2','M3','M4','M5','M6','M10','M12','M15','M20','M30','H1','H2','H3','H4','H6','H8','H12','D1','W1','MN1')
def digest(x):return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def utc(ms):return dt.datetime.fromtimestamp(ms/1000,dt.timezone.utc)
def date_ms(s):return int(dt.datetime.combine(dt.date.fromisoformat(s),dt.time(),dt.timezone.utc).timestamp()*1000)
def number(x):
    v=float(x)
    if not math.isfinite(v):raise ValueError('non-finite MT5 value')
    return v
def power(tf):return 0 if tf=='D1' else 3 if tf=='TICK' else 1 if tf in ('W1','MN1') else 2
def normalize_bars(rows,lo,hi):
    out={}
    for r in rows:
        t=int(r['time'])*1000
        if not lo<=t<=hi:continue
        v={k:number(r[k]) for k in ('open','high','low','close')}
        if v['low']>min(v['open'],v['close']) or v['high']<max(v['open'],v['close']) or v['high']<v['low']:raise ValueError('invalid MT5 OHLC')
        v.update(tick_volume=int(r['tick_volume']),spread=int(r['spread']),real_volume=int(r['real_volume']))
        if min(v['tick_volume'],v['real_volume'])<0:raise ValueError('invalid MT5 volume')
        if t in out and out[t]!=v:raise ValueError('conflicting MT5 duplicate bar')
        out[t]=v
    return [(t,digest(v),v) for t,v in sorted(out.items())]
def normalize_ticks(rows,lo,hi):
    result=[];seen=Counter()
    for r in rows:
        t=int(r['time_msc'])
        if not lo<=t<=hi:continue
        v={k:number(r[k]) for k in ('bid','ask','last','volume_real')};v.update(volume=int(r['volume']),flags=int(r['flags']))
        if min(v['volume'],v['volume_real'])<0:raise ValueError('invalid MT5 tick volume')
        h=digest(v);seen[t,h]+=1;result.append((t,h,seen[t,h],v))
    return sorted(result,key=lambda z:z[:3])
class MT5:
    def __init__(self,api,path,expected_server,label):
        self.a=api;self.path=path;self.server=expected_server;self.label=label
    def connect(self):
        if not self.a.initialize(self.path,timeout=30000):raise RuntimeError('MT5 initialize failed: '+str(self.a.last_error()[0]))
        try:
            self.identity()
            info=self.a.terminal_info()
            if not info or not info.connected:raise RuntimeError('MT5 is disconnected')
            self.maxbars=int(info.maxbars)
            self.company=str(info.company)
            self.source=digest([self.label,self.server,self.company])[:32]
            return self
        except BaseException:self.a.shutdown();raise
    def identity(self):
        info=self.a.account_info()
        if not info or info.server!=self.server:raise RuntimeError('MT5 server does not match configured server; stop, no writes')
        terminal=self.a.terminal_info()
        if not terminal or not terminal.connected:raise RuntimeError('MT5 disconnected')
        if hasattr(self,'company') and str(terminal.company)!=self.company:raise RuntimeError('MT5 company changed; stop')
    def close(self):self.a.shutdown()
    def symbols(self):
        self.identity();rows=self.a.symbols_get()
        if rows is None or not len(rows):raise RuntimeError('MT5 empty/unavailable symbol directory')
        out=[]
        for r in rows:
            name=str(r.name)
            if not name or len(name)>240:raise ValueError('invalid MT5 symbol')
            out.append((name,{k:str(getattr(r,k,'')) for k in ('path','description','currency_base','currency_profit','currency_margin','exchange','isin')}))
        self.identity();return out
    def bars(self,symbol,tf,lo,hi,count=4096):
        self.identity()
        if not self.a.symbol_select(symbol,True):raise RuntimeError('MT5 symbol selection failed')
        data=self.a.copy_rates_from(symbol,getattr(self.a,'TIMEFRAME_'+tf),utc(hi//1000*1000),count)
        self.identity()
        if data is None:raise RuntimeError('MT5 bar request failed: '+str(self.a.last_error()[0]))
        raw=normalize_bars(data,lo,hi)
        earliest=min((int(r['time'])*1000 for r in data),default=None)
        if earliest is not None and earliest>hi:raise RuntimeError('MT5 returned bars beyond cursor')
        return raw,earliest,len(data)
    def first_tick(self,symbol,lo):
        self.identity()
        if not self.a.symbol_select(symbol,True):raise RuntimeError('MT5 symbol selection failed')
        rows=self.a.copy_ticks_from(symbol,utc(lo//1000*1000),1,self.a.COPY_TICKS_ALL)
        self.identity()
        if rows is None:raise RuntimeError('MT5 tick boundary query failed: '+str(self.a.last_error()[0]))
        if not len(rows):return None
        return int(rows[0]['time_msc'])
    def ticks(self,symbol,lo,hi):
        self.identity()
        if not self.a.symbol_select(symbol,True):raise RuntimeError('MT5 symbol selection failed')
        # Python date range is second-based: include both boundary seconds then filter milliseconds.
        data=self.a.copy_ticks_range(symbol,utc(lo//1000*1000),utc((hi//1000+1)*1000),self.a.COPY_TICKS_ALL)
        self.identity()
        if data is None:raise RuntimeError('MT5 tick request failed: '+str(self.a.last_error()[0]))
        return normalize_ticks(data,lo,hi),len(data)
