"""Independent Python standard-library reference. No production JavaScript imported."""
import json, math, statistics as st
from datetime import date,timedelta
from pathlib import Path
rows=[]
for i in range(5000):
 c=100+i*.012+3*math.sin(i*.19)+1.5*math.cos(i*.061)
 rows.append(dict(date=str(date(2000,1,1)+timedelta(days=i)),time=str(date(2000,1,1)+timedelta(days=i)),open=c+math.sin(i*.14)*.4,high=c+1+.4*math.sin(i*.21),low=c-1+.3*math.cos(i*.17),close=c,volume=100+i%37))
c=[x['close'] for x in rows]; h=[x['high'] for x in rows];l=[x['low'] for x in rows];v=[x['volume'] for x in rows]
def rolling(a,p,fn):return [None]*(p-1)+[fn(a[i-p+1:i+1]) for i in range(p-1,len(a))]
def smooth(a,p,alpha):
 out=[];seed=[];z=None
 for x in a:
  if x is None:seed=[];z=None
  elif z is None:
   seed.append(x)
   if len(seed)==p:z=st.mean(seed)
  else:z=z+alpha*(x-z)
  out.append(z)
 return out
ema=lambda a,p:smooth(a,p,2/(p+1)); wild=lambda a,p:smooth(a,p,1/p)
d=[None]+[b-a for a,b in zip(c,c[1:])]; gain=wild([None if x is None else max(0,x) for x in d],14);loss=wild([None if x is None else max(0,-x) for x in d],14)
rsi=[None if a is None else (50 if a==b==0 else 100 if b==0 else 100*a/(a+b)) for a,b in zip(gain,loss)]
tr=[h[0]-l[0]]+[max(h[i]-l[i],abs(h[i]-c[i-1]),abs(l[i]-c[i-1])) for i in range(1,len(c))]
macd=[a-b if a is not None and b is not None else None for a,b in zip(ema(c,12),ema(c,26))]
rawk=[None]*13+[100*(c[i]-min(l[i-13:i+1]))/(max(h[i-13:i+1])-min(l[i-13:i+1])) for i in range(13,len(c))]
stoch=[None if i<15 else st.mean(rawk[i-2:i+1]) for i in range(len(c))]
tp=[(a+b+d)/3 for a,b,d in zip(h,l,c)]
cci=rolling(tp,20,lambda w:(w[-1]-st.mean(w))/(.015*st.mean(abs(x-st.mean(w)) for x in w)))
mfi=[None]*14
for i in range(14,len(c)):
 p=sum(tp[j]*v[j] for j in range(i-13,i+1) if tp[j]>tp[j-1]);n=sum(tp[j]*v[j] for j in range(i-13,i+1) if tp[j]<tp[j-1]);mfi.append(100*p/(p+n) if p+n else 50)
cmf=rolling(list(zip(c,h,l,v)),20,lambda w:sum(((2*a-b-d)/(b-d))*e for a,b,d,e in w)/sum(x[3] for x in w))
obv=[0]
for i in range(1,len(c)):obv.append(obv[-1]+(1 if c[i]>c[i-1] else -1 if c[i]<c[i-1] else 0)*v[i])
adl=[];acc=0
for a,b,d,e in zip(c,h,l,v):acc+=(2*a-b-d)/(b-d)*e;adl.append(acc)
up=[None];down=[None]
for i in range(1,len(c)):
 u=h[i]-h[i-1];d=l[i-1]-l[i];up.append(u if u>d and u>0 else 0);down.append(d if d>u and d>0 else 0)
pu=wild(up,14);pd=wild(down,14);t=wild([None]+tr[1:],14);dx=[None if a is None or b is None or z is None else 100*abs(a-b)/(a+b) if a+b else 0 for a,b,z in zip(pu,pd,t)]
ha=[]
for r in rows:
 hc=st.mean([r['open'],r['high'],r['low'],r['close']]);ho=(r['open']+r['close'])/2 if not ha else (ha[-1]['open']+ha[-1]['close'])/2;ha.append(dict(open=ho,close=hc,high=max(r['high'],ho,hc),low=min(r['low'],ho,hc)))
