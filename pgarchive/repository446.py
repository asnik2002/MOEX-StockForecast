"""CSV D1 gap repair: explicit identity, strict parser, raw bytes bound to preview."""
import base64,binascii,csv,hashlib,io,re
from datetime import datetime,timezone
from model import need,digest
from repository445 import ArchiveFileGapRepository
from review420 import sha

LIMIT=512*1024
FIELDS=('seriesKey','board','currency','unit','adjustment','venue','date','open','high','low','close','volume','value','trades')
NUMS=('open','high','low','close','volume','value','trades')

def csv_template(t):
    buf=io.StringIO(newline='');w=csv.DictWriter(buf,fieldnames=FIELDS,delimiter=';',lineterminator='\r\n')
    w.writeheader()
    for d in t['dates']:w.writerow({'seriesKey':t['key'],**t['dimensions'],'date':d})
    return '\ufeff'+buf.getvalue()

def parse_csv(raw,t):
    need(isinstance(raw,bytes) and 0<len(raw)<=LIMIT,'CSV size limit 512 KiB')
    try:text=raw.decode('utf-8-sig')
    except UnicodeDecodeError:raise ValueError('CSV must be UTF-8 (BOM allowed)') from None
    need('\x00' not in text,'NUL in CSV')
    first=text.splitlines()[0] if text.splitlines() else ''
    delim=';' if first==';'.join(FIELDS) else ',' if first==','.join(FIELDS) else None
    need(delim,'exact CSV template header required')
    rows=[];seen=set()
    try:
        r=csv.reader(io.StringIO(text,newline=''),delimiter=delim,strict=True)
        need(tuple(next(r))==FIELDS,'CSV header')
        for a in r:
            if not a:continue
            need(len(a)==len(FIELDS),'CSV row width')
            v=dict(zip(FIELDS,a));d=v['date']
            need(d in t['dates'] and d not in seen,'duplicate or out-of-scope CSV date');seen.add(d)
            need(v['seriesKey']==t['key'] and all(v[k]==t['dimensions'][k] for k in ('board','currency','unit','adjustment','venue')),'CSV series or dimensions differ')
            if all(v[k]=='' for k in NUMS):continue # unused template row
            o={'date':d,'board':v['board']}
            for k in NUMS:
                s=v[k]
                if k in ('volume','value','trades') and s in ('','null'):o[k]=None;continue
                # Semicolon Excel format allows either decimal comma or decimal point, no thousands or exponent.
                pattern=r'(?:0|[1-9][0-9]{0,30})(?:[.,][0-9]{1,15})?' if delim==';' else r'(?:0|[1-9][0-9]{0,30})(?:\.[0-9]{1,15})?'
                need(re.fullmatch(pattern,s),f'invalid numeric CSV field {k} on {d}')
                o[k]=float(s.replace(',','.'))
            rows.append(o)
    except csv.Error as e:raise ValueError('Malformed CSV: '+str(e)[:100]) from None
    need(1<=len(rows)<=30,'CSV must contain 1–30 filled candles')
    return {'schema':'moex-d1-file-gap-v1','seriesKey':t['key'],'dimensions':t['dimensions'],'dates':t['dates'],'rows':rows}

class ArchiveCsvGapRepository(ArchiveFileGapRepository):
    def health(self):return {**super().health(),'archiveD1CsvFill':True}
    def csv_template(self,x):
        t=self._gap_target(x,source='file')
        return {'kind':'moex-d1-csv-template','csv':csv_template(t),'dates':t['dates'],'written':False}
    def _checked_csv(self,x,now):
        need(isinstance(x,dict) and set(x)=={'request','base64'} and isinstance(x['base64'],str) and len(x['base64'])<=4*((LIMIT+2)//3),'CSV preview fields/size')
        try:raw=base64.b64decode(x['base64'],validate=True)
        except (ValueError,binascii.Error):raise ValueError('invalid base64 CSV') from None
        t=self._gap_target(x['request'],source='file')
        f=parse_csv(raw,t)
        q,pre=self._checked_file({'request':x['request'],'file':f},now)
        h=hashlib.sha256(raw).hexdigest()
        return q,{**pre,'kind':'moex-d1-csv-gap-preview','rawSha256':h,'approval':digest(['csv446',h,pre['approval']])}
    def csv_preview(self,x):return self._checked_csv(x,datetime.now(timezone.utc))[1]
    def csv_append(self,x):
        need(isinstance(x,dict) and set(x)=={'request','base64','approval'} and sha(x['approval']),'CSV preview approval required')
        with self.connect() as c:
            self.lock(c)
            now=c.execute('SELECT clock_timestamp()').fetchone()[0].astimezone(timezone.utc)
            q,pre=self._checked_csv({'request':x['request'],'base64':x['base64']},now)
            need(pre['approval']==x['approval'],'CSV bytes or archive changed since preview')
            receipt=self.write([q],connection=c)[0]
            need(receipt['status']=='inserted','CSV gap no longer insertable')
        return {**pre,'kind':'moex-d1-csv-gap-insert','written':True,'receipt':receipt}
