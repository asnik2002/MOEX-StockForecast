const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),{load,inventory,instrument}=require('./engine.cjs');
const app=load(process.env.MOEX_HTML),inv=inventory(app),hits=new Uint8Array(inv.all.length),matched=new Set(),cache=new Map(),errors=[];
// Keep hot-path counters inside each VM realm; merge only on process exit.
const contexts=new Map();
const orig=vm.runInContext;
function counterFor(ctx){if(!contexts.has(ctx)){const local=orig.call(vm,`(()=>{const a=new Uint8Array(${inv.all.length});const c={hit(id){a[id]=1},cond(x,y,v){a[v?x:y]=1;return v}};Object.defineProperty(globalThis,'__moexCov',{value:c,configurable:true});return a})()`,ctx);contexts.set(ctx,local)}return contexts.get(ctx)}
vm.runInContext=function(code,ctx,opts){if(typeof code!=='string')return orig.apply(this,arguments);let r=cache.get(code);if(!r){try{r=instrument(code,inv);new vm.Script(r.code);cache.set(code,r);}catch(e){errors.push({message:String(e),start:code.slice(0,100)});throw e;}}for(const id of r.matched)matched.add(id);counterFor(ctx);return orig.call(this,r.code,ctx,opts);};
vm.runInNewContext=function(code,sandbox={},opts){const ctx=vm.createContext(sandbox);counterFor(ctx);return orig.call(vm,code,ctx,opts);};
process.on('exit',()=>{for(const a of contexts.values())for(let i=0;i<hits.length;i++)hits[i]|=a[i];fs.writeFileSync(path.join(process.env.MOEX_COV_DIR,`worker-${process.pid}.json`),JSON.stringify({hash:app.hash,hits:Array.from(hits.keys()).filter(i=>hits[i]),matched:[...matched],errors,unmatched: [...cache.values()].reduce((n,r)=>n+r.unmatched,0)}));});
