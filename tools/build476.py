"""Reproducible patch of the original autonomous 040.4.75 HTML."""
import sys,re,hashlib,base64
from pathlib import Path
root=Path(__file__).resolve().parents[1]
src=Path(sys.argv[1]).read_text(encoding='utf8')
assert hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest()=='c9f23eb94a3eb2cf7619bd10ee098e6d274132b834b58c74a5254bed7968d0a3'
PANEL='''<details class="card" id="bg476" open><summary><b>Серверная массовая загрузка (PostgreSQL 040.4.76)</b></summary> <p>Каталоги и история выбранных поставщиков. D1 в приоритете. Python продолжает работу после закрытия браузера.</p> <div class="toolbar"><label><input id="bg476moex" type="checkbox" checked> MOEX ISS</label><label><input id="bg476alor" type="checkbox" checked> Alor</label><label><input id="bg476finam" type="checkbox"> Finam</label><label><input id="bg476tbank" type="checkbox"> T-Invest</label></div> <label class="field">С (пусто — автоматически)<input id="bg476from" type="date" min="1970-01-02"></label> <label class="field">По (пусто — сейчас)<input id="bg476to" type="date" min="1970-01-02"></label> <label><input id="bg476exhaustive" type="checkbox"> Расширенный поиск при неизвестной границе (значительно больше запросов)</label> <div class="toolbar"><button id="bg476start" type="button" disabled>Скачать в PostgreSQL</button><button id="bg476pause" type="button" disabled>Пауза</button><button id="bg476resume" type="button" disabled>Продолжить</button><button id="bg476abandon" type="button" disabled>Завершить очередь без удаления данных</button><button id="bg476retry" type="button" disabled>Повторить ошибки</button><button id="bg476refresh" type="button">Обновить статус</button><button id="bg476report" type="button" disabled>Отчёт JSON</button></div> <p id="bg476status" role="status" aria-live="polite">Подключите PostgreSQL токеном оператора.</p><div class="table-wrap"><table><thead><tr><th>Источник</th><th>Этап</th><th>Статус</th><th>Задач</th><th>Запросов</th><th>Свечей</th><th>Ревизий</th><th>Окон</th><th>Пустых</th></tr></thead><tbody id="bg476stats"></tbody></table></div><pre id="bg476errors" style="white-space:pre-wrap;max-height:16em;overflow:auto"></pre><label class="field">Источник покрытия<select id="bg476covprovider"><option value="moex">MOEX</option><option value="alor">Alor</option><option value="finam">Finam</option><option value="tbank">T-Invest</option></select></label><label class="field">Тикер<input id="bg476covticker" value="SBER"></label><button id="bg476coverage" type="button">Проверить покрытие рядов</button><pre id="bg476covout" style="white-space:pre-wrap;max-height:16em;overflow:auto"></pre><p class="muted">Отчёт показывает обработанные окна, а не доказательство полноты всех торгов. Доступ зависит от каталога и лимитов источника. Для проверки сохранённых свечей воспользуйтесь просмотром массового архива ниже.</p></details>'''
JS=r'''
function bg476mount(v){
 const el=id=>v.querySelector('#bg476'+id), status=el('status');
 if(!status)return;
 const providers=['moex','alor','finam','tbank'], signal=pageRequestSignal();
 let configured=null, last=null,busy=false;
 const names={idle:'нет очереди',running:'работает',paused:'пауза',done:'обработано',partial:'неполное покрытие',cancelled:'завершена вручную',pending:'ожидает',failed:'ошибка',catalog:'каталог',discover:'границы',history:'история'};
 const set=(id,enabled)=>{el(id).disabled=!enabled};
 const render=r=>{
  last=r; const conf=r.configured||[];
  if(!configured||JSON.stringify(conf)!==JSON.stringify(configured)){
   configured=conf;
   for(const p of providers){el(p).disabled=!conf.includes(p);el(p).checked=conf.includes(p)}
  }
  const active=r.active||[];
  status.textContent='Очередь: '+(names[r.state]||r.state)+' · '+(r.worker_alive?'Python активен':'Python остановлен')+' · '+conf.join(', ')+' · '+active.map(x=>[x.provider,x.kind,x.ticker,x.tf,x.cursor==null?'':new Date(x.cursor).toISOString().slice(0,10)].filter(Boolean).join(' / ')).join('; ');
  set('start',r.worker_alive&&!['running','paused'].includes(r.state));set('pause',r.state==='running');set('resume',r.state==='paused');set('abandon',r.state==='paused'&&!active.length);set('retry',r.state==='partial'&&(r.stats||[]).some(x=>x.state==='failed'));set('report',true);
  const t=el('stats');t.replaceChildren();
  for(const x of r.stats||[]){const tr=document.createElement('tr');for(const k of ['provider','kind','state','tasks','requests','rows','inserted','windows','empty']){const td=document.createElement('td');td.textContent=String(names[x[k]]||x[k]);tr.append(td)}t.append(tr)}
  el('errors').textContent=(r.errors||[]).map(x=>[x.provider,x.kind,x.key,x.error].join(' · ')).join('\n')||'Нет зарегистрированных ошибок.';
 };
 async function request(action='status',payload={}){
  if(busy||signal.aborted)return;
  if(!pg416.active()){status.textContent='Подключите PostgreSQL в настройках. В автономном HTML доступна прежняя очередь IndexedDB.';for(const id of ['start','pause','resume','retry','abandon'])set(id,false);return}
  busy=true;
  try{const r=await pg416.request('downloader/'+action,payload,signal);if(v.isConnected)render(r)}
  catch(e){if(v.isConnected&&!signal.aborted)status.textContent='Серверная очередь: '+redactSensitiveText(e.message)}
  finally{busy=false}
 }
 el('start').onclick=()=>{const p=providers.filter(x=>!el(x).disabled&&el(x).checked);if(!p.length){status.textContent='Выберите поставщика';return}if(confirm('Начать загрузку каталогов и истории? Объём может быть очень большим.'))request('start',{providers:p,from:el('from').value,to:el('to').value,exhaustive:el('exhaustive').checked})};
 for(const k of ['pause','resume','retry'])el(k).onclick=()=>request(k);
 el('abandon').onclick=()=>{if(confirm('Завершить эту очередь? Уже сохранённые данные и журнал останутся.'))request('abandon')};
 el('coverage').onclick=async()=>{try{const r=await pg416.request('downloader/coverage',{provider:el('covprovider').value,ticker:el('covticker').value.trim()},signal);el('covout').textContent=JSON.stringify(r,null,2)}catch(e){el('covout').textContent=redactSensitiveText(e.message)}};
 el('refresh').onclick=()=>request();
 el('report').onclick=()=>{if(last)b48download('MOEX_476_queue.json',JSON.stringify(last,null,2),'application/json')};
 request();const timer=setInterval(()=>{if(!v.isConnected||signal.aborted)clearInterval(timer);else request()},5000);
 signal.addEventListener('abort',()=>clearInterval(timer),{once:true});
}
'''
def replace(s,a,b):
 assert s.count(a)==1,(a,s.count(a))
 return s.replace(a,b,1)
