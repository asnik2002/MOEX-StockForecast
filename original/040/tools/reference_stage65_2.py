"""Generate independently calculated full-series fixtures using NumPy/SciPy. Synthetic OHLCV only.
Dev-only dependencies, not needed for HTML or Node regression."""
from pathlib import Path
import json, numpy as np, scipy
from scipy import stats, signal
from datetime import date,timedelta
root=Path(__file__).resolve().parents[1]
fixtures=[]
for seed in [651,652,653]:
 rng=np.random.default_rng(seed); n=160; c=100*np.exp(np.cumsum(rng.normal(.001,.017,n)));o=c*np.exp(rng.normal(0,.004,n));h=np.maximum(c,o)+rng.uniform(.1,2,n);l=np.minimum(c,o)-rng.uniform(.1,2,n);v=rng.integers(100,10000,n).astype(float);r=np.r_[np.nan,100*(c[1:]/c[:-1]-1)];p=17; w=np.lib.stride_tricks.sliding_window_view
 def roll(a,f,p=p):return np.r_[np.full(p-1,np.nan),np.array([f(z) if np.isfinite(z).all() else np.nan for z in w(a,p)])]
 def ema(a,p,alpha=None):
  # independent scipy IIR with SMA initial conditions
  a=np.asarray(a);out=np.full(len(a),np.nan);i=np.where(np.isfinite(a))[0][0];j=i+p-1
  if j>=len(a):return out
  a0=np.mean(a[i:j+1]);k=2/(p+1) if alpha is None else alpha;out[j]=a0
  out[j+1:]=signal.lfilter([k],[1,-(1-k)],a[j+1:],zi=[(1-k)*a0])[0]
  return out
 def lag(a,p):return np.r_[np.full(p,np.nan),a[:-p]]
 d=np.r_[np.nan,np.diff(c)]; tr=np.maximum.reduce([h-l,np.abs(h-np.r_[c[0],c[:-1]]),np.abs(l-np.r_[c[0],c[:-1]])]);tr[0]=h[0]-l[0]; atr=ema(tr,p,1/p);g=ema(np.maximum(d,0),p,1/p);loss=ema(np.maximum(-d,0),p,1/p);tp=(h+l+c)/3; mf=(2*c-h-l)/(h-l)*v;mu=roll(c,np.mean);sd=roll(c,np.std);a=np.arange(p);m=ema(c,12)-ema(c,26);sg=ema(m,9);k=100*(c-roll(l,np.min))/(roll(h,np.max)-roll(l,np.min));k=roll(k,np.mean,3); ret=lambda q:roll(r,q)
 cases=[]
 def add(id,params,series):
  if not isinstance(series,dict):series={'value':series}
  cases.append({'id':id,'parameters':params,'series':{key:[float(z) if np.isfinite(z) else None for z in arr] for key,arr in series.items()}})
 pp={'period':p}
 add('SMA',pp,mu);add('EMA',pp,ema(c,p));add('RMA',pp,ema(c,p,1/p));add('WMA',pp,roll(c,lambda z:np.average(z,weights=np.arange(1,p+1))));add('MEDIAN',pp,roll(c,np.median));add('STDDEV',pp,sd);add('VARIANCE',pp,roll(c,np.var));add('ZSCORE',pp,(c-mu)/sd);add('VWMA',pp,roll(c*v,np.sum)/roll(v,np.sum));add('ROC',pp,100*(c/lag(c,p)-1));add('MOM',pp,c-lag(c,p));add('LOGRET',pp,100*np.log(c/lag(c,p)));add('TR',{},tr);add('ATR',pp,atr);add('NATR',pp,100*atr/c);add('RSI',pp,100-100/(1+g/loss));add('BBANDS',{**pp,'multiplier':2},{'upper':mu+2*sd,'middle':mu,'lower':mu-2*sd});add('PERCENTB',{**pp,'multiplier':2},(c-(mu-2*sd))/(4*sd));add('MACD',{}, {'line':m,'signal':sg,'histogram':m-sg});add('STOCH',{**pp,'smoothK':3,'smoothD':3},{'k':k,'d':roll(k,np.mean,3)});add('WILLR',pp,-100*(roll(h,np.max)-c)/(roll(h,np.max)-roll(l,np.min)));add('CCI',pp,roll(tp,lambda z:(z[-1]-np.mean(z))/(.015*np.mean(np.abs(z-np.mean(z))))));add('OBV',{},np.cumsum(np.r_[0,np.sign(np.diff(c))]*v));add('ADL',{},np.cumsum(mf));add('CMF',pp,roll(mf,np.sum)/roll(v,np.sum));add('RVOL',pp,v/lag(roll(v,np.mean),1));add('SLOPE',pp,roll(c,lambda z:stats.linregress(a,z).slope));add('LSMA',pp,roll(c,lambda z:np.polyval(np.polyfit(a,z,1),p-1)));add('RSQUARED',pp,roll(c,lambda z:stats.pearsonr(a,z).statistic**2));add('RETURN_SKEW',pp,ret(stats.skew));add('RETURN_KURT',pp,ret(stats.kurtosis));add('RETURN_QUANTILE',{**pp,'q':.15},ret(lambda z:np.quantile(z,.15)));add('RETURN_GEOMEAN',pp,ret(lambda z:100*(stats.gmean(1+z/100)-1)));add('RETURN_RMS',pp,ret(lambda z:np.sqrt(np.mean(z*z))));add('SMA',{**pp,'source':'hlc3'},roll(tp,np.mean))
 fixtures.append({'seed':seed,'rows':[{'date':str(date(2025,1,1)+timedelta(days=i)),'open':float(o[i]),'high':float(h[i]),'low':float(l[i]),'close':float(c[i]),'volume':float(v[i])} for i in range(n)],'cases':cases})
(root/'tests/reference-stage65-2.json').write_text(json.dumps({'numpy':np.__version__,'scipy':scipy.__version__,'fixtures':fixtures},allow_nan=False,separators=(',',':')))
print(len(fixtures),len(fixtures[0]['cases']))
