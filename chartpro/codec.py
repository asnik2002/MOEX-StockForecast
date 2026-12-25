"""Versioned little-endian OHLCV columns in a JSON-safe base64 envelope."""
import base64, math, struct, json
from dataclasses import dataclass

HTTP_TYPE="application/vnd.moex.ohlcv-v1"
@dataclass(frozen=True)
class BinaryChartResponse:
    body: bytes

def raw_columns(rows):
    n=len(rows)
    if n>20000: raise ValueError('Column limit exceeded')
    last=-1;columns=[[] for _ in range(6)]
    for r in rows:
        t=r.get('t');o,h,l,c,v=(r.get(k) for k in ('o','h','l','c','v'))
        if type(t) not in (int,float) or not math.isfinite(t) or t<=last or t>2**53-1 or int(t)!=t:
            raise ValueError('Invalid or unordered timestamp')
        if not all(type(a) in (int,float) and math.isfinite(a) for a in (o,h,l,c)) or l>min(o,c) or h<max(o,c):
            raise ValueError('Invalid OHLC bounds')
        if v is None:v=float('nan')
        elif type(v) not in (int,float) or not math.isfinite(v) or v<0:raise ValueError('Invalid column volume')
        for column,value in zip(columns,(t,o,h,l,c,v)):column.append(value)
        last=t
    fmt='<'+ 'd'*n
    return b''.join(struct.pack(fmt,*col) for col in columns)

def encode_columns(rows):
    return {'format':'ohlcv-f64le-v1','count':len(rows),'data':base64.b64encode(raw_columns(rows)).decode('ascii')}

def encode_http(result):
    rows=result['rows'];raw=raw_columns(rows)
    meta=json.dumps({**{k:v for k,v in result.items() if k!='rows'},'count':len(rows)},ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
    if len(meta)>8192:raise ValueError('Chart metadata limit exceeded')
    return BinaryChartResponse(b'SF82'+struct.pack('<I',len(meta))+meta+raw)
