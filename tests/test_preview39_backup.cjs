const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const html=fs.readFileSync(require('node:path').join(__dirname,'../dist/MOEX_StockForecast_040_4_78.html'),'utf8');
function fixture(){
 const data=new Map([['a','old']]);
 let fail=null;
 const localStorage={getItem:k=>data.get(k)??null,removeItem:k=>data.delete(k),setItem:(k,v)=>{if(k===fail){fail=null;throw Error('injected failure')}data.set(k,v)}};
 const ctx=vm.createContext({localStorage});
 const start=html.indexOf('function restoreBackupAux('),end=html.indexOf('function prepareBackupCandidate(',start);
 assert.ok(start>=0&&end>start);
 vm.runInContext(html.slice(start,end),ctx);
 const p=html.indexOf('function prepareBackupCandidate(');
 const q=html.indexOf(' const source=wrapped?',p);
 assert.ok(p>=0&&q>p);
 vm.runInContext(html.slice(p,q)+'\n return true; }',ctx);
 return {data,restore:ctx.restoreBackupAux,prepare:ctx.prepareBackupCandidate,fail:k=>{fail=k}};
}
test('successful auxiliary write and explicit rollback',()=>{const f=fixture(),undo=f.restore({a:'new',b:'new'});assert.equal(f.data.get('a'),'new');undo();assert.equal(f.data.get('a'),'old');assert.equal(f.data.has('b'),false)});
test('partial write failure rolls back prior keys',()=>{const f=fixture();f.fail('b');assert.throws(()=>f.restore({a:'new',b:'new'}),/injected failure/);assert.equal(f.data.get('a'),'old');assert.equal(f.data.has('b'),false)});
test('dangerous nested keys rejected before normalization',()=>{const f=fixture();for(const k of ['__proto__','constructor','prototype'])assert.throws(()=>f.prepare(JSON.parse('{"nested":{"'+k+'":{}}}')),/Недопустимый ключ/)});
test('excessive nesting rejected',()=>{const f=fixture();let x={};for(let i=0;i<82;i++)x={child:x};assert.throws(()=>f.prepare(x),/Слишком сложная/)});
test('unknown backup format rejected',()=>assert.throws(()=>fixture().prepare({backup_format:'unknown'}),/Неподдерживаемый формат/));
