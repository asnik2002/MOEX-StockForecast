"""Free bounded exact-byte download; no retries or arbitrary URL, no API key stored."""
import argparse,json,pathlib,urllib.request,urllib.parse,re,hashlib
from reference419 import MAX,evidence,preview,isin_check
import base64
def download(provider,query,offset=0):
    need=lambda x: (_ for _ in ()).throw(ValueError('invalid query')) if not x else None
    context={}
    if provider=='openfigi-v3':
        need(isin_check(query));context={'jobs':[{'idType':'ID_ISIN','idValue':query}]}
        req=urllib.request.Request('https://api.openfigi.com/v3/mapping',json.dumps(context['jobs']).encode(),{'Content-Type':'application/json','Accept':'application/json'})
    elif provider=='moex-securities':
        need(0<=offset<=1000000 and len(query)<=80)
        url='https://iss.moex.com/iss/securities.json?'+urllib.parse.urlencode({'q':query,'start':offset,'iss.meta':'off'})
        req=urllib.request.Request(url)
    elif provider=='moex-dividends':
        need(re.fullmatch(r'[-A-Za-z0-9._:=]{1,64}',query))
        req=urllib.request.Request('https://iss.moex.com/iss/securities/'+urllib.parse.quote(query,safe='')+'/dividends.json?iss.meta=off')
    else:raise ValueError('unknown provider')
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):raise ValueError('unexpected redirect')
    with urllib.request.build_opener(NoRedirect).open(req,timeout=30) as r:
        raw=r.read(MAX+1)
    e=evidence(provider,base64.b64encode(raw).decode(),context)
    return raw,context,preview(e)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('provider');p.add_argument('query');p.add_argument('output');p.add_argument('--offset',type=int,default=0);a=p.parse_args()
    raw,ctx,report=download(a.provider,a.query,a.offset)
    f=pathlib.Path(a.output);side=f.with_suffix(f.suffix+'.context.json')
    if f.exists() or side.exists():raise ValueError('refusing overwrite')
    with f.open('xb') as w:w.write(raw)
    with side.open('x',encoding='utf8') as w:json.dump(ctx,w,ensure_ascii=False)
    print(json.dumps(report,ensure_ascii=False,indent=2))
