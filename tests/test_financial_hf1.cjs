const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict'),{test}=require('node:test');
const html=fs.readFileSync(path.join(__dirname,'../dist/MOEX_StockForecast_040_4_78.html'),'utf8');
const c=vm.createContext({console,TextEncoder,TextDecoder,URL});
for(const id of ['sf4-engine-source','sf4-formula-source','sf4-evidence-source','sf4-financial-source','sf4-portfolio-source']){
 const src=html.match(new RegExp('<script id="'+id+'">([\\s\\S]*?)</script>'))[1];vm.runInContext(src,c);
}
const near=(a,b)=>assert.ok(Math.abs(a-b)<1e-7, a+' != '+b);
test('golden TWR and XIRR one ACT/365F year',()=>{const r=c.SF4Financial.performance([{date:'2023-01-01',value:100,flow:0},{date:'2024-01-01',value:110,flow:0}]);near(r.twr,.1);near(r.xirr,.1);});
test('golden TWR removes contribution',()=>{const r=c.SF4Financial.performance([{date:'2023-01-01',value:100,flow:0},{date:'2023-07-01',value:160,flow:50},{date:'2024-01-01',value:176,flow:0}]);near(r.twr,.21);});
test('golden next-open execution avoids same-bar signal',()=>{const rows=[{date:'2024-01-01',open:10,close:20},{date:'2024-01-02',open:25,close:30},{date:'2024-01-03',open:40,close:50}];const r=c.SF4Formula.simulate([1,-1,1],rows,{capital:100,fee:0,slippage:0});assert.equal(r.orders.length,2);assert.equal(r.orders[0].index,1);assert.equal(r.orders[0].quantity,4);assert.equal(r.orders[1].index,2);near(r.cash,160);near(r.returnPct,60);});
test('forecast golden flat 100 and deterministic geometric trend',()=>{
 const seq=rate=>Array.from({length:60},(_,i)=>{const close=100*Math.pow(rate,i);return {date:new Date(Date.UTC(2023,0,i+1)).toISOString().slice(0,10),open:close,high:close,low:close,close,volume:100}});
 const flat=seq(1),trend=seq(1.01),o={trainBars:30,horizon:5};
 for(const id of ['naive','drift','logtrend','meanrev','medianDrift'])near(c.SF4Evidence.predict(id,flat,o),100);
 near(c.SF4Evidence.predict('drift',trend,o),100*Math.pow(1.01,64));
 near(c.SF4Evidence.predict('logtrend',trend,o),100*Math.pow(1.01,64));
});
