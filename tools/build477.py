"""Derive autonomous 477 HTML from verified HF1. Recalculate CSP script hashes."""
from pathlib import Path
import sys,re,base64,hashlib
root=Path(__file__).resolve().parents[1]
src=Path(sys.argv[1]).read_text(encoding='utf8');s=src
def rep(a,b):
 global s
 assert s.count(a)==1,(a[:100],s.count(a))
 s=s.replace(a,b,1)
rep('Candidate 040.4.76 HF1 · NON-RELEASE','Candidate 040.4.77 · NON-RELEASE')
rep('Серверная массовая загрузка (PostgreSQL 040.4.76 HF1)','Серверная массовая загрузка (PostgreSQL 040.4.77)')
rep('Расширенный поиск при неизвестной границе (значительно больше запросов)','Строгий обход без пропуска пустых окон по подсказкам API (медленнее)')
rep('Каталоги и история выбранных поставщиков. D1 в приоритете. Python продолжает работу после закрытия браузера.','Все поддерживаемые таймфреймы ставятся независимо; D1 задаёт только приоритет. Python продолжает работу после закрытия браузера.')
rep('python backup476.py backup MOEX_476_full.dump\npython backup476.py verify MOEX_476_full.dump','python backup477.py backup MOEX_477_full.dump\npython backup477.py verify MOEX_477_full.dump')
s=s.replace('Для SQL используйте backup476.py','Для SQL используйте backup477.py').replace('Копия PostgreSQL создаётся через backup476.py','Копия PostgreSQL создаётся через backup477.py')
rep('<div id="bg476Global" hidden role="status" aria-live="polite"></div>','<div id="bg476Global" hidden role="status" aria-live="polite"></div><div id="mt477Global" hidden role="status" aria-live="polite"></div>')
style='''<style>#view .prefs64 #mt477{grid-column:1/-1!important;width:100%;min-width:0;max-width:100%;box-sizing:border-box}#view #mt477 .table-wrap{overflow-x:auto}#view #mt477 table{min-width:720px}#mt477Global{grid-column:1/-1;border-top:1px solid var(--line);padding:4px 0;min-width:0;overflow-wrap:anywhere;color:var(--accent);font-size:12px}#mt477Global[hidden]{display:none!important}body:has(#mt477Global:not([hidden])) .footer{padding-bottom:140px!important}@media(max-width:650px){body:has(#mt477Global:not([hidden])) .footer{padding-bottom:240px!important}}</style>'''
s=s.replace('</head>',style+'</head>',1)
panel='''<details class="card" id="mt477" open><summary><b>MetaTrader 5 — Forex, CFD и глобальный архив</b></summary><p>Запустите mt5_worker.py в отдельном CMD для каждого подключённого терминала. Сервер и брокер учитываются отдельно, торговые команды отсутствуют. Инструкция MT5_SETUP_RU.md.</p><div class="toolbar"><button id="mt477refresh" type="button">Обновить статус</button><button id="mt477report" type="button">Скачать отчёт JSON</button></div><p id="mt477status" role="status">Подключите PostgreSQL.</p><div class="table-wrap"><table><thead><tr><th>Брокер / сервер</th><th>Таймфрейм</th><th>Статус</th><th>Заданий</th><th>Запросов</th><th>Строк</th></tr></thead><tbody id="mt477stats"></tbody></table></div><pre id="mt477errors" style="white-space:pre-wrap;max-height:12em;overflow:auto"></pre><h4>Чтение сохранённых свечей и тиков</h4><div class="toolbar"><label class="field">Брокер / сервер<select id="mt477source"></select></label><label class="field">Тикер<input id="mt477symbol" value="EURUSD"></label><button id="mt477symbols" type="button">Найти инструменты</button><label class="field">Таймфрейм<select id="mt477tf"></select></label><label class="field">С UTC<input type="date" id="mt477lo"></label><label class="field">По UTC<input type="date" id="mt477hi"></label><button id="mt477read" type="button">Последние 500 записей</button><button id="mt477csv" type="button" disabled>CSV результата</button></div><p id="mt477readstatus" role="status"></p><div class="table-wrap"><table><thead id="mt477head"></thead><tbody id="mt477rows"></tbody></table></div></details>'''
rep('<details class="card" id="bg476" open>',panel+'<details class="card" id="bg476" open>')
js=r'''
const MT477FRAMES=['M1','M2','M3','M4','M5','M6','M10','M12','M15','M20','M30','H1','H2','H3','H4','H6','H8','H12','D1','W1','MN1','TICK'];
let mt477Cache=[],mt477Busy=false;
async function mt477poll(){
 const el=document.getElementById('mt477Global');if(!el||mt477Busy)return;
 if(typeof pg416==='undefined'||!pg416.active()){el.hidden=true;return}
 mt477Busy=true;
 try{
  const r=await pg416.request('mt5/status',{});if(!Array.isArray(r))throw Error('Неверный ответ MT5');
  mt477Cache=r;const text=r.map(x=>{const st=x.stats||[],sum=k=>st.reduce((a,b)=>a+Number(b[k]||0),0);return [x.label,x.state||'нет очереди','строк '+sum('rows').toLocaleString('ru-RU'),'запросов '+sum('requests').toLocaleString('ru-RU')].join(' · ')}).join(' | ');
  el.hidden=!r.length;el.textContent='MT5 SQL: '+text;el.title=el.textContent;window.dispatchEvent(new CustomEvent('mt477status',{detail:r}));
 }catch(e){el.hidden=false;el.textContent='MT5 SQL: '+redactSensitiveText(e.message)}
 finally{mt477Busy=false}
}
setInterval(()=>void mt477poll(),20000);
setTimeout(()=>void mt477poll(),3000);
function mt477mount(v){
 const e=k=>v.querySelector('#mt477'+k);if(!e('status'))return;
 const signal=pageRequestSignal();let last=[],csv=[];
 const option=(value,label)=>{const x=document.createElement('option');x.value=value;x.textContent=label;return x};
 for(const tf of MT477FRAMES)e('tf').append(option(tf,tf));e('tf').value='D1';
 const cell=(tr,val)=>{const td=document.createElement('td');td.textContent=String(val??'');tr.append(td)};
 const render=r=>{
  last=r;let old=e('source').value;e('source').replaceChildren(...r.map(x=>option(x.source,x.label+' / '+x.server)));if(r.some(x=>x.source===old))e('source').value=old;
  e('status').textContent=r.length?'Подключённых источников: '+r.length:'Нет источников MT5. Запустите mt5_worker.py.';
  e('stats').replaceChildren();
  for(const x of r)for(const st of x.stats||[]){const tr=document.createElement('tr');for(const val of [x.label+' / '+x.server,st.tf,st.state,st.tasks,st.requests,st.rows])cell(tr,val);e('stats').append(tr)}
  e('errors').textContent=r.flatMap(x=>(x.errors||[]).map(y=>[x.label,y.symbol,y.tf,y.error].join(' · '))).join('\n')||'Нет зарегистрированных ошибок.';
 };
 window.addEventListener('mt477status',x=>{if(v.isConnected)render(x.detail)},{signal});
 if(mt477Cache.length)render(mt477Cache);e('refresh').onclick=()=>void mt477poll();void mt477poll();
 e('report').onclick=()=>b48download('MOEX_477_MT5_status.json',JSON.stringify(last,null,2),'application/json');
 e('symbols').onclick=async()=>{try{const r=await pg416.request('mt5/symbols',{source:e('source').value,query:e('symbol').value},signal);e('readstatus').textContent=r.symbols.map(x=>x.symbol+' '+(x.meta.description||'')).join(' | ')+(r.truncated?' (первые 500)':'')}catch(x){e('readstatus').textContent=redactSensitiveText(x.message)}};
 e('read').onclick=async()=>{try{
  const lo=e('lo').value?Date.parse(e('lo').value+'T00:00:00Z'):0,hi=e('hi').value?Date.parse(e('hi').value+'T23:59:59.999Z'):Date.now();
  const rows=await pg416.request('mt5/read',{source:e('source').value,symbol:e('symbol').value.trim(),tf:e('tf').value,lo,hi,limit:500},signal);
  csv=rows;e('csv').disabled=!rows.length;e('head').replaceChildren();e('rows').replaceChildren();
  if(rows.length){const keys=Object.keys(rows[0]),tr=document.createElement('tr');for(const k of keys){const th=document.createElement('th');th.textContent=k;tr.append(th)}e('head').append(tr);for(const row of rows){const t=document.createElement('tr');for(const k of keys)cell(t,k==='time_ms'?new Date(row[k]).toISOString():row[k]);e('rows').append(t)}}
  e('readstatus').textContent='Записей: '+rows.length+' (до 500, от последних к ранним; UTC)';
 }catch(x){e('readstatus').textContent=redactSensitiveText(x.message)}};
 e('csv').onclick=()=>{if(!csv.length)return;const keys=Object.keys(csv[0]),esc=x=>'"'+String(x??'').replace(/"/g,'""')+'"';b48download('MT5_history.csv',[keys.join(';'),...csv.map(r=>keys.map(k=>esc(r[k])).join(';'))].join('\n'),'text/csv')};
}
'''
rep('function bg476mount(v){',js+'\nfunction bg476mount(v){\n mt477mount(v);')
pat=r'<script\b[^>]*>([\s\S]*?)</script>'
old=re.findall(pat,src,re.I);new=re.findall(pat,s,re.I);assert len(old)==len(new)
def h(x):return 'sha256-'+base64.b64encode(hashlib.sha256(x.encode()).digest()).decode()
for a,b in zip(old,new):
 if a!=b:
  assert h(a) in s;s=s.replace(h(a),h(b))
(root/'dist/MOEX_StockForecast_040_4_77.html').write_text(s,encoding='utf8',newline='\n')
print('Built 477',len(s))
