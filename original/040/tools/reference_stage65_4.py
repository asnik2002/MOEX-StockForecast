"""Generate independently calculated full-series fixtures using NumPy/SciPy. Synthetic OHLCV only.
Dev-only dependencies, not needed for HTML or Node regression."""
from pathlib import Path
import json, numpy as np, scipy
from scipy import stats, signal
from datetime import date,timedelta
root=Path(__file__).resolve().parents[1]
fixtures=[]
for seed in [654,655,656]:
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
 # Different implementations using independent NumPy window operations, SciPy filtering/ranking.
 wm=lambda z:np.average(z,weights=np.arange(1,len(z)+1))
 hl=(h+l)/2;HH=roll(h,np.max);LL=roll(l,np.min)
 e1=ema(c,p);e2=ema(e1,p);e3=ema(e2,p)
 add('DEMA',pp,2*e1-e2);add('TEMA',pp,3*e1-3*e2+e3)
 add('TMA',pp,roll(roll(c,np.mean,(p+1)//2),np.mean,p//2+1))
 add('HMA',pp,roll(2*roll(c,wm,p//2)-roll(c,wm,p),wm,round(np.sqrt(p))))
 add('ZLEMA',pp,ema(2*c-lag(c,(p-1)//2),p))
 aw=np.exp(-.5*((np.arange(p)-.85*(p-1))/(p/6))**2);add('ALMA',pp,roll(c,lambda z:np.average(z,weights=aw)))
 pp5={'period':5,'factor':.7};ev=.7;es=[ema(c,5)]
 for _ in range(5):es.append(ema(es[-1],5))
 add('T3',pp5,-ev**3*es[5]+(3*ev**2+3*ev**3)*es[4]+(-6*ev**2-3*ev-3*ev**3)*es[3]+(1+3*ev+3*ev**2+ev**3)*es[2])
 add('CMO',pp,100*roll(d,np.sum)/roll(np.abs(d),np.sum));add('APO',{},roll(c,np.mean,12)-roll(c,np.mean,26));po=100*(ema(c,12)/ema(c,26)-1);ps=ema(po,9);add('PPO',{}, {'line':po,'signal':ps,'histogram':po-ps})
 add('BOP',{},(c-o)/(h-l));add('AO',{},roll(hl,np.mean,5)-roll(hl,np.mean,34));add('TRIX',pp,100*(e3/lag(e3,1)-1));add('TSI',{},100*ema(ema(d,25),13)/ema(ema(np.abs(d),25),13))
 plus=np.r_[np.nan,np.diff(h)];minus=np.r_[np.nan,-np.diff(l)];pm=np.where((plus>minus)&(plus>0),plus,0.);mm=np.where((minus>plus)&(minus>0),minus,0.);pm[0]=mm[0]=np.nan;tr1=tr.copy();tr1[0]=np.nan
 pd=100*ema(pm,p,1/p)/ema(tr1,p,1/p);md=100*ema(mm,p,1/p)/ema(tr1,p,1/p);adx=ema(100*np.abs(pd-md)/(pd+md),p,1/p);add('DMI',pp,{'plus':pd,'minus':md,'adx':adx});add('ADXR',pp,(adx+lag(adx,p-1))/2)
 add('AROON',pp,{'up':100*roll(h,lambda z:np.argmax(z),p+1)/p,'down':100*roll(l,lambda z:np.argmin(z),p+1)/p});add('VORTEX',pp,{'plus':roll(np.abs(h-lag(l,1)),np.sum)/roll(tr1,np.sum),'minus':roll(np.abs(l-lag(h,1)),np.sum)/roll(tr1,np.sum)})
 add('CHOP',pp,100*np.log10(roll(tr,np.sum)/(HH-LL))/np.log10(p));add('DONCHIAN',pp,{'upper':HH,'lower':LL,'middle':(HH+LL)/2});ke=ema(c,p);ka=ema(tr,10,1/10);add('KELTNER',{'period':p,'atrPeriod':10,'multiplier':2},{'upper':ke+2*ka,'middle':ke,'lower':ke-2*ka});add('ENVELOPES',{'period':p,'percent':2},{'upper':mu*1.02,'middle':mu,'lower':mu*.98});add('BBW',{'period':p,'multiplier':2},400*sd/mu)
 add('HV',pp,100*np.sqrt(252)*roll(np.log(c/lag(c,1)),lambda z:np.std(z,ddof=1)));add('PARKINSON',pp,100*np.sqrt(252*roll(np.log(h/l)**2,np.mean)/(4*np.log(2))));add('GARMANKLASS',pp,100*np.sqrt(252*roll(.5*np.log(h/l)**2-(2*np.log(2)-1)*np.log(c/o)**2,np.mean)));add('ROGERSSATCHELL',pp,100*np.sqrt(252*roll(np.log(h/c)*np.log(h/o)+np.log(l/c)*np.log(l/o),np.mean)))
 add('ULCER',pp,np.sqrt(roll((100*(c/roll(c,np.max)-1))**2,np.mean)));add('ADOSC',{},ema(np.cumsum(mf),3)-ema(np.cumsum(mf),10));flow=tp*v;change=np.r_[np.nan,np.diff(tp)];fg=np.where(change>0,flow,0.);fl=np.where(change<0,flow,0.);fg[0]=fl[0]=np.nan;fs=roll(fg,np.sum);ls=roll(fl,np.sum);add('MFI',pp,100*fs/(fs+ls));add('PVT',{},np.cumsum(np.r_[0.,v[1:]*(c[1:]/c[:-1]-1)]));add('FORCE',pp,ema(d*v,p));add('VO',{},100*(roll(v,np.mean,5)/roll(v,np.mean,20)-1));add('EOM',pp,roll(np.r_[np.nan,np.diff(hl)]*(h-l)*1e8/v,np.mean));add('ROLLVWAP',pp,roll(tp*v,np.sum)/roll(v,np.sum))
 add('NVI',{},1000*np.cumprod(np.r_[1.,np.where(np.diff(v)<0,c[1:]/c[:-1],1)]));add('PVI',{},1000*np.cumprod(np.r_[1.,np.where(np.diff(v)>0,c[1:]/c[:-1],1)]));add('HIGH',pp,roll(c,np.max));add('LOW',pp,roll(c,np.min));add('RANGE',pp,roll(c,np.ptp));add('PERCENTRANK',pp,roll(c,lambda z:100*(stats.rankdata(z)[-1]-.5)/len(z)));add('SKEW',pp,roll(c,stats.skew));add('KURT',pp,roll(c,stats.kurtosis));add('DRAWDOWN',{},100*(c/np.maximum.accumulate(c)-1));add('EFFICIENCY',pp,np.abs(c-lag(c,p))/roll(np.abs(d),np.sum));add('MAD',pp,roll(c,lambda z:np.mean(np.abs(z-np.mean(z)))));add('IQR',pp,roll(c,stats.iqr));add('GEOMEAN',pp,roll(c,stats.gmean));add('VOLCONCENTRATION',pp,roll(v,lambda z:np.dot(z,z)/np.sum(z)**2))
 # STAGE65.7 extension: ten additional independently derived core indicators.
 pcore=17
 add('SMA',{'period':pcore,'source':'close'},roll(c,np.mean,pcore))
 add('WMA',{'period':pcore,'source':'close'},roll(c,wm,pcore))
 add('VWMA',{'period':pcore,'source':'close'},roll(c*v,np.sum,pcore)/roll(v,np.sum,pcore))
 add('MOM',{'period':pcore,'source':'close'},c-lag(c,pcore))
 add('ROC',{'period':pcore,'source':'close'},100*(c/lag(c,pcore)-1))
 hh=roll(h,np.max,pcore);ll=roll(l,np.min,pcore)
 add('WILLR',{'period':pcore},-100*(hh-c)/(hh-ll))
 typical=(h+l+c)/3
 add('CCI',{'period':pcore,'constant':0.015},roll(typical,lambda z:(z[-1]-np.mean(z))/(.015*np.mean(np.abs(z-np.mean(z)))),pcore))
 obv=np.cumsum(np.r_[0.,np.sign(np.diff(c))*v[1:]])
 add('OBV',{},obv)
 mid=roll(c,np.mean,20);sigma=roll(c,np.std,20)
 add('BBANDS',{'period':20,'multiplier':2,'source':'close'},{'upper':mid+2*sigma,'middle':mid,'lower':mid-2*sigma})
 money_flow=np.where(h!=l,(2*c-h-l)/(h-l)*v,0.)
 add('CMF',{'period':pcore},roll(money_flow,np.sum,pcore)/roll(v,np.sum,pcore))
 # STAGE65.7 037 extension: twenty-one more independently specified series.
 sma=lambda a,n:roll(a,np.mean,n)
 def rolling_median(a,n): return roll(a,lambda z:np.median(z),n)
 def regression_stats(z):
  ix=np.arange(len(z),dtype=float);m=float(np.mean(z));den=float(np.sum((ix-np.mean(ix))**2));cov=float(np.sum((ix-np.mean(ix))*(z-m)));ss=float(np.sum((z-m)**2));slope=cov/den if den else np.nan;return slope,m+slope*np.mean(ix),(cov**2/(den*ss) if den and ss else np.nan)
 def rma_ref(a,n): return ema(a,n,1/n)
 def rsi_ref(a,n):
  delta=np.r_[np.nan,np.diff(a)];g=rma_ref(np.where(np.isfinite(delta),np.maximum(delta,0),np.nan),n);loss=rma_ref(np.where(np.isfinite(delta),np.maximum(-delta,0),np.nan),n);out=np.full(len(a),np.nan)
  for i,(u,z) in enumerate(zip(g,loss)):
   if np.isfinite(u) and np.isfinite(z):out[i]=50 if u==0 and z==0 else 100 if z==0 else 100-100/(1+u/z)
  return out
 add('RMA',{'period':17,'source':'close'},rma_ref(c,17))
 add('MEDIAN',{'period':17,'source':'close'},rolling_median(c,17))
 add('LSMA',{'period':17,'source':'close'},roll(c,lambda z:regression_stats(z)[1],17))
 add('SLOPE',{'period':17,'source':'close'},roll(c,lambda z:regression_stats(z)[0],17))
 add('RSQUARED',{'period':17,'source':'close'},roll(c,lambda z:regression_stats(z)[2],17))
 add('RSI',{'period':14,'source':'close'},rsi_ref(c,14))
 tr_ref=np.maximum.reduce([h-l,np.abs(h-np.r_[c[0],c[:-1]]),np.abs(l-np.r_[c[0],c[:-1]])]);tr_ref[0]=h[0]-l[0]
 add('TR',{},tr_ref)
 atr_ref=rma_ref(tr_ref,14);add('ATR',{'period':14},atr_ref);add('NATR',{'period':14},100*atr_ref/c)
 hh14=roll(h,np.max,14);ll14=roll(l,np.min,14);rawk=np.full(n,np.nan);den=hh14-ll14;valid=np.isfinite(den);rawk[valid]=np.where(den[valid]==0,50,100*(c[valid]-ll14[valid])/den[valid]);k=sma(rawk,3);dd=sma(k,3);add('STOCH',{'period':14,'smoothK':3,'smoothD':3},{'k':k,'d':dd})
 rs=rsi_ref(c,14);rhi=roll(rs,np.max,14);rlo=roll(rs,np.min,14);rden=rhi-rlo;rk=np.full(n,np.nan);rv=np.isfinite(rden);rk[rv]=np.where(rden[rv]==0,50,100*(rs[rv]-rlo[rv])/rden[rv]);rsk=sma(rk,3);add('STOCHRSI',{'rsiPeriod':14,'period':14,'smoothK':3,'smoothD':3},{'k':rsk,'d':sma(rsk,3)})
 mid20=roll(c,np.mean,20);sd20=roll(c,np.std,20);pbden=4*sd20;pb=np.full(n,np.nan);pv=np.isfinite(pbden)&(pbden!=0);pb[pv]=(c[pv]-(mid20[pv]-2*sd20[pv]))/pbden[pv];add('PERCENTB',{'period':20,'multiplier':2,'source':'close'},pb)
 add('STDDEV',{'period':20,'source':'close'},sd20);add('VARIANCE',{'period':20,'source':'close'},sd20**2);zs=np.full(n,np.nan);zv=np.isfinite(sd20)&(sd20!=0);zs[zv]=(c[zv]-mid20[zv])/sd20[zv];add('ZSCORE',{'period':20,'source':'close'},zs)
 mfmult=np.divide(2*c-h-l,h-l,out=np.zeros(n),where=(h-l)!=0);add('ADL',{},np.cumsum(mfmult*v))
 vbase=lag(roll(v,np.mean,20),1);rvol=np.divide(v,vbase,out=np.full(n,np.nan),where=np.isfinite(vbase)&(vbase!=0));add('RVOL',{'period':20},rvol)
 add('VOLUMEROC',{'period':12},100*(v/lag(v,12)-1))
 add('MEDABSDEV',{'period':20,'source':'close'},roll(c,lambda z:np.median(np.abs(z-np.median(z))),20))
 rz=np.full(n,np.nan)
 for i in range(29,n):
  z=c[i-29:i+1];med=np.median(z);mad=np.median(np.abs(z-med))*1.4826
  if mad:rz[i]=(z[-1]-med)/mad
 add('ROBUSTZ',{'period':30,'scale':1.4826,'source':'close'},rz)
 def maxdd_window(z):
  peak=z[0];dd=0.
  for value in z:
   peak=max(peak,value);dd=min(dd,100*(value/peak-1))
  return dd
 add('MAXDD_WINDOW',{'period':60,'source':'close'},roll(c,maxdd_window,60))
 # STAGE65.7 038 extension: twenty more independent NumPy/SciPy full-series references.
 add('EMA',{'period':20,'source':'close'},ema(c,20))
 add('LOGRET',{'period':1,'source':'close'},100*np.log(c/lag(c,1)))
 dh=np.r_[np.nan,np.diff(h)];dl=np.r_[np.nan,np.diff(l)];dm_up=roll(np.maximum(dh,0),np.mean,14);dm_down=roll(np.maximum(-dl,0),np.mean,14)
 add('DEMARKER',{'period':14},np.divide(dm_up,dm_up+dm_down,out=np.full(n,np.nan),where=np.isfinite(dm_up+dm_down)&((dm_up+dm_down)!=0)))
 add('DPO',{'period':20,'source':'close'},lag(c,11)-roll(c,np.mean,20))
 add('CV',{'period':20,'source':'close'},100*roll(c,np.std,20)/np.abs(roll(c,np.mean,20)))
 returns=np.r_[np.nan,100*(c[1:]/c[:-1]-1)]
 add('DOWNSIDEDEV',{'period':20,'target':0,'annualBars':252},roll(returns,lambda z:np.sqrt(252*np.mean(np.minimum(0,z)**2)),20))
 add('CANDLE_GAP_ABS_MEAN',{'period':20},roll(100*np.abs(o/lag(c,1)-1),np.mean,20))
 def entropy(z):
  total=np.sum(z)
  if not total:return np.nan
  probs=z/total
  return -np.sum([q*np.log2(q) for q in probs if q>0])
 add('VOLUME_ENTROPY',{'period':20},roll(v,entropy,20))
 add('VOLUME_WEIGHTED_RANGE',{'period':20},roll((h-l)*v,np.sum,20)/roll(v,np.sum,20))
 add('HIGHEST_BAR_AGE',{'period':20,'source':'close'},roll(c,lambda z:len(z)-1-np.where(z==np.max(z))[0][-1],20))
 add('LOWEST_BAR_AGE',{'period':20,'source':'close'},roll(c,lambda z:len(z)-1-np.where(z==np.min(z))[0][-1],20))
 def forecast_last(z):
  slope,fit,_=regression_stats(z);return fit+slope
 add('PRICE_LINEAR_FORECAST',{'period':20,'source':'close','ahead':1},roll(c,forecast_last,20))
 def intercept_first(z):
  slope,fit,_=regression_stats(z);return fit-slope*(len(z)-1)
 add('PRICE_REGRESSION_INTERCEPT',{'period':20,'source':'close'},roll(c,intercept_first,20))
 def resid_se(z):
  slope,fit,_=regression_stats(z);center=np.mean(z);return np.sqrt(np.sum([(z[i]-(center+slope*(i-(len(z)-1)/2)))**2 for i in range(len(z))])/(len(z)-2))
 add('PRICE_REGRESSION_RESID_SE',{'period':20,'source':'close'},roll(c,resid_se,20))
 add('PRICE_ROLL_TRAPEZOID',{'period':20,'source':'close'},roll(c,lambda z:(np.sum(z)-(z[0]+z[-1])/2)/(len(z)-1),20))
 add('PRICE_SINE_WEIGHTED',{'period':20,'source':'close'},roll(c,lambda z:np.sum(z*np.sin(np.pi*(np.arange(len(z))+1)/(len(z)+1)))/np.sum(np.sin(np.pi*(np.arange(len(z))+1)/(len(z)+1))),20))
 add('RETURN_QUANTILE',{'period':30,'q':.05,'source':'close'},roll(returns,lambda z:np.quantile(z,.05,method='linear'),30))
 add('VOLUME_HERFINDAHL',{'period':20},roll(v,lambda z:np.sum((z/np.sum(z))**2) if np.sum(z) else np.nan,20))
 dclose=np.r_[np.nan,np.diff(c)];upvol=np.where(dclose>0,v,0.);downvol=np.where(dclose<0,v,0.);upvol[0]=downvol[0]=np.nan
 up_sum=roll(upvol,np.sum,20);down_sum=roll(downvol,np.sum,20)
 add('VOLUME_UP_DOWN_RATIO',{'period':20},np.divide(up_sum,down_sum,out=np.full(n,np.nan),where=down_sum!=0))
 add('RETURN_INTERDECILE',{'period':30,'source':'close'},roll(returns,lambda z:np.quantile(z,.9,method='linear')-np.quantile(z,.1,method='linear'),30))
 add('RETURN_GEARY',{'period':30,'source':'close'},roll(returns,lambda z:np.mean(np.abs(z-np.mean(z)))/np.std(z) if np.std(z) else np.nan,30))
 add('PRICE_QUANTILE_ASYMMETRY',{'period':30,'q':.25,'source':'close'},roll(c,lambda z:(np.quantile(z,.25)+np.quantile(z,.75)-2*np.median(z))/(np.quantile(z,.75)-np.quantile(z,.25)) if np.quantile(z,.75)>np.quantile(z,.25) else np.nan,30))

 # STAGE65.7 039 extension: eighteen additional independent NumPy/SciPy references.
 # All calculations use rolling windows and explicit population/sample conventions.
 p20=20
 retpct=100*(c/lag(c,1)-1)
 logret=np.log(c/lag(c,1))
 add('PRICE_ROLL_MIDRANGE',{'period':20,'source':'close'},roll(c,lambda z:(np.min(z)+np.max(z))/2,20))
 add('RETURN_GEOMEAN',{'period':20,'source':'close'},100*np.expm1(roll(logret,np.mean,20)))
 add('RETURN_RMS',{'period':20,'source':'close'},roll(retpct,lambda z:np.sqrt(np.mean(z*z)),20))
 add('RETURN_SIGN_ENTROPY3',{'period':20,'threshold':.05,'source':'close'},roll(retpct,lambda z:-sum((n/len(z))*np.log2(n/len(z)) for n in [np.sum(z<-.05),np.sum(np.abs(z)<=.05),np.sum(z>.05)] if n),20))
 delta_v=np.r_[np.nan,np.diff(v)]
 add('VOLUME_CHANGE_RMS',{'period':20},roll(delta_v,lambda z:np.sqrt(np.mean(z*z)),20))
 pct_v=100*(v/lag(v,1)-1)
 add('VOLUME_PRICE_CHANGE_COV',{'period':20},roll(np.arange(n,dtype=float),lambda z:np.nan,20) if False else np.r_[np.full(20,np.nan),np.array([np.mean((retpct[i-19:i+1]-np.mean(retpct[i-19:i+1]))*(pct_v[i-19:i+1]-np.mean(pct_v[i-19:i+1]))) for i in range(20,n)])])
 rng=h-l
 def corr_pop(a,b):
  ma=np.mean(a);mb=np.mean(b);sa=np.std(a);sb=np.std(b);return np.mean((a-ma)*(b-mb))/(sa*sb) if sa and sb else np.nan
 add('VOLUME_RANGE_CORR',{'period':20},np.r_[np.full(19,np.nan),np.array([corr_pop(v[i-19:i+1],rng[i-19:i+1]) for i in range(19,n)])])
 add('PRICE_LOG_ACCEL',{'period':5,'source':'close'},np.log(c)-2*lag(np.log(c),5)+lag(np.log(c),10))
 add('RETURN_SIGN_TRANSITION',{'period':20,'source':'close'},roll(retpct,lambda z:100*np.mean(np.sign(z[1:])!=np.sign(z[:-1])),20))
 add('RETURN_MAX_ABS',{'period':20,'source':'close'},roll(np.abs(retpct),np.max,20))
 add('RETURN_MEAN_SE',{'period':30,'source':'close'},roll(retpct,lambda z:np.std(z,ddof=0)/np.sqrt(len(z)-1),30))
 prevc=lag(c,1);tr39=np.maximum.reduce([h-l,np.abs(h-prevc),np.abs(l-prevc)]);tr39[0]=h[0]-l[0]
 gapshare=np.divide(tr39-(h-l),tr39,out=np.zeros(n),where=tr39!=0)
 add('CANDLE_TRUE_RANGE_GAP_SHARE',{'period':20},roll(gapshare,np.mean,20))
 close_loc=np.divide(2*c-h-l,h-l,out=np.zeros(n),where=(h-l)!=0)
 add('CANDLE_CLOSE_LOCATION',{'period':20},roll(close_loc,np.mean,20))
 open_loc=np.divide(2*o-h-l,h-l,out=np.zeros(n),where=(h-l)!=0)
 add('CANDLE_OPEN_LOCATION',{'period':20},roll(open_loc,np.mean,20))
 add('VOLUME_EFFECTIVE_BARS',{'period':20},roll(v,lambda z:np.sum(z)**2/np.sum(z*z) if np.sum(z*z) else np.nan,20))
 add('VOLUME_ROLL_CV',{'period':20},roll(v,lambda z:np.std(z)/np.mean(z) if np.mean(z) else np.nan,20))
 add('VOLUME_MEDIAN_RATIO',{'period':20},np.divide(v,roll(v,np.median,20),out=np.full(n,np.nan),where=roll(v,np.median,20)!=0))
 ranges=h-l;prior_mean=lag(roll(ranges,np.mean,20),1)
 add('RANGE_EXPANSION_RATIO',{'period':20},np.divide(ranges,prior_mean,out=np.full(n,np.nan),where=prior_mean>0))
 # STAGE65.7 040 extension: thirty additional independent full-series references.
 # Defaults and edge behavior are matched explicitly to the catalogue specification.
 p20=20; ret20=100*(c/lag(c,1)-1); delta_close=np.r_[np.nan,np.diff(c)]
 def slope_intercept(z):
  ix=np.arange(len(z),dtype=float);xm=np.mean(ix);ym=np.mean(z);sxx=np.sum((ix-xm)**2);sl=np.sum((ix-xm)*(z-ym))/sxx if sxx else 0.;return sl,ym-sl*xm
 def rolling_pair_ref(a,b,p,fn):
  out=np.full(len(a),np.nan)
  for i in range(p-1,len(a)):
   aa=a[i-p+1:i+1];bb=b[i-p+1:i+1]
   if np.isfinite(aa).all() and np.isfinite(bb).all():out[i]=fn(aa,bb)
  return out
 add('DRAWDOWN_WINDOW',{'period':60,'source':'close'},np.r_[np.full(59,np.nan),np.array([100*(c[i]/np.max(c[i-59:i+1])-1) for i in range(59,n)])])
 def gainloss(z):
  up=np.sum(np.maximum(z,0));dn=np.sum(np.maximum(-z,0));return up/dn if dn else np.nan
 add('GAINLOSS',{'period':20,'source':'close'},roll(delta_close,gainloss,20))
 def gini(z):
  a=np.sort(z);total=np.sum(a);return np.sum((2*np.arange(1,len(a)+1)-len(a)-1)*a)/(len(a)*total) if total else np.nan
 add('VOLUME_GINI',{'period':20},roll(v,gini,20))
 upv=np.r_[np.nan,np.where(c[1:]>c[:-1],v[1:],0.)];obs_v=np.r_[np.nan,v[1:]]
 add('VOLUME_UP_SHARE',{'period':20},100*np.divide(roll(upv,np.sum,20),roll(obs_v,np.sum,20),out=np.full(n,np.nan),where=roll(obs_v,np.sum,20)!=0))
 dry=np.r_[np.nan,100*(v[1:]<.8*v[:-1]).astype(float)]
 add('VOLUME_DRYUP_FREQ',{'period':20,'factor':.8},roll(dry,np.mean,20))
 vmean=roll(v,np.mean,20);vsd=roll(v,np.std,20)
 add('VOLZ',{'period':20},np.divide(v-vmean,vsd,out=np.full(n,np.nan),where=vsd!=0))
 add('VOLUMETREND',{'period':20},roll(v,lambda z:slope_intercept(z)[0],20))
 add('VOLUMEIMPULSE',{'period':14},ema((c-o)*v,14))
 add('RETURN_MAX_GAIN',{'period':20,'source':'close'},roll(ret20,np.max,20))
 add('RETURN_MAX_LOSS',{'period':20,'source':'close'},roll(ret20,np.min,20))
 add('RETURN_MEAN',{'period':20,'source':'close'},roll(ret20,np.mean,20))
 add('RETURN_AVG_GAIN',{'period':20,'source':'close'},roll(ret20,lambda z:np.mean(z[z>0]) if np.any(z>0) else np.nan,20))
 add('RETURN_AVG_LOSS',{'period':20,'source':'close'},roll(ret20,lambda z:np.mean(z[z<0]) if np.any(z<0) else np.nan,20))
 def longest(z,positive):
  best=run=0
  for value in z:
   run=run+1 if (value>0 if positive else value<0) else 0;best=max(best,run)
  return best
 add('RETURN_LONGEST_UP',{'period':20,'source':'close'},roll(ret20,lambda z:longest(z,True),20))
 add('RETURN_LONGEST_DOWN',{'period':20,'source':'close'},roll(ret20,lambda z:longest(z,False),20))
 def abbe(z):
  den=2*np.sum((z-np.mean(z))**2);return np.sum(np.diff(z)**2)/den if den else np.nan
 add('RETURN_ABBE',{'period':30,'source':'close'},roll(ret20,abbe,30))
 add('RETURN_ZERO_FREQ',{'period':20,'epsilon':.1,'source':'close'},roll(ret20,lambda z:100*np.mean(np.abs(z)<=.1),20))
 add('PRICE_LOG_SLOPE',{'period':20,'source':'close'},roll(np.log(c),lambda z:slope_intercept(z)[0],20))
 def ols_se(z):
  sl,it=slope_intercept(z);ix=np.arange(len(z),dtype=float);e=z-(it+sl*ix);sxx=np.sum((ix-np.mean(ix))**2);return np.sqrt(np.sum(e*e)/(len(z)-2)/sxx)
 add('PRICE_OLS_SE',{'period':30,'source':'close'},roll(c,ols_se,30))
 def durbin_watson(z):
  sl,it=slope_intercept(z);ix=np.arange(len(z),dtype=float);e=z-(it+sl*ix);den=np.sum(e*e);return np.sum(np.diff(e)**2)/den if den else np.nan
 add('PRICE_DURBIN_WATSON',{'period':30,'source':'close'},roll(c,durbin_watson,30))
 body=np.divide(c-o,h-l,out=np.zeros(n),where=(h-l)!=0)
 add('CANDLE_CLOSE_TO_OPEN_RANGE',{'period':14},roll(body,np.mean,14))
 upper=np.divide(h-np.maximum(c,o),h-l,out=np.zeros(n),where=(h-l)!=0)*100
 lower=np.divide(np.minimum(c,o)-l,h-l,out=np.zeros(n),where=(h-l)!=0)*100
 add('CANDLE_UPPER_SHADOW',{'period':20},roll(upper,np.mean,20))
 add('CANDLE_LOWER_SHADOW',{'period':20},roll(lower,np.mean,20))
 wick=np.divide(c+o-h-l,h-l,out=np.zeros(n),where=(h-l)!=0)*100
 add('CANDLE_WICK_BALANCE',{'period':20},roll(wick,np.mean,20))
 def volume_weighted_variance(xw,vw):
  total=np.sum(vw)
  if not total:return np.nan
  meanx=np.sum(xw*vw)/total;return np.sum(vw*(xw-meanx)**2)/total
 add('VOLUME_WEIGHTED_VARIANCE',{'period':20,'source':'close'},rolling_pair_ref(c,v,20,volume_weighted_variance))
 absret=np.abs(ret20);lag_abs=lag(absret,1)
 def corr_pair(a,b):
  sa=np.std(a);sb=np.std(b);return np.mean((a-np.mean(a))*(b-np.mean(b)))/(sa*sb) if sa and sb else np.nan
 add('RETURN_ABS_LAG_CORR',{'period':30,'lag':1,'source':'close'},rolling_pair_ref(absret,lag_abs,30,corr_pair))
 sqret=ret20**2;lag_sq=lag(sqret,1)
 add('RETURN_SQUARED_LAG_CORR',{'period':30,'lag':1,'source':'close'},rolling_pair_ref(sqret,lag_sq,30,corr_pair))
 add('PRICE_MEAN_ABS_CHANGE',{'period':20,'source':'close'},roll(np.abs(delta_close),np.mean,20))
 def serial_sign(z):
  pairs=[(z[i],z[i-1]) for i in range(1,len(z)) if z[i]!=0 and z[i-1]!=0]
  return 100*np.mean([np.sign(a)==np.sign(b) for a,b in pairs]) if pairs else np.nan
 add('RETURN_SERIAL_SIGN',{'period':20,'source':'close'},roll(delta_close,serial_sign,20))
 add('RETURN_HIT_RATE',{'period':20,'threshold':1,'source':'close'},roll(ret20,lambda z:100*np.mean(z>=1),20))
 fixtures.append({'seed':seed,'rows':[{'date':str(date(2025,1,1)+timedelta(days=i)),'open':float(o[i]),'high':float(h[i]),'low':float(l[i]),'close':float(c[i]),'volume':float(v[i])} for i in range(n)],'cases':cases})
(root/'tests/reference-stage65-4.json').write_text(json.dumps({'numpy':np.__version__,'scipy':scipy.__version__,'fixtures':fixtures},allow_nan=False,separators=(',',':')))
print(len(fixtures),len(fixtures[0]['cases']))
