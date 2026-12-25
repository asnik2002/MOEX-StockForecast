const fs=require('fs'),vm=require('vm'),assert=require('assert');
const s=fs.readFileSync(require('path').join(__dirname,'../dividends/ui.js'),'utf8');
// Real helper implementation, no DOM/network/financial observations fabricated in production.
const start=s.indexOf('const eventDate='),end=s.indexOf('const offline=');
const context=vm.createContext({});
vm.runInContext(s.slice(start,end)+';this.localCompanies=localCompanies',context);
const entries=[{symbol:'SBER',name:'Сбербанк',isin:'TEST',rows:[
 {record:'2024-07-11',amount:'33.3',currency:'RUB',status:'observed',source:'MOEX ISS'},
 {record:'2027-05-01',amount:'12',currency:'RUB',status:'observed',source:'MOEX ISS'},
 {record:'2028-01-01',amount:'900',status:'cancelled'}]},
 {symbol:'ZERO',rows:[{record:'2024-01-01',amount:'0',status:'observed'}]},{symbol:'EMPTY',rows:[]}];
const rows=context.localCompanies(entries,'','2026-12-25');
assert.equal(rows.length,1);assert.equal(rows[0].name,'Сбербанк');assert.equal(rows[0].count,2);
assert.equal(rows[0].lastAmount,'12');assert.equal(rows[0].nextRecord,'2027-05-01');assert.equal(rows[0].nextPayment,null);
assert.equal(context.localCompanies(entries,'TEST','2026-12-25').length,1);
assert.equal(context.localCompanies(entries,'zero','2026-12-25').length,0);
assert(s.includes("divApi('ensure'"));assert(s.includes('subtree:true'));assert(s.includes("read().catch(err=>message(err.message)).finally(tick)"));
const html=fs.readFileSync(require('path').join(__dirname,'../dist/MOEX_StockForecast_040_4_78.html'),'utf8');assert(html.includes(s));
console.log('PASS dividend discovery summary, future dates, cancellation, zero exclusion, embedded automatic mount');