ref=dict(sma20=rolling(c,20,st.mean),ema20=ema(c,20),ema50=ema(c,50),rsi=rsi,atr=wild(tr,14),bbDev=rolling(c,20,st.pstdev),macd=macd,signal=ema(macd,9),stoch=stoch,cci=cci,mfi=mfi,cmf=cmf,obv=obv,adl=adl,adx=wild(dx,14),williams=[None]*13+[-100*(max(h[i-13:i+1])-c[i])/(max(h[i-13:i+1])-min(l[i-13:i+1])) for i in range(13,len(c))],roc=[None]*12+[100*(c[i]/c[i-12]-1) for i in range(12,len(c))],momentum=[None]*10+[c[i]-c[i-10] for i in range(10,len(c))],ha=ha)
# independent empirical risk example
rets=[.10,-.20,.05,-.10,.03,-.04,.02,-.05,.06,-.03]; eq=[1]
for r in rets:eq.append(eq[-1]*(1+r))
ref['risk']={'returns':rets,'var':.1,'cvar':.15,'drawdown':min(x/max(eq[:i+1])-1 for i,x in enumerate(eq))}
# Ledger: buy 10 at 100 fee 10; buy 5 at 120 fee 5; sell 6 at 130 fee 6.
ref['portfolio']={'averageCost':1615/15,'remaining':9,'realized':774-6*1615/15,'fees':21,'unrealized':9*140-9*1615/15}
# Independent SMA-cross backtest on first 250 bars; full exit, lot=5, fee .1%, slip .2%.
bars=rows[:250]; fast=5; slow=12; capital=10000; fee=.001; slip=.002; lot=5
f=rolling([r['close'] for r in bars],fast,st.mean); b=rolling([r['close'] for r in bars],slow,st.mean)
cash=capital; qty=0; basis=0; realized=0; fills=[]; equity=[capital]; fees=0; closed=[]
for i in range(1,len(bars)):
 t=i-1; p=bars[i]['open']; buy=t>=slow and f[t-1]<=b[t-1] and f[t]>b[t]; sell=t>=slow and f[t-1]>=b[t-1] and f[t]<b[t]
 if buy and qty==0:
  px=p*(1+slip); qty=math.floor(cash/(px*(1+fee)*lot))*lot
  if qty:
   basis=qty*px*(1+fee); cash-=basis; fees+=qty*px*fee; fills.append([bars[i]['date'],'BUY',qty,px])
 elif sell and qty:
  px=p*(1-slip); net=qty*px*(1-fee); pnl=net-basis; realized+=pnl;closed.append(pnl);cash+=net;fees+=qty*px*fee;fills.append([bars[i]['date'],'SELL',qty,px]);qty=0;basis=0
 equity.append(cash+qty*bars[i]['close'])
rr=[b/a-1 for a,b in zip(equity,equity[1:])]; dd=[e/max(equity[:i+1])-1 for i,e in enumerate(equity)]; minidx=dd.index(min(dd)); peakidx=max(range(minidx+1),key=lambda i:equity[i]); cagr=(equity[-1]/capital)**(365.2425/249)-1
ref['backtest']=dict(fills=fills,equity=equity,realized=realized,fees=fees,drawdown=min(dd)*100,peak=bars[peakidx]['date'],trough=bars[minidx]['date'],sharpe=st.mean(rr)/st.stdev(rr)*math.sqrt(252),sortino=st.mean(rr)/math.sqrt(st.mean(min(0,x)**2 for x in rr))*math.sqrt(252),cagr=cagr*100,calmar=cagr/-min(dd),profitFactor=sum(x for x in closed if x>0)/-sum(x for x in closed if x<0) if any(x<0 for x in closed) else None)
Path(__file__).with_name('financial_fixture.json').write_text(json.dumps({'rows':rows,'reference':ref},allow_nan=False,separators=(',',':')),encoding='utf-8')
