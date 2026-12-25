/* Execute production diagnostic script in a deterministic DOM adapter with real WebCrypto.
   This tests observer accounting, not Chrome CSP enforcement. */
const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict'),{test}=require('node:test');
const html=fs.readFileSync(path.join(__dirname,'../dist/MOEX_StockForecast_040_4_78.html'),'utf8');
const code=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(x=>x[1]).find(x=>x.includes("Object.defineProperty(window,'SF69CSP'"));
const hash=s=>"'sha256-"+crypto.createHash('sha256').update(s).digest('base64')+"'";
const node=(tag,text)=>({nodeType:1,tagName:tag,textContent:text,type:'',getAttribute:()=>null,matches:s=>s==='script,style',querySelectorAll:()=>[]});
test('production observer detects added and modified script/style, preserves read-only state',async()=>{
 const initial=node('SCRIPT','known script'),css=node('STYLE','known CSS'),handlers={},observers=[];
 const document={scripts:[initial],documentElement:{},querySelector:()=>({content:'script-src '+hash(initial.textContent)+'; style-src '+hash(css.textContent)}),querySelectorAll:s=>s==='style'?[css]:[initial,css],addEventListener:(k,f)=>{handlers[k]=f}};
 class MutationObserver{constructor(cb){this.cb=cb;observers.push(this)}observe(){}disconnect(){}}
 const c=vm.createContext({document,MutationObserver,crypto:crypto.webcrypto,TextEncoder,btoa,Event:class{},dispatchEvent:()=>{},console});c.window=c;
 vm.runInContext(code,c);await handlers.DOMContentLoaded();assert.equal(c.SF69CSP.status,'ok');assert.equal(c.SF69CSP.checked,1);assert.equal(c.SF69CSP.stylesChecked,1);assert.ok(Object.isFrozen(c.SF69CSP));
 const unexpected=node('SCRIPT','unlisted script'),badCss=node('STYLE','unlisted CSS'),obs=observers[0];
 obs.cb([{type:'childList',target:document.documentElement,addedNodes:[unexpected,badCss],removedNodes:[]}]);
 for(let i=0;i<40&&c.SF69CSP.dynamicMismatches<2;i++)await new Promise(r=>setTimeout(r,5));
 assert.equal(c.SF69CSP.dynamicChecked,2);assert.equal(c.SF69CSP.dynamicMismatches,2);assert.equal(c.SF69CSP.status,'mismatch');
 initial.textContent='modified';obs.cb([{type:'characterData',target:{nodeType:3,parentElement:initial},addedNodes:[],removedNodes:[]}]);
 for(let i=0;i<40&&c.SF69CSP.dynamicMismatches<3;i++)await new Promise(r=>setTimeout(r,5));
 assert.equal(c.SF69CSP.dynamicMismatches,3);
});
