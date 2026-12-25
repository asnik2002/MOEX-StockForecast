"""Multi-provider acquisition queue, local only. No financial archive writes.
Fixed allowlisted adapters from previous stages. Never promote download to review/coverage.
"""
import argparse, hashlib,json,pathlib,re,time
from datetime import date,timedelta,datetime,timezone
from automation426 import Queue
from model import need,canonical,digest,day
from reference418 import isin_check
from source424 import parse,MAX
from fetch419 import download
from fetch420 import pages
from fetch422 import fetch as notice
from fetch424 import fetch as single
from fetch425 import fetch as history

PROVIDERS={'moex-history','moex-securities','moex-dividends','openfigi-v3','cbr-daily','moex-notice'}
def spec(x):
    need(isinstance(x,dict) and x.get('provider') in PROVIDERS,'provider')
    p=x['provider']; fields={'moex-history':{'ticker','board','start','end'},'moex-securities':{'query','maxPages'},'moex-dividends':{'ticker'},'openfigi-v3':{'isin'},'cbr-daily':{'date'},'moex-notice':{'url'}}[p]
    need(set(x)==fields|{'provider','cycle'},'exact source fields')
    need(isinstance(x['cycle'],str) and re.fullmatch(r'[A-Za-z0-9_-]{1,64}',x['cycle']),'cycle')
    for k in fields&{'ticker','board'}:need(isinstance(x[k],str) and re.fullmatch(r'[A-Za-z0-9_.-]{1,64}',x[k]),'ticker/board')
    if p=='moex-history':need(0<=(date.fromisoformat(day(x['end']))-date.fromisoformat(day(x['start']))).days<=30,'window max 31 dates')
    if p=='cbr-daily':day(x['date'])
    if p=='moex-securities':need(isinstance(x['query'],str) and 0<len(x['query'])<=80 and type(x['maxPages']) is int and 1<=x['maxPages']<=30,'search scope')
    if p=='openfigi-v3':need(isin_check(x['isin']),'ISIN')
    if p=='moex-notice':need(isinstance(x['url'],str) and re.fullmatch(r'https://www\.moex\.com/n[0-9]+',x['url']),'notice URL')
    return x
class MultiQueue(Queue):
    def enqueue(self,s,now):
        s=spec(s);i=digest(s)
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE')
            r=c.execute('SELECT spec FROM jobs WHERE id=?',(i,)).fetchone()
            if r:need(r['spec']==canonical(s),'identity');return i
            c.execute("INSERT INTO jobs(id,spec,state,ready) VALUES(?,?,'queued',?)",(i,canonical(s),now));c.execute("INSERT INTO journal(job,at,state,detail) VALUES(?,?,'queued','provider task')",(i,now))
        return i
def acquire(s,folder):
    s=spec(s);p=s['provider'];folder=pathlib.Path(folder)
    if p=='moex-history':
        m=history(folder,s['ticker'],s['board'],s['start'],s['end']);ok=m['status']=='cursor-complete-unreviewed'
    elif p=='moex-securities':
        m=pages(s['query'],folder,s['maxPages']);ok=m['complete'] and all(not a['rejected'] for a in m['pages'])
    elif p=='cbr-daily':
        m=single(p,folder,start=s['date']);ok=m['status']=='downloaded-unreviewed'
        if ok:
            data=parse(p,(folder/'raw.data').read_bytes(),{});m['effectiveDates']=sorted({r['date'] for r in data});m['rows']=len(data);m['requestedEqualsEffective']=m['effectiveDates']==[s['date']]
            # A preceding effective rate may be valid on weekends; it does NOT prove a new effective date.
    elif p=='moex-notice':
        m=notice(s['url'],folder);ok=m['status']=='downloaded-unreviewed'
    else:
        folder.mkdir(exist_ok=False);raw,ctx,report=download(p,s['ticker'] if p=='moex-dividends' else s['isin']);(folder/'raw.data').write_bytes(raw);m={'context':ctx,'report':report};ok=not report.get('rejected')
    files=[]
    for f in sorted(folder.iterdir()):
        if f.is_file():files.append(dict(file=f.name,sha256=hashlib.sha256(f.read_bytes()).hexdigest(),size=f.stat().st_size))
    result={'spec':s,'observedAt':datetime.now(timezone.utc).isoformat(),'status':'downloaded-unreviewed' if ok else 'incomplete','providerReport':m,'files':files,'coverageComplete':False}
    (folder/'acquisition.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8');return result
