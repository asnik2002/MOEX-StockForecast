from pathlib import Path
import re,hashlib,base64,json,zipfile,os
root=Path(__file__).resolve().parents[1]
ui=root/'chartpro/ui.js'
s=ui.read_text(encoding='utf8')
needle='function sf488Bytes(a){return a?Object.values(a).reduce((n,v)=>n+(ArrayBuffer.isView(v)?v.byteLength:0),0):0}\n'
assert s.count(needle)==1
insert=r'''function sf488Bytes(a){return a?Object.values(a).reduce((n,v)=>n+(ArrayBuffer.isView(v)?v.byteLength:0),0):0}
// Shared, bounded session cache. Quote data stays in memory; nothing is persisted to localStorage.
const sf489ChartCache=new Map();
function sf489CacheBytes(rows){return Array.isArray(rows)?rows.length*56:0}
function sf489CacheGet(cache,key,now=Date.now(),ttl=30000){const x=cache.get(key);if(!x)return null;if(now-x.at>ttl){cache.delete(key);return null}cache.delete(key);cache.set(key,x);return {rows:x.rows.map(r=>({...r})),hasOlder:x.hasOlder,readMs:x.readMs,ageMs:now-x.at}}
function sf489CacheSet(cache,key,value,now=Date.now(),maxBytes=8*1024*1024,maxEntries=16){if(typeof key!=='string'||key.length>2048||!value||!Array.isArray(value.rows)||value.rows.length>20000)return false;const bytes=sf489CacheBytes(value.rows);if(bytes>maxBytes)return false;cache.delete(key);cache.set(key,{rows:value.rows.map(r=>({...r})),hasOlder:!!value.hasOlder,readMs:Number.isFinite(value.readMs)?value.readMs:null,bytes,at:now});let used=[...cache.values()].reduce((n,x)=>n+x.bytes,0);while(cache.size>maxEntries||used>maxBytes){const first=cache.keys().next().value,x=cache.get(first);cache.delete(first);used-=x.bytes}return true}
function sf489CacheInvalidate(cache,predicate){let n=0;for(const [k,v] of cache){if(predicate(k,v)){cache.delete(k);n++}}return n}
function sf489CacheStats(cache){let bytes=0,rows=0;for(const x of cache.values()){bytes+=x.bytes;rows+=x.rows.length}return {entries:cache.size,bytes,rows}}
'''
s=s.replace(needle,insert)
# Insert cache instrumentation in report
s=s.replace("scope:'session; CPU draw duration is not FPS or paint latency'};}","scope:'session; CPU draw duration is not FPS or paint latency',cache:sf489CacheStats(sf489ChartCache)};}")
# Add cache helper functions inside panel after zoomKey
needle=" function zoomKey(){return JSON.stringify([el('provider').value,native(),el('tf').value,el('series').value,el('range').value])}\n"
assert s.count(needle)==1
s=s.replace(needle,needle+" function dataCacheKey(p,s,k,tf,r,mode,limit){return JSON.stringify([p,s,k,tf,r.from,r.to,mode,limit])}\n function invalidateSeries(p,s,k){sf489CacheInvalidate(sf489ChartCache,key=>{try{const a=JSON.parse(key);return a[0]===p&&a[1]===s&&(!k||a[2]===k)}catch{return false}})}\n")
# Replace read function block exactly
old=""" async function read(full=false){windowState=null;const p=el('provider').value,s=native(),tf=el('tf').value,r=dates();if(pg()){if(!el('series').value)await lookup();const key=el('series').value;if(key){if(full){const res=await request('read',{provider:p,symbol:s,series:key,...r});setRows(res.rows,'PostgreSQL · '+p+' · '+s+' · '+tf+' · индикаторы от начала выбранного диапазона');return}let res=await request('window',{provider:p,symbol:s,series:key,...r,limit:500});windowState={provider:p,symbol:s,series:key,from:r.from,hasOlder:res.hasOlder};setRows(res.rows,'PostgreSQL · '+p+' · '+s+' · '+tf+' · окно; индикаторы от начала загруженной истории (EMA/MACD/RSI зависят от начала) · SQL '+res.readMs+' мс');return}}
"""
new=""" async function read(full=false){windowState=null;const p=el('provider').value,s=native(),tf=el('tf').value,r=dates();if(pg()){if(!el('series').value)await lookup();const key=el('series').value;if(key){const mode=full?'full':'window',limit=full?20000:500,ck=dataCacheKey(p,s,key,tf,r,mode,limit),cached=sf489CacheGet(sf489ChartCache,ck);if(cached){if(!full)windowState={provider:p,symbol:s,series:key,from:r.from,hasOlder:cached.hasOlder};setRows(cached.rows,'PostgreSQL · '+p+' · '+s+' · '+tf+' · RAM-кэш '+cached.ageMs+' мс');return}if(full){const res=await request('read',{provider:p,symbol:s,series:key,...r});sf489CacheSet(sf489ChartCache,ck,{rows:res.rows,hasOlder:false});setRows(res.rows,'PostgreSQL · '+p+' · '+s+' · '+tf+' · индикаторы от начала выбранного диапазона');return}let res=await request('window',{provider:p,symbol:s,series:key,...r,limit});sf489CacheSet(sf489ChartCache,ck,res);windowState={provider:p,symbol:s,series:key,from:r.from,hasOlder:res.hasOlder};setRows(res.rows,'PostgreSQL · '+p+' · '+s+' · '+tf+' · окно; индикаторы от начала загруженной истории (EMA/MACD/RSI зависят от начала) · SQL '+res.readMs+' мс');return}}
"""
assert s.count(old)==1, s.count(old)
s=s.replace(old,new)
# Invalidate cached history only after actual provider fetch succeeds and is persisted
old="""const r=await request('fetch',{provider:p,symbol:s,tf:el('tf').value,...interval});setRows(r.rows,p+' · '+s+' · сохранено в PostgreSQL'+(r.partial?' · частичный диапазон':''));await lookup();el('series').value=r.series}"""
new="""const r=await request('fetch',{provider:p,symbol:s,tf:el('tf').value,...interval});invalidateSeries(p,s,r.series);setRows(r.rows,p+' · '+s+' · сохранено в PostgreSQL'+(r.partial?' · частичный диапазон':''));await lookup();el('series').value=r.series}"""
assert s.count(old)==1
s=s.replace(old,new)
# Invalidate after prepend older data so next initial read can't show stale first window
old="""if(instance&&view&&rows.length>previous){const added=rows.length-previous;instance.state=sf482PrependViewport(view,previous,added);instance.resize();saveZoom(instance.state)}if(rows.length>=20000)"""
new="""if(instance&&view&&rows.length>previous){const added=rows.length-previous;instance.state=sf482PrependViewport(view,previous,added);instance.resize();saveZoom(instance.state);invalidateSeries(w.provider,w.symbol,w.series)}if(rows.length>=20000)"""
assert s.count(old)==1
s=s.replace(old,new)
# LTTB on line/area series, progressive rendering. Candlesticks remain exact and un-sampled.
old="""{name:'Close',type:'line',showSymbol:false,data:d.close,lineStyle:{width:2,color:'#6ea8fe'},...(type==='area'?{areaStyle:{opacity:.15}}:{})}"""
new="""{name:'Close',type:'line',showSymbol:false,data:d.close,sampling:'lttb',progressive:4000,progressiveThreshold:8000,large:true,largeThreshold:2000,lineStyle:{width:2,color:'#6ea8fe'},...(type==='area'?{areaStyle:{opacity:.15}}:{})}"""
assert s.count(old)==1
s=s.replace(old,new)
# Add cache stat to visible performance panel text
old="""status(Object.entries(stats).map(([k,v])=>k+': p50 '+v.p50.toFixed(1)+' / p95 '+v.p95.toFixed(1)+' мс (n='+v.n+')').join(' · ')||'Нет замеров')};"""
new="""const cs=sf489CacheStats(sf489ChartCache);stats['RAM cache']={n:cs.entries,p50:cs.bytes/1048576,p95:cs.rows};status(Object.entries(stats).map(([k,v])=>k+': p50 '+v.p50.toFixed(1)+' / p95 '+v.p95.toFixed(1)+' (n='+v.n+')').join(' · ')+' · cache '+cs.entries+' окон / '+(cs.bytes/1048576).toFixed(2)+' МиБ / '+cs.rows+' свечей')};"""
assert s.count(old)==1
s=s.replace(old,new)
ui.write_text(s,encoding='utf8',newline='\n')

