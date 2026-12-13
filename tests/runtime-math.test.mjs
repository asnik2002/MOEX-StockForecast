// New QA against the immutable inline production modules. No reconstructed source files.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';
const html=readFileSync(new URL('../app/MOEX_StockForecast_040.html',import.meta.url),'utf8');
const c=vm.createContext({});
for(const id of ['sf4-engine-source','sf4-financial-source','sf4-intake-source']){
  const match=html.match(new RegExp('<script id="'+id+'">([\\s\\S]*?)</script>'));
  assert.ok(match,id);
  vm.runInContext(match[1],c,{filename:id,timeout:5000});
}
const E=c.SF4IndicatorEngine,F=c.SF4Financial,I=c.SF4Intake;
const plain=x=>JSON.parse(JSON.stringify(x));
const near=(a,b,t=1e-8)=>assert.ok(Number.isFinite(a)&&Math.abs(a-b)<t,String(a)+' != '+b);
const rows=Array.from({length:8},(_,i)=>({open:10+i,high:11+i,low:9+i,close:10+i,volume:100}));
const series=(id,r=rows,p={period:3})=>plain(E.calculate(id,r,p).series.value);
test('SMA independent arithmetic and warmup',()=>assert.deepEqual(series('SMA'),[null,null,11,12,13,14,15,16]));
test('EMA seeded at SMA, nonlinear series',()=>{
 const r=[10,14,12,20,18].map(close=>({close,open:close,high:close+1,low:close-1,volume:100}));
 assert.deepEqual(series('EMA',r),[null,null,12,16,17]);
});
test('RSI rising, falling, flat series',()=>{
 assert.equal(series('RSI').at(-1),100);
 assert.equal(series('RSI',[...rows].reverse()).at(-1),0);
 assert.equal(series('RSI',rows.map(()=>rows[0])).at(-1),50);
});
test('ROC percent return',()=>near(series('ROC')[3],30));
test('indicator causality and invalid input',()=>{
 for(const id of ['SMA','EMA','RSI','ROC'])assert.deepEqual(series(id).slice(0,6),series(id,rows.slice(0,6)));
 assert.throws(()=>E.calculate('SMA',rows,{period:0}));
 assert.throws(()=>E.calculate('SMA',[{...rows[0],high:1}],{period:3}));
 assert.throws(()=>E.calculate('NO_SUCH_ID',rows,{}));
});
test('XIRR unique dated 10% root',()=>{
 const r=F.xirrAnalysis([{date:'2023-01-01',cash:-100},{date:'2024-01-01',cash:110}]);
 assert.equal(r.status,'unique-root');near(r.rate,.1);
});
test('XIRR ambiguity refuses root selection',()=>{
 const r=F.xirrAnalysis([{date:'2021-01-01',cash:-100},{date:'2022-01-01',cash:230},{date:'2023-01-01',cash:-132}]);
 assert.equal(r.rate,null);assert.equal(r.rootCount,2);near(r.roots[0].rate,.1);near(r.roots[1].rate,.2);
});
test('TWR excludes external contribution',()=>{
 const r=F.performance([{date:'2023-01-01',value:100,flow:0},{date:'2023-07-01',value:160,flow:50},{date:'2024-01-01',value:176,flow:0}]);
 near(r.twr,.21);
 assert.throws(()=>F.performance([{date:'2023-01-01',value:100,flow:1},{date:'2024-01-01',value:110,flow:0}]));
});
const profile={assets:[{ticker:'AAA',currency:'USD',rows:[{date:'2025-01-02'},{date:'2025-01-03'}]}],options:{base:'RUB'}};
const header='date;currency;open;close;source\n', line='2025-01-02;USD;90;91;fixture\n',next='2025-01-03;USD;91;92;fixture\n';
test('FX exact-date CSV intake',()=>{
 const r=I.parseFX(header+line+next,profile);
 assert.equal(r.data['2025-01-02'].USD.close,91);
 assert.equal(r.data['2025-01-03'].USD.open,91);
});
test('FX missing and duplicate sessions rejected',()=>{
 assert.throws(()=>I.parseFX(header+line,profile),/Missing exact FX/);
 assert.throws(()=>I.parseFX(header+line+line+next,profile),/Duplicate FX/);
});