def verify(q,id):
    j=q.get(id);need(j['state']=='review','not awaiting review');folder=q.root/j['folder'];need(folder.parent==q.root and re.fullmatch(r'[a-f0-9]{64}-[a-f0-9]{32}',j['folder']),'folder')
    raw=(folder/'acquisition.json').read_bytes();need(j['message']=='review:'+hashlib.sha256(raw).hexdigest(),'manifest differs from queue receipt');m=json.loads(raw);need(m['status']=='downloaded-unreviewed' and m['spec']==json.loads(j['spec']),'scope/status')
    need(m['files'] and len({f['file'] for f in m['files']})==len(m['files']),'missing/duplicate files');need({f['file'] for f in m['files']}=={f.name for f in folder.iterdir() if f.name!='acquisition.json'},'manifest file list changed')
    for f in m['files']:
        p=folder/f['file'];need(p.parent==folder and not p.is_symlink() and p.stat().st_size==f['size'] and hashlib.sha256(p.read_bytes()).hexdigest()==f['sha256'],'raw hash mismatch')
    return m
def expand(cfg):
    need(isinstance(cfg,list) and len(cfg)<=500,'schedule list limit')
    out=[]
    for s in cfg:
        if s.get('provider')=='cbr-range':
            need(set(s)=={'provider','start','end','cycle'},'range fields');a=date.fromisoformat(day(s['start']));b=date.fromisoformat(day(s['end']));need(0<=(b-a).days<=365,'CBR range')
            for n in range((b-a).days+1):out.append(spec({'provider':'cbr-daily','date':str(a+timedelta(days=n)),'cycle':s['cycle']}))
        else:out.append(spec(s))
    need(len(out)<=1000,'expanded job cap');return out
def run(q,limit):
    need(1<=limit<=100,'run limit')
    for _ in range(limit):
        j=q.claim(int(time.time()))
        if not j:break
        try:
            m=acquire(j['spec'],q.root/j['folder']);ok=m['status']=='downloaded-unreviewed';msg=('review:'+hashlib.sha256((q.root/j['folder']/'acquisition.json').read_bytes()).hexdigest()) if ok else m['status']
        except Exception as e:ok=False;msg=type(e).__name__+': '+str(e)
        q.finish(j['id'],j['token'],ok,int(time.time()),msg)
        print(json.dumps({'id':j['id'],'status':msg},ensure_ascii=False),flush=True)
        time.sleep(1)
def main():
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);sub=p.add_subparsers(dest='cmd',required=True)
    s=sub.add_parser('enqueue');s.add_argument('config');s=sub.add_parser('run');s.add_argument('--limit',type=int,default=10);sub.add_parser('list')
    for a in ['verify','retry','cancel']:s=sub.add_parser(a);s.add_argument('id')
    a=p.parse_args();q=MultiQueue(a.root)
    if a.cmd=='enqueue':
        for s in expand(json.loads(pathlib.Path(a.config).read_text(encoding='utf8'))):print(q.enqueue(s,int(time.time())))
    elif a.cmd=='run':run(q,a.limit)
    elif a.cmd=='list':print(json.dumps(q.list(),ensure_ascii=False,indent=2))
    elif a.cmd=='verify':print(json.dumps(verify(q,a.id),ensure_ascii=False,indent=2))
    else:q.update(a.id,a.cmd,int(time.time()))
if __name__=='__main__':main()
