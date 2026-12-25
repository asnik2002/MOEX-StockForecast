"""Bounded SQL parameter batches and pure conflict decisions."""
from model import need,canonical
def chunks(items,max_rows=500,max_bytes=8*1024*1024):
    out=[];size=2
    for x in items:
        n=len(canonical(x).encode())+1
        if out and (len(out)>=max_rows or size+n>max_bytes):
            yield out;out=[];size=2
        out.append(x);size+=n
    if out:yield out
def decide(e,old,conflict=False):
    if old is None:return 'inserted'
    if old==e['payload']:return 'duplicate'
    if conflict:raise ValueError('existing record conflict: '+e['ns'])
    if e['ns'] in ('snapshot','public','news'):
        if old['updatedAt']>e['updated']:return 'older_skipped'
        need(old['updatedAt']!=e['updated'],'conflicting same-time market payload')
    return 'inserted'
