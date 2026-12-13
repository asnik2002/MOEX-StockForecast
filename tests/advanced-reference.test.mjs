// New independent synthetic fixtures; not recovered original QA.
import test from 'node:test';import assert from 'node:assert/strict';import vm from 'node:vm';import {readFileSync} from 'node:fs';
const html=readFileSync(new URL('../app/MOEX_StockForecast_040.html',import.meta.url),'utf8'),c=vm.createContext({});
for(const id of ['sf4-engine-source','sf4-formula-source','sf4-evidence-source']){const m=html.match(new RegExp('<script id="'+id+'">([\\s\\S]*?)</script>'));assert.ok(m,id);vm.runInContext(m[1],c,{timeout:5000});}
const E=c.SF4Evidence,I=c.SF4IndicatorEngine;
const rows=(n,fn)=>Array.from({length:n},(_,i)=>{const close=fn(i);return {date:new Date(Date.UTC(2024,0,i+1)).toISOString().slice(0,10),open:close,high:close+2,low:close-2,close,volume:100+i}});
const near=(a,b,t=1e-8)=>assert.ok(Number.isFinite(a)&&Math.abs(a-b)<=t*Math.max(1,Math.abs(b)),a+' != '+b);
const options={trainBars:60,horizon:7,localBars:20,season:5,step:3,maxOrigins:60};
test('seasonal naive and seasonal drift on an exact five-session cycle',()=>{const cycle=[0,.02,-.01,.03,-.02],f=i=>100*Math.exp(.005*i+cycle[i%5]),r=rows(60,f);near(E.predict('seasonalNaive',r,options),f(56));near(E.predict('seasonalDrift',r,options),f(66));});
test('robust local, kernel, Huber, alpha-beta trends on an exact log-linear series',()=>{const f=i=>100*Math.exp(.007*i),r=rows(60,f);for(const id of ['localTrend','theilSen','huberTrend','alphaBeta','kernelTrend'])near(E.predict(id,r,options),f(66));});
test('constant returns: ridge AR, analog and direct ridge independent expected continuation',()=>{const f=i=>100*1.004**i,r=rows(60,f);for(const id of ['arRidge','knnAnalog','directRidge'])near(E.predict(id,r,options),f(66));});
test('mean reversion and damped momentum closed form',()=>{const r=rows(60,i=>100*Math.exp(.004*i)),y=r.map(x=>Math.log(x.close)),m=y.reduce((a,b)=>a+b,0)/y.length,last=y.at(-1);near(E.predict('meanrev',r,{...options,halfLife:7}),Math.exp((m+last)/2));near(E.predict('dampedMomentum',r,{...options,phi:.8}),Math.exp(last+.004*Array.from({length:7},(_,i)=>.8**(i+1)).reduce((a,b)=>a+b,0)));});
test('Kalman level of a constant signal',()=>{near(E.predict('kalmanLevel',rows(60,()=>120),options),120);});
test('all registered models on a constant series produce finite positive equal prices',()=>{const r=rows(60,()=>120);for(const {id} of E.registry)near(E.predict(id,r,options),120,1e-6);});
test('rolling HLC3 volume-weighted price and prefix independence',()=>{const r=rows(8,i=>100+i*i),v=I.calculate('ROLLVWAP',r,{period:3}).series.value;assert.equal(v[0],null);assert.equal(v[1],null);for(let i=2;i<r.length;i++){const w=r.slice(i-2,i+1);near(v[i],w.reduce((n,x)=>n+(x.high+x.low+x.close)/3*x.volume,0)/w.reduce((n,x)=>n+x.volume,0))}const p=I.calculate('ROLLVWAP',r.slice(0,5),{period:3}).series.value;assert.deepEqual(Array.from(v.slice(0,5)),Array.from(p));});
