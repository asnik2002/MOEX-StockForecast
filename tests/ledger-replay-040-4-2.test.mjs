import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import vm from 'node:vm';
import {performance} from 'node:perf_hooks';
const dir=new URL('../dist/',import.meta.url);
const manifest=JSON.parse(readFileSync(new URL('../docs/CANDIDATE_040_4_2_MANIFEST.json',import.meta.url),'utf8'));
function load(name,expected){
 const raw=readFileSync(new URL(name,dir));
 assert.equal(createHash('sha256').update(raw).digest('hex'),expected);
 const html=raw.toString('utf8'),ctx=vm.createContext({});
 for(const id of ['sf4-financial-source','sf4-portfolio-source']){
  const match=html.match(new RegExp('<script id="'+id+'">([\\s\\S]*?)<\\/script>'));assert.ok(match,id);
  vm.runInContext(match[1],ctx,{filename:id+'.js'});
 }
 return ctx.SF4Multi;
}
const a=load('MOEX_StockForecast_040_4_1.html',manifest.parent.sha256),b=load('MOEX_StockForecast_040_4_2.html',manifest.candidate.sha256);
const plain=x=>JSON.parse(JSON.stringify(x));
const dateAt=i=>new Date(Date.parse('2025-01-01T00:00:00Z')+i*86400000).toISOString().slice(0,10);
function equal(rows,marks,base='RUB'){
 const before=JSON.stringify({rows,marks});
 const expected=plain(a.value(rows,marks,base));
 assert.deepEqual(plain(b.value(rows,marks,base)),expected);
 assert.equal(JSON.stringify({rows,marks}),before);
 for(const mark of marks)assert.deepEqual(plain(b.reconcile(rows,mark.date)),plain(a.reconcile(rows,mark.date)));
 return expected;
}
function event(i,date,type,currency,rest){return {id:'E'+i,date:dateAt(date),type,currency,...rest}}
function mixed(){return [
 event(0,0,'DEPOSIT','RUB',{amount:100000}),
 event(1,0,'FX','RUB',{amount:9000,toCurrency:'USD',toAmount:100}),
 event(2,0,'BUY','USD',{ticker:'AAA',quantity:5,price:9,fee:1}),
 event(3,1,'DEPOSIT','USD',{amount:40}),
 event(4,1,'SPLIT','USD',{ticker:'AAA',ratio:2}),
 event(5,2,'DIVIDEND_PER_SHARE','USD',{ticker:'AAA',perShare:0.5,entitledQuantity:10}),
 event(6,2,'COUPON','USD',{ticker:'AAA',amount:2}),
 event(7,2,'DIVIDEND','USD',{ticker:'AAA',amount:3}),
 event(8,3,'SELL','USD',{ticker:'AAA',quantity:3,price:6,fee:0.2}),
 event(9,3,'FEE','USD',{amount:0.5}),
 event(10,3,'TAX','USD',{amount:0.75}),
 event(11,4,'WITHDRAW','RUB',{amount:1000}),
 event(12,5,'BUY','RUB',{ticker:'BBB',quantity:4,price:300,fee:2}),
 event(13,5,'SELL','RUB',{ticker:'BBB',quantity:4,price:301,fee:1}),
 event(14,6,'FX','USD',{amount:5,toCurrency:'RUB',toAmount:450}),
 event(15,8,'DEPOSIT','RUB',{amount:7}),
];}
function marks(n){return Array.from({length:n},(_,i)=>({date:dateAt(i),prices:{'USD:AAA':i===0?9:5+i/10,'RUB:BBB':300+i},fx:{USD:90+i}}))}
test('all 11 event types, same-day order, dates, FX, fees, tax, split, future rows and complete public output',()=>equal(mixed(),marks(8)));
test('non-RUB base and exact flows',()=>{let m=marks(8).map(x=>({...x,fx:{RUB:1/x.fx.USD}}));equal(mixed(),m,'USD')});
test('skipped non-flow sessions and initial positions are equivalent',()=>equal(mixed().filter(x=>x.type!=='DEPOSIT'||x.date!==dateAt(1)),marks(8).filter((_,i)=>i!==1&&i!==2)));
test('repeated independent invocations and no mutation',()=>{let r=mixed(),m=marks(8);equal(r,m);equal(r,m);equal(r.slice(0,3),m)});
test('deterministic generated mixed portfolios, entire output and journals',()=>{
 for(let seed=1;seed<=20;seed++){
  let r=[event(0,0,'DEPOSIT','RUB',{amount:100000})];
  for(let j=1;j<20;j++){r.push(event(j*3,j,'BUY','RUB',{ticker:'BBB',quantity:1+(seed+j)%5,price:90+seed+j,fee:(j%3)/10}));r.push(event(j*3+1,j,'SELL','RUB',{ticker:'BBB',quantity:1,price:95+seed+j,fee:0.1}));r.push(event(j*3+2,j,'DIVIDEND','RUB',{ticker:'BBB',amount:(seed+j)%7+1}));}
  equal(r,marks(20));
 }
});
function rejected(rows,m,regex){let err1,err2;try{a.value(rows,m)}catch(e){err1=e.message}try{b.value(rows,m)}catch(e){err2=e.message}assert.match(err1,regex);assert.equal(err2,err1)}
test('fail-closed checks retained: missing marks, FX, duplicate rows, invalid order, negative cash, oversized workload',()=>{
 const r=mixed(),m=marks(8);
 rejected(r,m.map((x,i)=>i===2?{...x,prices:{}}:x),/Missing exact price/);
 rejected(r,m.map((x,i)=>i===2?{...x,fx:{}}:x),/Missing FX/);
 rejected([...r,r.at(-1)],m,/Invalid event metadata/);
 rejected([r[1],r[0],...r.slice(2)].map((x,i)=>i===0?{...x,date:dateAt(1)}:x),m,/Invalid event metadata/);
 rejected([event(0,0,'WITHDRAW','RUB',{amount:1})],m,/negative cash/);
 rejected(r,m.filter((_,i)=>i!==1),/Missing external flow/);
 const huge=Array.from({length:2001},(_,i)=>event(i,0,'DEPOSIT','RUB',{amount:1}));
 rejected(huge,marks(1000),/workload exceeds 2 million/);
});
test('2,000 events × 1,000 marks: exact old/new outputs and unchanged 10-second limit',()=>{
 const rows=Array.from({length:2000},(_,i)=>event(i,Math.floor(i/2),'DEPOSIT','RUB',{amount:1}));
 const ms=Array.from({length:1000},(_,i)=>({date:dateAt(i),prices:{},fx:{}}));
 const t=performance.now(),old=plain(a.value(rows,ms)),oldMs=performance.now()-t;
 const t2=performance.now(),next=b.value(rows,ms),newMs=performance.now()-t2;
 assert.equal(next.valuations.length,1000);assert.equal(next.valuations.at(-1).value,2000);assert.deepEqual(plain(next),old);
 console.log(JSON.stringify({oldMs,newMs,speedup:oldMs/newMs,limitMs:10000}));
 assert.ok(newMs<10000,'2m event-date valuation took '+newMs+'ms');
});
