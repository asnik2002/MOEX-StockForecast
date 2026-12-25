"""Explicit read-only diagnostics, no SQL updates, no orders."""
from tools.common import *
from downloader.global_adapters import build,KEYED
from downloader.global_ids import GLOBAL,OBS
from downloader.providers import epoch,D,ProviderError
import argparse
def main():
    p=argparse.ArgumentParser();p.add_argument('provider',choices=GLOBAL);p.add_argument('--symbol');p.add_argument('--config',type=Path,default=ROOT/'global_sources.json');p.add_argument('--date',help='UTC date YYYY-MM-DD for archive probe');a=p.parse_args()
    cfg=json.loads(a.config.read_text(encoding='utf8')) if a.config.is_file() else {}
    secret=password(a.provider+' API key') if a.provider in KEYED else ''
    if a.provider=='alpaca':secret=(secret,password('Alpaca API secret'))
    adapter=build(a.provider,secret,cfg.get(a.provider))
    try:
        items,_,bad=adapter.catalog(dict(group=0,offset=0,single=True))
        show({'catalog_page':len(items),'rejected':bad,'sample':[x['symbol'] for x in items[:8]]})
        x=next((x for x in items if x['symbol']==a.symbol),None) if a.symbol else items[0]
        need(x is not None,'Symbol not present in first catalog page')
        import datetime
        lo=int(datetime.datetime.fromisoformat(a.date+'T00:00:00+00:00').timestamp()*1000) if a.date else epoch()-8*D
        hi=min(lo+D-1,epoch()) if a.date else epoch()
        fs=adapter.frames(x,lo,hi)
        show({'symbol':x['symbol'],'frames':fs})
        if fs:
            f=fs[0];lo=f['lo'];hi=min(f['hi'],lo+f['span']-1)
            if a.provider in OBS:rows=adapter.archive(x,f,lo,hi);show({'records':len(rows),'requests':adapter.net.count})
            else:
                rows,n,more,split=adapter.page(x,f,lo,hi);show({'bars':len(rows),'raw':n,'more':more,'split':split,'requests':adapter.net.count})
            need(bool(rows),'No records proven by probe; check range or entitlement')
        else:raise RuntimeError('No timeframe in probe range')
    except ProviderError as e:raise RuntimeError('Read-only probe failed: '+str(e)) from None
if __name__=='__main__':run(main)
