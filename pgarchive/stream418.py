"""Bounded-memory NDJSON staging. SQLite is only a temporary validation index, never the market DB."""
import argparse, getpass, hashlib, json, os, pathlib, sqlite3, tempfile, tracemalloc
from model import need,canonical,batch,ident,key
from extended_model import js_hash,record
from batch418 import chunks
TABLES=('market/records','bulk/catalog','bulk/jobs','bulk/meta','bulk/bars')
MAX_LINE=64*1024*1024
def strict_json(raw):
    def pairs(v):
        out={}
        for k,x in v:need(k not in out,'duplicate JSON member');out[k]=x
        return out
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('non-finite JSON')))
def normalize(tag,x):
    if tag=='market/records' and x.get('kind')=='series':
        m=ident(x['meta']);need(x['key']==key(m) and x.get('rows'),'invalid D1 archive')
        rs=x['rows'];b=batch(dict(meta=m,window={'from':rs[0]['date'],'to':rs[-1]['date']},rows=rs,at=x['updatedAt'],complete=False),True)
        return 'D1',b['key'],b
    ns=x.get('kind') if tag=='market/records' else tag
    if ns=='bulk/jobs' and x.get('state')=='running':x={**x,'state':'paused','problem':'Restored, explicit resume required'}
    if ns=='bulk/meta':x={**x,'covered':[],'completedAt':None}
    e=record(ns,x);return ns,e['key'],e
