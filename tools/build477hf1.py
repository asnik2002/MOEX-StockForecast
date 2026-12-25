"""Patch HF1 UI from 477 candidate; recalculate inline CSP hashes."""
from pathlib import Path
import re,base64,hashlib,sys
p=Path(sys.argv[1]);src=p.read_text(encoding='utf8');s=src
def rep(a,b):
    global s
    assert s.count(a)==1,(a[:80],s.count(a))
    s=s.replace(a,b)
rep('Candidate 040.4.77 · NON-RELEASE','Candidate 040.4.77 HF1 · NON-RELEASE')
rep('Серверная массовая загрузка (PostgreSQL 040.4.77)','Серверная массовая загрузка (PostgreSQL 040.4.77 HF1)')
rep('function bg476Publish(r){',"""function hf477States(r){
 const names={working:'загрузка',idle:'ожидание',ready:'готов',waiting_db:'ожидает SQL',reconnecting:'переподключение',blocked:'остановлен',recovered:'восстановлен',rate_limited:'лимит API',waiting_disk:'ожидает место на диске'};
 return Object.entries(r.worker_health||{}).map(([p,x])=>p+': '+(names[x.state]||x.state)+(r.cooldown_seconds?.[p]?' '+r.cooldown_seconds[p]+' с':'')+(x.error_type?' ['+x.error_type+(x.sqlstate?' '+x.sqlstate:'')+']':'')).join(' | ');
}
function hf477Rates(r){
 const rates=r.rates?.requests_per_min||{};
 const disk=r.disk||{};return ['1','5','60'].map(k=>k+'м: '+(rates[k]==null?'—':rates[k].toLocaleString('ru-RU'))).join(' / ')+' запр./мин'+(disk.state==='low'?' · МАЛО МЕСТА':disk.state==='unavailable'?' · ДИСК НЕДОСТУПЕН':disk.free_bytes!=null?' · свободно '+(disk.free_bytes/1073741824).toFixed(1)+' ГиБ':'');
}
function bg476Publish(r){""")
rep("r.worker_alive?'':'Python остановлен','запросов '","r.reconnecting?'Python восстанавливает SQL':r.worker_alive?'':'Python остановлен',r.stale?'устаревший снимок SQL':'',hf477States(r),'запросов '")
rep("rate===null?'':rate+' запр./мин',active","hf477Rates(r),active")
rep("el.dataset.error=r.worker_alive?'0':'1'","el.dataset.error=r.worker_alive&&!r.stale&&!Object.values(r.worker_health||{}).some(x=>x.state==='blocked')?'0':'1'")
rep("(r.worker_alive?'Python активен':'Python остановлен')+' · '+conf.join(', ')","(r.reconnecting?'Восстановление SQL':r.worker_alive?'Python активен':'Python остановлен')+' · '+hf477States(r)+' · '+hf477Rates(r)+(r.stale?' · устаревшие данные':'')+(r.rates?.eta_seconds_estimate!=null?' · оценка остатка '+Math.round(r.rates.eta_seconds_estimate/3600*10)/10+' ч (не гарантия)':'')+' · '+conf.join(', ')")
rep("set('start',r.worker_alive&&!['running','paused'].includes(r.state));set('pause',r.state==='running');set('resume',r.state==='paused');set('abandon',r.state==='paused'&&!active.length);set('retry',r.state==='partial'&&(r.stats||[]).some(x=>x.state==='failed'));","const can=r.worker_alive&&!r.reconnecting&&!r.stale;set('start',can&&!['running','paused'].includes(r.state));set('pause',can&&r.state==='running');set('resume',can&&r.state==='paused');set('abandon',can&&r.state==='paused'&&!active.length);set('retry',can&&r.state==='partial'&&(r.stats||[]).some(x=>x.state==='failed'));")
rep("b48download('MOEX_476_queue.json'","b48download('MOEX_477_HF1_queue.json'")
# retain same output filename for legacy verified HTML routing
pat=r'<script\b[^>]*>([\s\S]*?)</script>'
old=re.findall(pat,src,re.I);new=re.findall(pat,s,re.I);assert len(old)==len(new)
def h(x):return 'sha256-'+base64.b64encode(hashlib.sha256(x.encode()).digest()).decode()
for a,b in zip(old,new):
    if a!=b:assert h(a) in s;s=s.replace(h(a),h(b))
p.write_text(s,encoding='utf8',newline='\n')
