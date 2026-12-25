// Instrument actual embedded renderer using deterministic DOM/Canvas doubles.
// This proves invalidation/cancellation logic, not GPU paint or browser accessibility.
const fs=require('fs'),vm=require('vm'),assert=require('node:assert/strict');
const h=fs.readFileSync('dist/MOEX_StockForecast_040_4_78.html','utf8');
const source=h.slice(h.indexOf('const __chartMap=new WeakMap()'),h.indexOf('/* Accessible chart description'));
let next=0,frames=new Map(),timers=new Map(),rectReads=0;
class Node {
 constructor(tag='DIV'){this.tagName=tag;this.style={};this.dataset={};this.attrs={};this.children=[];this.listeners=new Map();this.clientWidth=800;this.clientHeight=400;this.isConnected=true;this.id='';this.width=0;this.height=0;this.ops=[];this.ctx=new Proxy({}, {get:(o,k)=>k==='measureText'?()=>({width:10}):k in o?o[k]:(...a)=>this.ops.push([k,...a])});}
 get innerHTML(){return ''} set innerHTML(v){this.children=[]}
 getContext(){return this.ctx}
 appendChild(n){n.parentElement=this;this.children.push(n)}
 getAttribute(k){return this.attrs[k]??null}setAttribute(k,v){this.attrs[k]=v}
 closest(){return null}
 querySelector(s){return this.querySelectorAll(s)[0]||null}
 querySelectorAll(s){return this.children.filter(n=>n.tagName==='CANVAS'&&(s==='canvas'||s==='canvas[data-sf482-layer]'&&n.dataset.sf482Layer||s.includes('"'+n.dataset.sf482Layer+'"')))}
 remove(){if(this.parentElement)this.parentElement.children=this.parentElement.children.filter(x=>x!==this)}
 addEventListener(k,f){if(!this.listeners.has(k))this.listeners.set(k,new Set());this.listeners.get(k).add(f)}
 removeEventListener(k,f){this.listeners.get(k)?.delete(f)}
 dispatch(k,e){for(const f of this.listeners.get(k)||[])f(e)}
 getBoundingClientRect(){rectReads++;return {left:0,top:0,width:this.clientWidth,height:this.clientHeight}}
 setPointerCapture(id){this.capture=id} hasPointerCapture(id){return this.capture===id} releasePointerCapture(){this.capture=null}
}
const window={devicePixelRatio:2};
const c=vm.createContext({window,document:{body:{},documentElement:{lang:'ru'},createElement:t=>new Node(t.toUpperCase())},getComputedStyle:()=>({position:'static',getPropertyValue:()=>''}),performance:{now:()=>0},requestAnimationFrame:f=>{frames.set(++next,f);return next},cancelAnimationFrame:id=>frames.delete(id),setTimeout:f=>{timers.set(++next,f);return next},clearTimeout:id=>timers.delete(id)});
vm.runInContext(source,c);
function flush(){const f=[...frames.values()];frames.clear();f.forEach(fn=>fn());}
const opt={series:[{name:'x',data:[1,2,3]}],xAxis:{data:['a','b','c']},dataZoom:[{type:'inside'}]};
for(let i=0;i<100;i++){
 const host=new Node(),ch=window.echarts.init(host);ch.setOption(opt);
 const [base,data,cursor]=host.children;
 assert.deepEqual(host.children.map(x=>x.dataset.sf482Layer),['base','data','cursor']);
 assert.equal(base.width,1600);assert.equal(data.height,800);assert.equal(cursor.attrs['aria-hidden'],'true');
 const bc=base.ops.length,dc=data.ops.length,cc=cursor.ops.length,rc=rectReads,seq=window.__sf482FrameSequence;
 for(let j=0;j<50;j++)host.dispatch('pointermove',{clientX:100+j,clientY:100});
 assert.equal(rectReads,rc);assert.equal(frames.size,1);flush();
 assert.equal(base.ops.length,bc);assert.equal(data.ops.length,dc);assert(cursor.ops.length>cc);assert.equal(window.__sf482FrameSequence,seq);assert.equal(rectReads,rc+1);
 ch.resize();ch.resize();assert.equal(frames.size,1);flush();assert(base.ops.length>bc);assert(data.ops.length>dc);
 host.dispatch('pointermove',{clientX:200,clientY:150});ch.resize();ch.dispose();ch.dispose();
 assert.equal(frames.size,0);assert.equal(timers.size,0);assert.equal(host.children.length,0);
 assert.equal(base.width,0);assert.equal(data.width,0);assert.equal(cursor.width,0);
 assert.equal([...host.listeners.values()].reduce((n,s)=>n+s.size,0),0);assert.equal(window.echarts.getInstanceByDom(host),null);
}
console.log('PASS 100 layer lifecycle cycles, hover coalescing, no base/data redraw on hover, backing store release');
const staticHost=new Node(),staticChart=window.echarts.init(staticHost);
staticChart.setOption({series:[{data:[1,2,3]}]});assert.equal(staticHost.children.length,1);
staticChart.setOption(opt);assert.equal(staticHost.children.length,3);
const data=staticHost.children[1];staticChart.setOption({series:[{data:[1,2,3]}]});
assert.equal(staticHost.children.length,1);assert.equal(data.width,0);staticChart.dispose();
assert.equal(staticHost.children.length,0);
assert(c.nativeLayerDpr(7680,4320,2)<1);assert.equal(c.nativeLayerDpr(800,400,2),2);
console.log('PASS static chart single-layer fallback, dynamic mode changes and DPR cap');