class Stage:
    def __init__(self,directory=None):
        self.tmp=tempfile.TemporaryDirectory(prefix='moex418-stage-',dir=directory)
        self.db=sqlite3.connect(str(pathlib.Path(self.tmp.name)/'stage.sqlite'))
        self.db.execute('PRAGMA cache_size=-8192');self.db.execute('PRAGMA temp_store=FILE')
        self.db.executescript('''CREATE TABLE rec(ns TEXT,k TEXT,body TEXT NOT NULL,PRIMARY KEY(ns,k)) WITHOUT ROWID;
           CREATE TABLE trade(scope TEXT,id TEXT,body TEXT NOT NULL,PRIMARY KEY(scope,id)) WITHOUT ROWID;''')
    def __enter__(self):return self
    def __exit__(self,*args):self.db.close();self.tmp.cleanup()
    def get(self,ns,k):
        r=self.db.execute('SELECT body FROM rec WHERE ns=? AND k=?',(ns,k)).fetchone()
        return json.loads(r[0]) if r else None
    def iterate(self,ns):
        for (raw,) in self.db.execute('SELECT body FROM rec WHERE ns=? ORDER BY k',(ns,)):yield json.loads(raw)
    def trade_scope(self,x):
        m=x['meta'];return canonical([m['provider'],m['market'],m['ticker'],x['session']])
    def trade(self,x,r):
        a=self.db.execute('SELECT body FROM trade WHERE scope=? AND id=?',(self.trade_scope(x),r['id'])).fetchone()
        return json.loads(a[0]) if a else None
    def add(self,tag,x):
        ns,k,e=normalize(tag,x)
        try:self.db.execute('INSERT INTO rec VALUES(?,?,?)',(ns,k,canonical(e)))
        except sqlite3.IntegrityError as err:raise ValueError('duplicate archive key') from err
        if ns=='ticks':
            p=e['payload'];scope=self.trade_scope(p)
            for r in p['rows']:
                old=self.trade(p,r);need(old is None or old==r,'conflicting staged trade')
                if old is None:self.db.execute('INSERT INTO trade VALUES(?,?,?)',(scope,r['id'],canonical(r)))
    def load(self,path):
        counts={k:0 for k in TABLES};h='0'*64;rawhash=hashlib.sha256();total=0;size=0
        with open(path,'rb') as f:
            def line():
                nonlocal size
                b=f.readline(MAX_LINE+1)
                if not b:return None
                need(len(b)<=MAX_LINE and b.endswith(b'\n'),'oversize or truncated NDJSON line')
                rawhash.update(b);size+=len(b)
                return b[:-1].decode('utf-8',errors='strict')
            first=line();need(first is not None,'empty archive')
            head=strict_json(first);need(head.get('schema')=='moex-full-backup-v1' and head.get('type')=='header','invalid full header')
            h=js_hash([h,first])
            while True:
                text=line();need(text is not None,'missing footer')
                e=strict_json(text)
                if e.get('type')=='footer':
                    need(e.get('sha256Chain')==h and e.get('counts')==counts and e.get('total')==total,'backup checksum or counts mismatch')
                    need(line() is None,'trailing bytes');break
                tag=e.get('table');need(e.get('type')=='record' and tag in counts,'invalid backup record')
                self.add(tag,e['value']);h=js_hash([h,text]);counts[tag]+=1;total+=1
                if total%1000==0:self.db.commit()
        self.db.commit()
        self.report={'sha256':rawhash.hexdigest(),'sha256Chain':h,'bytes':size,'total':total,'counts':counts}
        return self.report
    def validate_refs(self,repo,c):
        def ref(ns,k):
            r=self.get(ns,k);return r['payload'] if r else repo.latest(c,ns,k)
        # Optimize lookups of staged metadata; repeated references to already existing DB rows still bounded.
        for e in self.iterate('bulk/bars'):
            m=ref('bulk/meta',e['series']);need(m and m.get('from') is not None and m.get('to') is not None and m['from']<=e['t']<=m['to'],'bar outside series metadata')
        for e in self.iterate('bulk/jobs'):
            for lane in [e['payload'],*e['payload']['deferred']]:
                if lane.get('itemKey'):
                    cat=ref('bulk/catalog',lane['itemKey']);need(cat and lane['item']<=len(cat['items']),'queue catalog missing')
        for e in self.iterate('tickstate'):
            p=e['payload']
            for r in p['rows']:need(self.trade(p,r)==r or repo.trade_exists(c,p['meta'],p['session'],r),'tickstate references absent trade')
    def publish(self,repo,preview=True,expected=None):
        need(hasattr(self,'report'),'stage has not been validated')
        need(preview or expected==self.report['sha256'],'preview file hash mismatch')
        results={}
        def add(s):results[s]=results.get(s,0)+1
        with repo.connect() as c:
            repo.lock(c)
            self.validate_refs(repo,c)
            # All SQL changes in ONE transaction. No staging rows visible as market data.
            for b in self.iterate('D1'):
                for receipt in repo.write([b],preview,c):add(receipt['status'])
            for ns in ('bulk/catalog','bulk/meta','bulk/bars','ticks','tickstate','snapshot','public','news','bulk/jobs'):
                for part in chunks(self.iterate(ns)):
                    if ns=='ticks':
                        for e in part:repo.trade_rows(c,e['payload'],preview)
                    for s in repo.put_many(c,part,preview,conflict=ns not in ('snapshot','public','news')):add(s)
                    if ns=='bulk/meta' and not preview:
                        for e in part:
                            m=e['payload'];repo.add_instrument(c,dict(provider=m['id'],instrument=m['symbol'],venue='unknown',board=m['board'],currency='unknown',unit='unknown',adjustment='unknown',timeframe=m['tf'],variant=m['sig']))
            pub=None if preview else c.execute('SELECT coalesce(max(id),0) FROM moex417.publication').fetchone()[0]
        return {**self.report,'results':results,'committed':not preview,'publication':pub}
def main():
    ap=argparse.ArgumentParser();ap.add_argument('file');ap.add_argument('--inspect-only',action='store_true');ap.add_argument('--apply-sha256');ap.add_argument('--stage-dir');a=ap.parse_args()
    need(not(a.inspect_only and a.apply_sha256),'inspect cannot apply')
    with Stage(a.stage_dir) as stage:
        report=stage.load(a.file)
        if a.inspect_only:result={**report,'databaseChecked':False,'committed':False}
        else:
            from integrity_repository import IntegrityRepository
            repo=IntegrityRepository(os.environ.get('MOEX418_DSN') or getpass.getpass('Runtime DSN: '));repo.health()
            result=stage.publish(repo,not a.apply_sha256,a.apply_sha256)
        print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
