"""Explicit public endpoints only; writes exact bytes + manifest, never imports."""
import argparse,hashlib,json,pathlib,urllib.request,urllib.parse,re
from datetime import datetime,timezone
from source424 import MAX
from model import day,need
def fetch(provider,folder,ticker=None,board=None,start=None,end=None):
    if provider=='moex-history':
        need(all(isinstance(k,str) and re.fullmatch(r'[A-Za-z0-9_.-]{1,64}',k) for k in (ticker,board)),'ticker/board')
        need(day(start)<=day(end),'range')
        url=f'https://iss.moex.com/iss/history/engines/stock/markets/shares/boards/{board}/securities/{ticker}.json?'+urllib.parse.urlencode({'from':start,'till':end,'iss.meta':'off'})
    elif provider=='cbr-daily':
        url='https://www.cbr.ru/scripts/XML_daily.asp?'+urllib.parse.urlencode({'date_req':datetime.strptime(day(start),'%Y-%m-%d').strftime('%d/%m/%Y')})
    else:raise ValueError('provider')
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*a,**k):raise ValueError('redirect refused')
    p=pathlib.Path(folder);p.mkdir(exist_ok=False)
    m={'url':url,'provider':provider,'status':'failed','coverageComplete':False}
    try:
        with urllib.request.build_opener(NoRedirect).open(url,timeout=12) as r:
            need(r.status==200,'HTTP status');raw=r.read(MAX+1)
        need(0<len(raw)<=MAX,'size');(p/'raw.data').write_bytes(raw)
        m.update(status='downloaded-unreviewed',sha256=hashlib.sha256(raw).hexdigest(),observedAt=datetime.now(timezone.utc).isoformat(),note='single page only; no coverage claim')
    except Exception as e:m['reason']=type(e).__name__+': '+str(e)[:180]
    (p/'manifest.json').write_text(json.dumps(m,indent=2));return m
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('provider');a.add_argument('folder');a.add_argument('--ticker');a.add_argument('--board');a.add_argument('--start',required=True);a.add_argument('--end');x=a.parse_args();m=fetch(**vars(x));print(m);raise SystemExit(m['status']=='failed')
