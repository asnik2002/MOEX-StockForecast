const assert=require('node:assert/strict'), D=require('../src/data-policy'), I=require('../src/data-intake');
(async()=>{let n=0;const check=(f)=>{f();n++};const reject=async(f)=>{await assert.rejects(f);n++};
const settings={dataSourceProfile:'custom',dataSourceMode:'auto',primaryDataSource:'moex'};
check(()=>assert.deepEqual(D.order(settings,['moex','file'],false,['moex','file']),['moex','file']));
check(()=>assert.deepEqual(D.order({...settings,primaryDataSource:'unknown'},['moex','file'],false,['file','moex']),['moex','file']));
check(()=>assert.deepEqual(D.order({...settings,primaryDataSource:'alor'},['moex','file'],false,['file','moex']),['moex','file']));
const p={assets:[{ticker:'ABC',currency:'USD',rows:[{date:'2025-01-01'}]}]}, m=[{currency:'USD',ticker:'FX',orientation:'BASE_PER_FOREIGN',units:1}];
const fetcher=async()=>({source:'moex',rows:[{date:'2025-01-01',open:100,close:101}]});
const original=Intl.DateTimeFormat;try{Intl.DateTimeFormat=function(){return {format:()=> '01/01/2025',formatToParts:()=>[{type:'year',value:'2025'},{type:'month',value:'01'},{type:'day',value:'01'}]}};await reject(()=>I.loadFX(p,m,1,fetcher));}finally{Intl.DateTimeFormat=original}
await reject(()=>I.loadFX(p,m,1,async()=>({source:'moex',rows:[{date:'2025-01-01',open:100,close:101,board:'A'},{date:'2025-01-02',open:100,close:101,board:'B'}]})));
console.log(JSON.stringify({passed:n,failed:0}));})().catch(e=>{console.error(e);process.exitCode=1});
