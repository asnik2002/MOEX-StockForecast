"""Called only by tests/isolated_pg.py after initializing a disposable schema-16 cluster."""
from downloader.engine import Queue,options
from downloader.providers import item,frame,meta,series,D
from tools.common import need
class Synthetic:
    def __init__(self,name):
        self.id=name;self.net=self;self.count=0;self.next_hint=None
        self.instrument=item('QA476','QA476','QA','shares','stock')
    def plan(self):self.count+=1;return ['fixture']
    def catalog(self,p):self.count+=1;return [self.instrument],None,0
    def frames(self,x,lo,hi,**kw):self.count+=1;return [frame('M1','1',D,lo,hi,'fixture'),frame('D1','24',D,lo,hi,'fixture')]
    def page(self,x,f,lo,hi,offset):
        self.count+=1;return [dict(t=lo,o=10,h=12,l=9,c=10 if self.id=='moex' else 11,v=1,final=True)],1,False,False
def test_queue(repo):
    q=Queue(repo);q.check()
    opt=options({'providers':['moex','tbank'],'from':'2024-01-02','to':'2024-01-02'},['moex','tbank'])
    q.create(opt)
    try:q.create(opt)
    except ValueError:pass
    else:raise RuntimeError('duplicate active queue accepted')
    claimed=q.claim('moex');need(claimed['kind']=='catalog','catalog priority')
    q.recover();need(q.status()['state']=='paused','restart must pause')
    need(q.claim('moex') is None,'paused queue claimed')
    q.control('resume',['moex','tbank'])
    adapters=[Synthetic('moex'),Synthetic('tbank')]
    def drain():
        for a in adapters:
            order=[]
            for _ in range(30):
                t=q.claim(a.id)
                if t is None:break
                if t['kind']=='history':order.append(t['payload']['frame']['tf'])
                q.step(t,a)
            else:raise RuntimeError('synthetic queue failed to drain')
            need(sorted(order)==['D1','M1'],'history stages did not drain')
        q.finish_if_done()
        r=q.status();need(r['state']=='done' and not r['errors'],'synthetic queue failed')
    drain()
    for a in adapters:
        f=frame('D1','24',D,opt['lo'],opt['hi'],'fixture');s=series(meta(a.id,a.instrument,f))
        rows=repo.bulk_read(s,opt['lo'],opt['hi'],10)
        need(len(rows)==1 and rows[0]['c']==(10 if a.id=='moex' else 11),'source-separated archive failed')
    with repo.connect() as c:
        need(c.execute('SELECT count(*) FROM moex476.coverage').fetchone()[0]==4,'coverage count')
    q.create(opt);drain()
    need(sum(x['rows'] for x in q.status()['stats'])==0,'closed window unexpectedly downloaded again')
    print('PASS SQL queue restart, isolation, D1 priority, atomic archive/coverage, historical reuse',flush=True)
