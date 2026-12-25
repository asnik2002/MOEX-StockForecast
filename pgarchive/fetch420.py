"""Fetch MOEX search pages with exact bytes, declared page offset and explicit completeness.
No API credentials; no overwrite. Uses the fixed-url 419 downloader.
"""
import argparse,json,pathlib,hashlib
from fetch419 import download
from reference419 import parse,table,figi_check,isin_check
from model import need

def pages(query,out,max_pages=30,fetch=download):
    need(type(max_pages) is int and 1<=max_pages<=100,'invalid page cap')
    out=pathlib.Path(out);out.mkdir(exist_ok=False,parents=False)
    manifest={'query':query,'pages':[],'complete':False,'reason':'page cap or interrupted'}
    def checkpoint():
        # Unique immutable checkpoint at each step; no replacement.
        p=out/('manifest-%04d.json'%len(manifest['pages']))
        if not p.exists():p.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
    offset=0;seen=set()
    for i in range(max_pages):
        try:
            raw,ctx,preview=fetch('moex-securities',query,offset)
            doc=parse(raw);items=list(table(doc,'securities'));h=hashlib.sha256(raw).hexdigest()
            need(h not in seen,'repeated response page');seen.add(h)
            f=out/('page-%06d.json'%offset);f.write_bytes(raw)
            manifest['pages'].append(dict(offset=offset,file=f.name,sha256=h,rows=len(items),valid=len(preview['items']),rejected=len(preview['rejected'])))
            if not items:manifest.update(complete=True,reason='empty terminal response');break
            offset+=len(items)
            checkpoint()
        except Exception as e:
            manifest['reason']='provider/validation failure: '+type(e).__name__+': '+str(e)[:160];break
    (out/'manifest-final.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
    return manifest

def venue(items,isin,exchange):
    need(isin_check(isin) and isinstance(exchange,str) and 1<=len(exchange)<=16,'invalid ISIN/exchange')
    matches=[x for x in items if x.get('isin')==isin and x.get('exchCode')==exchange and figi_check(x.get('figi'))]
    # Distinct FIGI, never infer instrument by ticker or auto-approve.
    return {'isin':isin,'exchange':exchange,'candidates':matches,'distinctFIGI':sorted({x['figi'] for x in matches}),'approved':False}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('query');p.add_argument('output');p.add_argument('--max-pages',type=int,default=30);a=p.parse_args();print(json.dumps(pages(a.query,a.output,a.max_pages),ensure_ascii=False,indent=2))
