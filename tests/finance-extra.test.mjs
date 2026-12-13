// Additional independently derived expectations, existing inline runtime only.
import test from 'node:test';import assert from 'node:assert/strict';import vm from 'node:vm';import {readFileSync} from 'node:fs';
const html=readFileSync(new URL('../app/MOEX_StockForecast_040.html',import.meta.url),'utf8');
const c=vm.createContext({});
for(const id of ['sf4-engine-source','sf4-formula-source','sf4-financial-source','sf4-portfolio-source','sf4-dividend-source']){
 const m=html.match(new RegExp('<script id="'+id+'">([\\s\\S]*?)</script>'));assert.ok(m,id);vm.runInContext(m[1],c,{timeout:5000,filename:id});
}
const E=c.SF4IndicatorEngine,D=c.SF4Dividend,M=c.SF4Multi;
const near=(a,b)=>assert.ok(Number.isFinite(a)&&Math.abs(a-b)<1e-8*Math.max(1,Math.abs(b)),a+' != '+b);
const rows=[10,12,11,15,15,14].map((close,i)=>({open:close,high:close+1,low:close-1,close,volume:(i+1)*100}));
const series=(id,p={})=>Array.from(E.calculate(id,rows,p).series.value);
test('WMA and population variance independent arithmetic',()=>{near(series('WMA',{period:3})[2],(10+24+33)/6);near(series('VARIANCE',{period:3})[2],2/3);near(series('STDDEV',{period:3})[2],Math.sqrt(2/3))});
test('OBV up down and flat',()=>assert.deepEqual(series('OBV'),[0,200,-100,300,300,-300]));
test('MOM and Wilder true range',()=>{near(series('MOM',{period:3})[3],5);near(series('ATR',{period:3})[2],7/3);near(series('ATR',{period:3})[3],29/9)});
test('dividend total return and ex-date evidence',()=>{
 const prices=[{date:'2025-01-01',close:100},{date:'2025-01-02',close:95}];
 const div={exDate:'2025-01-02',amount:10,currency:'RUB',knownDate:'2025-01-01',source:'fixture'};
 const r=D.totalReturn(prices,[div],{asOf:'2025-01-02'});near(r.priceReturn,-.05);near(r.totalReturn,.05);
 assert.throws(()=>D.totalReturn(prices,[{...div,knownDate:'2025-01-03'}],{asOf:'2025-01-03'}));
});
test('tax model threshold crossing and flat rate',()=>{near(D.tax(200000,{prior:2300000}),28000);near(D.tax(1000,{mode:'flat',rate:10}),100);assert.throws(()=>D.tax(-1))});
const rule={id:'fee',effectiveFrom:'2025-01-01',eventType:'BUY',currency:'RUB',ratePct:.1,fixed:2,minFee:5,maxFee:20};
const event={id:'fee1',date:'2025-01-02',type:'BUY',currency:'RUB',amount:1000,ticker:'AAA'};
test('commission floor cap and ambiguous rule rejection',()=>{near(D.calculateFeeScenario([event],[rule]).totalsByCurrency.RUB,5);near(D.calculateFeeScenario([{...event,amount:100000}],[rule]).totalsByCurrency.RUB,20);assert.throws(()=>D.calculateFeeScenario([event],[rule,{...rule,id:'other'}]),/Ambiguous/)});
test('partial-fill minimum charged once and allocated',()=>{
 const base={orderId:'o',date:'2025-01-02',side:'BUY',currency:'RUB',ticker:'AAA',price:100};
 const r=D.applyPartialFillFees([{...base,fillId:'f1',quantity:1},{...base,fillId:'f2',quantity:3}],[rule],{baseCurrency:'RUB'});
 near(r.totalsByCurrency.RUB,5);near(r.rows[0].allocatedFee,1.25);near(r.rows[1].allocatedFee,3.75);
});
test('net equity prevents dividend double-counting',()=>{
 const bt={initialCapital:1000,finalEquity:1100,startDate:'2025-01-01',endDate:'2025-01-31'};
 const divs=[{id:'d',date:'2025-01-02',currency:'RUB',type:'DIVIDEND_PER_SHARE',perShare:10,entitledQuantity:5},{id:'t',date:'2025-01-02',currency:'RUB',type:'TAX',amount:6.5}];
 const opts={baseCurrency:'RUB',accounting:{feesIncluded:false,dividendsIncluded:false,taxesIncluded:false}};
 const r=D.calculateNetInvestmentResult(bt,divs,[event],[rule],opts);near(r.netFinalEquity,1138.5);near(r.netReturn,.1385);
 assert.throws(()=>D.calculateNetInvestmentResult(bt,divs,[event],[rule],{...opts,accounting:{...opts.accounting,dividendsIncluded:true}}));
});
test('multicurrency cash valuation and missing FX fail closed',()=>{
 const ledger=[{id:'d',date:'2025-01-01',type:'DEPOSIT',currency:'RUB',amount:1000},{id:'fx',date:'2025-01-01',type:'FX',currency:'RUB',amount:900,toCurrency:'USD',toAmount:10}];
 const r=M.reconcile(ledger);near(r.cash.RUB,100);near(r.cash.USD,10);
 const marks=[{date:'2025-01-01',prices:{},fx:{USD:90}},{date:'2025-01-02',prices:{},fx:{USD:100}}];
 const val=M.value(ledger,marks,'RUB');near(val.valuations[0].value,1000);near(val.valuations[1].value,1100);
 assert.throws(()=>M.value(ledger,[marks[0],{...marks[1],fx:{}}],'RUB'),/Missing FX/);
});
