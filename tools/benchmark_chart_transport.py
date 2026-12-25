"""Synthetic local CPU/size comparison; no HTTP, browser, DB or market data."""
import sys,json,time,statistics,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from chartpro.codec import encode_columns,encode_http
def main():
    result=[]
    for n in (1000,10000,20000):
        rows=[]
        for i in range(n):
            c=100+math.sin(i/20)
            rows.append(dict(t=1704067200000+i*60000,o=c-.01,h=c+.1,l=c-.1,c=c,v=1000+i))
        packet={'series':'synthetic','rows':rows}
        methods={'json':lambda:json.dumps(packet,separators=(',',':'),allow_nan=False).encode(),
                 'base64':lambda:json.dumps({'series':'synthetic','columns':encode_columns(rows)},separators=(',',':')).encode(),
                 'raw':lambda:encode_http(packet).body}
        for name,encode in methods.items():
            encode();times=[]
            for _ in range(15):
                t=time.perf_counter();body=encode();times.append((time.perf_counter()-t)*1000)
            result.append(dict(rows=n,format=name,bytes=len(body),encodeMedianMs=round(statistics.median(times),3),encodeP95Ms=round(sorted(times)[14],3)))
    print(json.dumps({'scope':'synthetic CPU encode only; no browser, DB or transfer','samples':result},indent=2))
if __name__=='__main__':main()