s=replace(src,'Candidate 040.4.75 · NON-RELEASE','Candidate 040.4.76 · NON-RELEASE')
s=replace(s,'<details class="card" id="bulk48"><summary><b>Массовая загрузка в БД</b></summary>',PANEL+'<details class="card" id="bulk48"><summary><b>Резервная очередь браузера и просмотр массового архива</b></summary>')
s=replace(s,"B48FLOOR='1970-01-01'","B48FLOOR='1970-01-02'")
s=s.replace('min="1970-01-01"','min="1970-01-02"')
s=replace(s,'function b48mount(v){',JS+'\nfunction b48mount(v){\n bg476mount(v);')
s=replace(s,'if(action)return;action=true;','if(action)return;action=true;') if s.count('if(action)return;action=true;')==1 else s
s=replace(s,"const handle=async(factory)=>{\n  if(action)return;action=true;","const handle=async(factory)=>{\n  if(pg416.active()){status.textContent='Для PostgreSQL используйте серверную очередь 040.4.76 выше.';return}\n  if(action)return;action=true;")
s=replace(s,"el('b48Start').disabled=!!B48RUN||action;el('b48Resume').disabled=!!B48RUN||action", "el('b48Start').disabled=pg416.active()||!!B48RUN||action;el('b48Resume').disabled=pg416.active()||!!B48RUN||action")
# Replace hashes in existing CSP without broadening policy. Existing script count remains unchanged.
pat=r'<script\b[^>]*>([\s\S]*?)</script>'
old=re.findall(pat,src,re.I);new=re.findall(pat,s,re.I)
assert len(old)==len(new)
def hash_script(t):return 'sha256-'+base64.b64encode(hashlib.sha256(t.encode()).digest()).decode()
for a,b in zip(old,new):
 if a!=b:
  ha,hb=hash_script(a),hash_script(b);assert ha in s,ha;s=s.replace(ha,hb)
out=root/'dist'/'MOEX_StockForecast_040_4_76.html';out.write_text(s,encoding='utf8',newline='\n')
print('Built',out.name,len(s), 'characters, scripts',len(new))