# Rebuild embedded JS and recalculate only the changed inline script CSP hash.
html=root/'dist/MOEX_StockForecast_040_4_78.html'
prev_ui=Path('/mnt/data/preview8_ui.js').read_text(encoding='utf8')
h=Path('/mnt/data/preview8_dist.html').read_text(encoding='utf8')
assert h.count(prev_ui)==1, 'Preview8 JS not embedded exactly once'
pat=r'<script\b[^>]*>([\s\S]*?)</script>'
blocks=list(re.finditer(pat,h,re.I));matched=[m for m in blocks if prev_ui in m.group(1)]
assert len(matched)==1, 'Cannot locate unique inline chart script'
m=matched[0];old_body=m.group(1);new_body=old_body.replace(prev_ui,s)
h=h[:m.start(1)]+new_body+h[m.end(1):]
def sha(x):return 'sha256-'+base64.b64encode(hashlib.sha256(x.encode('utf8')).digest()).decode('ascii')
oldhash=sha(old_body);newhash=sha(new_body)
assert h.count(oldhash)==1,(oldhash,h.count(oldhash))
h=h.replace(oldhash,newhash)
html.write_text(h,encoding='utf8',newline='\n')
print('UI + embedded HTML rebuilt',len(s),len(h),'CSP',oldhash,'->',newhash)
