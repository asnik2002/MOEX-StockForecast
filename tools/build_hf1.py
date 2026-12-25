from pathlib import Path
import re,hashlib,base64,sys
r=Path(__file__).resolve().parents[1]
p=r/'dist/MOEX_StockForecast_040_4_76.html';orig=Path(sys.argv[1]).read_text(encoding='utf8');s=orig
def rep(a,b):
 global s
 assert s.count(a)==1,(a[:100],s.count(a))
 s=s.replace(a,b,1)
# existing HTML filename unchanged for integration paths, explicit build number and scope.
rep('Candidate 040.4.76 · NON-RELEASE','Candidate 040.4.76 HF1 · NON-RELEASE')
rep('Серверная массовая загрузка (PostgreSQL 040.4.76)','Серверная массовая загрузка (PostgreSQL 040.4.76 HF1)')
rep('<span id="status458Elapsed"></span></div>','<span id="status458Elapsed"></span><div id="bg476Global" hidden role="status" aria-live="polite"></div></div>')
css='''
<style>
#view .prefs64 :is(#bg476,#bulk48,#b49Portable){grid-column:1/-1!important;width:100%;min-width:0;max-width:100%;box-sizing:border-box}
#view #bg476 .table-wrap,#view #bulk48 .tablewrap,#view #bulk48 .table-wrap{width:100%;min-width:0;max-width:100%;overflow-x:auto}
#view #bg476 table{width:100%;min-width:940px;table-layout:auto;white-space:nowrap}
#view #bg476 th,#view #bg476 td{padding:9px 10px;white-space:nowrap;overflow-wrap:normal;text-align:right;font-variant-numeric:tabular-nums}
#view #bg476 th:nth-child(-n+3),#view #bg476 td:nth-child(-n+3){text-align:left}
#view #bulk48 table{min-width:760px;white-space:nowrap}
#bg476Global{grid-column:1/-1;min-width:0;white-space:normal;overflow-wrap:anywhere;border-top:1px solid var(--line);padding-top:4px;font-size:12px;color:var(--accent);font-variant-numeric:tabular-nums}
#bg476Global[hidden]{display:none!important}#bg476Global[data-error="1"]{color:var(--red)}
body:has(#bg476Global:not([hidden])) .footer{padding-bottom:100px!important}
@media(max-width:650px){body:has(#bg476Global:not([hidden])) .footer{padding-bottom:200px!important}}
</style>
'''
s=s.replace('</head>',css+'</head>',1)
# clarify export scope and backup instructions
rep('<summary><b>Полный перенос рыночных архивов</b></summary> <p>Один файл: обычная база свечей и сделок, массовый архив и очередь. Приложение, настройки, портфель и секреты поставщиков сюда не входят. Перед переносом поставьте очередь на паузу. Восстановление сохраняет предыдущую пару архивов для возврата.</p>', '<summary><b>IndexedDB — перенос локальных архивов браузера</b></summary> <p>Этот файл содержит только данные IndexedDB текущего браузера и origin. Серверные свечи PostgreSQL и очередь Python сюда НЕ входят. Если IndexedDB пуста, экспорт не создаёт содержательной копии. Приложение, настройки, портфель и секреты также не входят.</p><div class="card"><b>Резервная копия PostgreSQL и серверной очереди</b><p>Пауза → дождитесь завершения запросов → остановите Python (Ctrl+C). В CMD из папки программы:</p><pre style="white-space:pre-wrap">python backup476.py backup MOEX_476_full.dump\npython backup476.py verify MOEX_476_full.dump</pre><p>Сохраните оба файла .dump и .dump.json. Используйте новое имя при повторном резервировании. Пароль владельца вводится только в CMD.</p></div>')
rep('id="b49Export" type="button">Сохранить полную копию','id="b49Export" type="button">Экспортировать только IndexedDB')
rep("const name='MOEX-full-'+tradingSessionDate()+'.moexbackup'","const name='MOEX-IndexedDB-'+tradingSessionDate()+'.moexbackup'")
rep("if(b49busy||B48RUN)throw Error('Поставьте очередь на паузу и дождитесь остановки.');\n   buttons(true);","if(b49busy||B48RUN)throw Error('Поставьте очередь на паузу и дождитесь остановки.');\n   if(typeof pg416!=='undefined'&&pg416.active()&&!confirm('Это копия только IndexedDB браузера, не PostgreSQL. Для SQL используйте backup476.py. Продолжить экспорт IndexedDB?'))return;\n   buttons(true);")
rep("if(file){await file.close();file=null}\n   else b48download(name", "if(!result.total)throw Error('IndexedDB пуста: 0 записей. Копия PostgreSQL создаётся через backup476.py.');\n   if(file){await file.close();file=null}\n   else b48download(name")
rep("status('Копия записана · записей: '+result.total+' · SHA-256 добавлен');","status('Копия IndexedDB записана · записей: '+result.total+' · SHA-256 добавлен; не PostgreSQL');")
# persistent independent status channel; single shared poll; no page-specific cancellation.
globaljs=r'''
let bg476Cache=null,bg476PollBusy=false,bg476Seq=0,bg476LastSample=null;
function bg476Totals(r){
 const total={requests:0,rows:0,inserted:0,pending:0,failed:0,done:0};
 for(const x of r.stats||[]){for(const k of ['requests','rows','inserted'])total[k]+=Number(x[k]||0);if(x.state in total&&!['requests','rows','inserted'].includes(x.state))total[x.state]+=Number(x.tasks||0)}
 return total;
}
function bg476Publish(r){
 bg476Cache=r;
 const el=document.getElementById('bg476Global');if(!el)return;
 if(r.state==='idle'){el.hidden=true}else{
  const t=bg476Totals(r),now=Date.now(),prev=bg476LastSample;
  const rate=prev?.id===r.id&&now-prev.at>0?Math.max(0,Math.round((t.requests-prev.requests)*60000/(now-prev.at))):null;
  bg476LastSample={id:r.id,at:now,requests:t.requests};
  const names={running:'загрузка',paused:'пауза',done:'выполнено',partial:'частично',cancelled:'завершено вручную'};
  const active=(r.active||[]).map(x=>[x.provider,x.ticker||({catalog:'каталог',discover:'границы',history:'история'}[x.kind]||x.kind),x.tf,x.offset!=null?'стр. '+x.offset:''].filter(Boolean).join(' ')).join(' · ');
  el.textContent=['SQL: '+(names[r.state]||r.state),r.worker_alive?'':'Python остановлен','запросов '+t.requests.toLocaleString('ru-RU'),'свечей '+t.rows.toLocaleString('ru-RU'),'ревизий '+t.inserted.toLocaleString('ru-RU'),'ожидают '+t.pending.toLocaleString('ru-RU'),'ошибок '+t.failed.toLocaleString('ru-RU'),rate===null?'':rate+' запр./мин',active].filter(Boolean).join(' · ');
  el.title=el.textContent;el.hidden=false;el.dataset.error=r.worker_alive?'0':'1';
 }
 window.dispatchEvent(new CustomEvent('bg476status',{detail:r}));
}
async function bg476Poll(){
 const el=document.getElementById('bg476Global');if(!el||bg476PollBusy)return;
 if(typeof pg416==='undefined'||!pg416.active()){el.hidden=true;return}
 const seq=bg476Seq;bg476PollBusy=true;
 try{const r=await pg416.request('downloader/status',{});if(seq===bg476Seq)bg476Publish(r)}
 catch(e){if(seq===bg476Seq){el.hidden=false;el.dataset.error='1';el.textContent='SQL: статус загрузки недоступен · '+redactSensitiveText(e.message);el.title=el.textContent}}
 finally{bg476PollBusy=false}
}
setInterval(()=>{void bg476Poll()},12000);
setTimeout(()=>{void bg476Poll()},1500);
'''
rep('function bg476mount(v){',globaljs+'\nfunction bg476mount(v){')
rep("String(names[x[k]]||x[k])","typeof x[k]==='number'?x[k].toLocaleString('ru-RU'):String(names[x[k]]||x[k])")
rep("[x.provider,x.kind,x.key,x.error]","[x.provider,x.kind,x.ticker||x.key,x.board,x.group!=null?'группа '+x.group:'',x.offset!=null?'смещение '+x.offset:'',x.error].filter(Boolean)")
rep("  if(busy||signal.aborted)return;\n  if(!pg416.active())","  if(busy||signal.aborted)return;\n  if(!pg416.active())")
rep("  busy=true;\n  try{const r=await pg416.request('downloader/'+action,payload,signal);if(v.isConnected)render(r)}","  if(action==='status'){await bg476Poll();return}\n  busy=true;bg476Seq++;\n  try{const r=await pg416.request('downloader/'+action,payload,signal);bg476Seq++;bg476Publish(r);if(v.isConnected)render(r)}")
rep(" request();const timer=setInterval(()=>{if(!v.isConnected||signal.aborted)clearInterval(timer);else request()},5000);\n signal.addEventListener('abort',()=>clearInterval(timer),{once:true});"," window.addEventListener('bg476status',e=>{if(v.isConnected)render(e.detail)},{signal});\n if(bg476Cache&&pg416.active())render(bg476Cache);void request();")
# label full table
rep('id="bg476stats"></tbody>','id="bg476stats" aria-label="Статистика серверной очереди"></tbody>')
# Update all changed inline script hashes without weakening existing CSP.
pattern=r'<script\b[^>]*>([\s\S]*?)</script>'
old=re.findall(pattern,orig,re.I);new=re.findall(pattern,s,re.I);assert len(old)==len(new)
def h(x):return 'sha256-'+base64.b64encode(hashlib.sha256(x.encode()).digest()).decode()
for a,b in zip(old,new):
 if a!=b:
  assert h(a) in s;s=s.replace(h(a),h(b))
p.write_text(s,encoding='utf8',newline='\n')
print('HF1 UI built',len(s))
