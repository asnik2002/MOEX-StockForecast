const assert=require('node:assert/strict'),fs=require('node:fs'),E=require('../src/indicator-engine.js');
let count=0, failures=[];const test=(n,f)=>{try{f();count++}catch(e){failures.push({name:n,error:e.message})}};
const rows=Array.from({length:320},(_,i)=>{let c=100+i*.08+Math.sin(i*.21)*8, o=c+Math.sin(i*.49)*.8;return{date:new Date(Date.UTC(2025,0,1+i)).toISOString().slice(0,10),open:o,high:Math.max(c,o)+1,low:Math.min(c,o)-1,close:c,volume:1000+i*3+Math.round(200*Math.sin(i*.32))}});
const close=(a,b,t=1e-9)=>{assert.ok(Math.abs(a-b)<=t*Math.max(1,Math.abs(b)),`${a} != ${b}`)};
for(const d of E.list()){
 test(d.id+' default output',()=>{const r=E.calculate(d.id,rows);assert.equal(r.status,'ok');for(const k of d.output){assert.equal(r.series[k].length,rows.length);assert.ok(r.series[k].some(Number.isFinite));assert.ok(r.series[k].every(x=>x===null||Number.isFinite(x)))}});
 test(d.id+' prefix causality',()=>{let a=E.calculate(d.id,rows),b=E.calculate(d.id,rows.slice(0,180));for(const k of d.output)assert.deepEqual(a.series[k].slice(0,180),b.series[k])});
 test(d.id+' empty',()=>{let r=E.calculate(d.id,[]);assert.equal(r.status,'insufficient');for(const a of Object.values(r.series))assert.equal(a.length,0)});
 test(d.id+' one bar',()=>{const r=E.calculate(d.id,rows.slice(0,1));for(const a of Object.values(r.series)){assert.equal(a.length,1);assert.ok(a[0]===null||Number.isFinite(a[0]))}});
 test(d.id+' flat',()=>{let r=E.calculate(d.id,rows.map(x=>({...x,open:100,high:100,low:100,close:100,volume:0})));for(const a of Object.values(r.series))assert.ok(a.every(v=>v===null||Number.isFinite(v)))});
 test(d.id+' rejects unknown parameter',()=>assert.throws(()=>E.calculate(d.id,rows,{bogus:1})));
 test(d.id+' parameter bounds',()=>{for(const [k,p] of Object.entries(d.parameters)){if(p.type==='enum'){assert.throws(()=>E.calculate(d.id,rows,{[k]:'__invalid'}));continue}assert.throws(()=>E.calculate(d.id,rows,{[k]:p.max+1}));assert.throws(()=>E.calculate(d.id,rows,{[k]:p.min-1}));}});
 test(d.id+' missing required data',()=>{let r=rows.map(x=>({...x}));const k=d.inputs[0]==='source'?'close':d.inputs[0];delete r[1][k];assert.throws(()=>E.calculate(d.id,r))});
}
const small=[1,2,3,4,5].map((close,i)=>({close,open:close,high:close+1,low:close,volume:i+1}));
test('SMA reference',()=>assert.deepEqual(E.calculate('SMA',small,{period:3}).series.value,[null,null,2,3,4]));
test('EMA reference',()=>assert.deepEqual(E.calculate('EMA',small,{period:3}).series.value,[null,null,2,3,4]));
test('WMA reference',()=>close(E.calculate('WMA',small,{period:3}).series.value[2],14/6));
test('RSI monotone',()=>assert.equal(E.calculate('RSI',small,{period:2}).series.value[2],100));
test('ATR reference',()=>assert.deepEqual(E.calculate('ATR',small,{period:2}).series.value,[null,1.5,1.75,1.875,1.9375]));
test('OBV reference',()=>assert.deepEqual(E.calculate('OBV',small).series.value,[0,2,5,9,14]));
test('ROC reference',()=>close(E.calculate('ROC',small,{period:2}).series.value[4],(5/3-1)*100));
test('MACD invalid ordering',()=>assert.throws(()=>E.calculate('MACD',rows,{fast:50,slow:10})));
test('BBands reference',()=>close(E.calculate('BBANDS',small,{period:3,multiplier:2}).series.upper[2],2+2*Math.sqrt(2/3)));
test('Donchian reference',()=>assert.deepEqual(E.calculate('DONCHIAN',small,{period:2}).series.upper,[null,3,4,5,6]));
test('VWMA reference',()=>close(E.calculate('VWMA',small,{period:3}).series.value[2],14/6));
test('reject bad OHLC',()=>assert.throws(()=>E.calculate('ATR',[{high:1,low:2,close:1.5}])));
const report={indicators:E.list().length,passed:count,failed:failures.length,failures,scope:'Synthetic fixture, causality, invalid parameters, missing input, independent hand-calculated reference for selected indicators. No third-party mathematical certification.'};fs.writeFileSync(__dirname+'/../reports/UNIT_REPORT.json',JSON.stringify(report,null,2));fs.writeFileSync(__dirname+'/../registry/indicators.json',JSON.stringify(E.list(),null,2));console.log(JSON.stringify(report,null,2));if(failures.length)process.exitCode=1;
