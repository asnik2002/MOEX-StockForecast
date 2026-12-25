"""All-or-nothing local D1 CSV batch, matched only against current review windows."""
import base64,binascii,csv,io
from datetime import datetime,timezone
from model import digest,need
from review420 import sha
from repository446 import ArchiveCsvGapRepository,FIELDS,LIMIT
MAX_FILES=8
MAX_BYTES=2*1024*1024

def scan(item):
    need(isinstance(item,dict) and set(item)=={'comparison','base64'} and isinstance(item['comparison'],dict),'comparison and CSV required')
    q=item['comparison'];need('originId' in q and q['originId'] is None,'current comparison required')
    v=item['base64'];need(isinstance(v,str) and 0<len(v)<=4*((LIMIT+2)//3),'CSV size limit')
    try:raw=base64.b64decode(v,validate=True);s=raw.decode('utf-8-sig')
    except (ValueError,binascii.Error):raise ValueError('invalid CSV encoding') from None
    need(0<len(raw)<=LIMIT and '\x00' not in s,'CSV size or NUL')
    first=s.splitlines()[0] if s.splitlines() else ''
    sep=';' if first==';'.join(FIELDS) else ',' if first==','.join(FIELDS) else None
    need(sep,'exact CSV template header required')
    keys=set();dates=set()
    try:
        reader=csv.reader(io.StringIO(s,newline=''),delimiter=sep,strict=True)
        next(reader)
        for row in reader:
            if not row:continue
            need(len(row)==len(FIELDS),'CSV row width')
            keys.add(row[0]);need(row[6] not in dates,'duplicate CSV date');dates.add(row[6])
            need(len(keys)==1 and len(dates)<=30,'one series and up to 30 dates per file')
    except csv.Error:raise ValueError('malformed CSV') from None
    need(len(keys)==1 and dates,'empty CSV')
    return next(iter(keys)),dates,len(raw)

class ArchiveBatchGapRepository(ArchiveCsvGapRepository):
    def health(self):return {**super().health(),'archiveD1CsvBatch':True}
    def _batch_plan(self,items,now):
        need(isinstance(items,list) and 1<=len(items)<=MAX_FILES,'1–8 CSV files required')
        need(sum(len(i.get('base64','')) for i in items if isinstance(i,dict) and isinstance(i.get('base64'),str))<=4*((MAX_BYTES+2)//3)+4*MAX_FILES,'total encoded CSV limit')
        batches=[];entries=[];windows=[];total=0;plans={}
        for i,item in enumerate(items):
            try:
                key,dates,size=scan(item);total+=size
                need(total<=MAX_BYTES,'total CSV limit 2 MiB')
                q=item['comparison'];qid=digest(q)
                if qid not in plans:plans[qid]=self.archive_calendar_comparison(q)['reviewPlan']
                p=plans[qid];need(p['mode']=='manual-review','current review plan required')
                matches=[w for w in p['windows'] if p['sources'][w['side']]['key']==key
                         and p['sources'][w['side']]['provider']=='file'
                         and dates<={d['date'] for d in w['dates']}]
                need(len(matches)==1,'CSV does not match exactly one current file gap')
                w=matches[0];a,b=w['from'],w['to']
                need(not any(k==key and a<=hi and b>=lo for k,lo,hi in windows),'overlapping or duplicate file gap')
                request={'comparison':q,'target':{'key':key,'from':a,'to':b}}
                batch,pre=self._checked_csv({'request':request,'base64':item['base64']},now)
                windows.append((key,a,b));batches.append(batch)
                entries.append({**pre,'index':i,'key':key,'from':a,'to':b,'status':'ready','ticker':batch['meta']['ticker'],'dimensions':batch['dimensions'],'calendarBinding':digest([w['basis'],w['dates']])})
            except ValueError as e:entries.append({'index':i,'status':'rejected','error':str(e)[:250]})
        ready=len(batches)==len(items)
        # A rejected file blocks the entire batch. No partial publication.
        return batches,{'kind':'moex-d1-csv-batch-preview','written':False,'ready':ready,'entries':entries,
                        'rows':sum(len(e.get('dates',[])) for e in entries),
                        'remainingSelectedDates':sum(len(e.get('notInFile',[])) for e in entries),
                        'approval':digest(['csv447',items,[[e['approval'],e['calendarBinding']] for e in entries]]) if ready else None}
    def csv_batch_preview(self,x):
        need(isinstance(x,dict) and set(x)=={'items'},'exact batch preview fields required')
        return self._batch_plan(x['items'],datetime.now(timezone.utc))[1]
    def csv_batch_append(self,x):
        need(isinstance(x,dict) and set(x)=={'items','approval'} and sha(x['approval']),'batch approval required')
        with self.connect() as c:
            self.lock(c)
            now=c.execute('SELECT clock_timestamp()').fetchone()[0].astimezone(timezone.utc)
            batches,pre=self._batch_plan(x['items'],now)
            need(pre['ready'] and pre['approval']==x['approval'],'batch changed or invalid; preview again')
            receipts=self.write(batches,connection=c)
            need(len(receipts)==len(batches) and all(r['status']=='inserted' for r in receipts),'batch not entirely inserted')
        return {**pre,'kind':'moex-d1-csv-batch-insert','written':True,'receipts':receipts}
