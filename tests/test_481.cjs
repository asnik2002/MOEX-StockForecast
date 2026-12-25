const fs=require('fs'),assert=require('assert'),vm=require('vm'),path=require('path');
const h=fs.readFileSync(path.join(__dirname,'../dist/MOEX_StockForecast_040_4_78.html'),'utf8');
function between(start,end){let a=h.indexOf(start);assert(a>=0);let b=h.indexOf(end,a+1);assert(b>a);return h.slice(a,b)}
const add=(d,n)=>new Date(Date.parse(d)+n*864e5).toISOString().slice(0,10);
const context=vm.createContext({add,range:(from,to)=>({from,to}),assert});
vm.runInContext(between('function mergeWindows(w)','function gaps(w,')+';const SF46Archive={add,mergeWindows};',context);
vm.runInContext(between('function sf481ForegroundPlan','function sf481Packet')+between('function sf481Reaction','async function sf481ArchiveSeries')+`
const entry={rows:[{date:'2024-01-02'},{date:'2024-01-05'}],attempts:[{from:'2024-01-01',to:'2024-01-07'}]};
assert.equal(sf481ForegroundPlan(entry,'2024-01-01','2024-01-07').length,0);
assert.equal(sf481ForegroundPlan(null,'2024-01-01','2024-01-07')[0].from,'2024-01-01');
assert.equal(sf481ForegroundPlan(entry,'2024-01-01','2024-01-09').at(-1).from,'2024-01-08');
assert.equal(sf481ForegroundPlan(entry,'2023-12-25','2024-01-07')[0].to,'2023-12-31');
const rows=[{date:'2024-01-01',close:100},{date:'2024-01-02',close:105},{date:'2024-01-03',close:110},{date:'2024-01-04',close:120},{date:'2024-01-05',close:130},{date:'2024-01-06',close:140},{date:'2024-01-07',close:150}];
assert(Math.abs(sf481Reaction(rows,'2024-01-02','Отчётность').one-10)<1e-8);
assert(Math.abs(sf481Reaction(rows,'2024-01-02','Отчётность').five-50)<1e-8);
assert.equal(sf481Reaction(rows,'2024-01-02','Дробление').one,null);
assert(sf481Anomalies(rows,7,[],'SBER').every(x=>x.reason.includes('Причина не установлена')));
assert(sf481Anomalies(rows,7,[{date:'2024-01-04',tickers:['SBER'],category:'Дробление',title:'Split'}],'SBER').some(x=>x.split));
`,context);
console.log('PASS 9 cache/returns/anomaly assertions');
