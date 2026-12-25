"""Download exact MOEX notice bytes without redirect; evidence only, no board inference."""
import argparse,urllib.request,re,pathlib,hashlib,json
from datetime import datetime,timezone
def fetch(url,folder):
    if not re.fullmatch(r'https://www\.moex\.com/n[0-9]+',url):raise ValueError('only explicit MOEX notice URL')
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):raise ValueError('redirect refused')
    p=pathlib.Path(folder);p.mkdir(exist_ok=False)
    try:
        with urllib.request.build_opener(NoRedirect).open(urllib.request.Request(url,headers={'Accept':'text/html'}),timeout=20) as r:
            if r.status!=200 or 'text/html' not in r.headers.get('Content-Type',''):raise ValueError('unexpected response')
            raw=r.read(8*1024*1024+1)
        if not raw or len(raw)>8*1024*1024:raise ValueError('size')
        (p/'notice.html').write_bytes(raw)
        manifest={'url':url,'sha256':hashlib.sha256(raw).hexdigest(),'observedAt':datetime.now(timezone.utc).isoformat(),'status':'downloaded-unreviewed','boardCalendarComplete':False}
    except Exception as e:
        manifest={'url':url,'status':'failed','reason':type(e).__name__+': '+str(e)[:200],'boardCalendarComplete':False}
    (p/'manifest.json').write_text(json.dumps(manifest,indent=2))
    return manifest
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('url');p.add_argument('folder');a=p.parse_args();r=fetch(a.url,a.folder);print(json.dumps(r));raise SystemExit(r['status']=='failed')
