"""Download cursor-complete ISS pages into an exclusive directory. No SQL writes."""
import argparse,urllib.request,urllib.parse,json,pathlib,re,hashlib
from datetime import datetime,timezone,date
from model import need,day
from source425 import cursor,MAX_TOTAL
from source424 import MAX
def fetch(folder,ticker,board,start,end):
    need(all(re.fullmatch(r'[A-Za-z0-9_.-]{1,64}',s) for s in (ticker,board)) and 0<=(date.fromisoformat(day(end))-date.fromisoformat(day(start))).days<=3660,'scope')
    p=pathlib.Path(folder);p.mkdir(exist_ok=False);m={'status':'failed','scope':dict(ticker=ticker,board=board,start=start,end=end),'pages':[],'coverageComplete':False}
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*a,**kw):raise ValueError('redirect refused')
    try:
        i=0;total=None;size=0
        for _ in range(200):
            url=f'https://iss.moex.com/iss/history/engines/stock/markets/shares/boards/{board}/securities/{ticker}.json?'+urllib.parse.urlencode({'from':start,'till':end,'iss.meta':'off','start':i})
            with urllib.request.build_opener(NoRedirect).open(url,timeout=12) as r:
                need(r.status==200,'HTTP status');raw=r.read(MAX+1)
            size+=len(raw);need(0<len(raw)<=MAX and size<=MAX_TOTAL,'size')
            f=f'page-{i:06d}.json';(p/f).write_bytes(raw)
            m['pages'].append(dict(offset=i,file=f,sha256=hashlib.sha256(raw).hexdigest(),observedAt=datetime.now(timezone.utc).isoformat(),url=url))
            t,n=cursor(raw,i);need(total is None or t==total,'total changed');total=t;i+=n
            if i>=total:m.update(status='cursor-complete-unreviewed',total=t);break
        else:raise ValueError('page cap reached')
    except Exception as e:m['reason']=type(e).__name__+': '+str(e)[:180]
    (p/'manifest.json').write_text(json.dumps(m,indent=2));return m
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('folder');a.add_argument('ticker');a.add_argument('board');a.add_argument('start');a.add_argument('end');x=a.parse_args();m=fetch(**vars(x));print(m);raise SystemExit(m['status']=='failed')
