"""Read-only preview then add-only file repair, limited to the existing file series."""
from datetime import datetime,timezone
from model import batch,digest,need
from repository444 import ArchiveGapFillRepository,POINT_FIELDS
from review420 import sha

class ArchiveFileGapRepository(ArchiveGapFillRepository):
    def health(self):
        return {**super().health(),'archiveD1FileFill':True}

    def file_template(self,x):
        t=self._gap_target(x,source='file')
        return {'schema':'moex-d1-file-gap-v1','seriesKey':t['key'],'dimensions':t['dimensions'],
                'dates':t['dates'],'rows':[]}

    def _checked_file(self,x,now):
        need(isinstance(x,dict) and set(x)=={'request','file'},'exact file preview fields required')
        t=self._gap_target(x['request'],source='file')
        f=x['file']
        need(isinstance(f,dict) and set(f)=={'schema','seriesKey','dimensions','dates','rows'} and f['schema']=='moex-d1-file-gap-v1',
             'invalid JSON file repair format')
        need(f['seriesKey']==t['key'] and f['dimensions']==t['dimensions'] and f['dates']==t['dates'],
             'file series, dimensions or date list differs from the selected range')
        incoming=f['rows'];need(isinstance(incoming,list) and 1<=len(incoming)<=30,'file must contain 1–30 candles')
        seen=set();rows=[]
        for v in incoming:
            need(isinstance(v,dict) and set(v)==POINT_FIELDS,'exact candle columns required')
            d=v['date'];need(isinstance(d,str) and d in t['dates'] and d not in seen and v['board']==t['meta']['board'],
                'duplicate, out-of-scope or different-board candle')
            seen.add(d);rows.append({**v,**t['dimensions'],'retrievedAt':now.isoformat(timespec='milliseconds')})
        rows.sort(key=lambda r:r['date'])
        q=batch({'meta':t['meta'],'window':{'from':t['from'],'to':t['to']},'rows':rows,
                 'at':int(now.timestamp()*1000),'complete':False,'quality':{'sourceRows':len(rows),'validRows':len(rows)}})
        need(q['dimensions']==t['dimensions'],'normalized quote dimensions differ')
        approval=digest([x['request'],t['dimensions'],t['dates'],
                         [{k:v for k,v in r.items() if k!='retrievedAt'} for r in q['rows']]])
        return q,{'kind':'moex-d1-file-gap-preview','approval':approval,'dates':sorted(seen),
                  'notInFile':[d for d in t['dates'] if d not in seen],'written':False}

    def file_preview(self,x):
        return self._checked_file(x,datetime.now(timezone.utc))[1]

    def file_append(self,x):
        need(isinstance(x,dict) and set(x)=={'request','file','approval'} and sha(x['approval']),'preview approval required')
        with self.connect() as c:
            self.lock(c)
            now=c.execute('SELECT clock_timestamp()').fetchone()[0].astimezone(timezone.utc)
            q,pre=self._checked_file({'request':x['request'],'file':x['file']},now)
            need(pre['approval']==x['approval'],'file changed since preview')
            # A second read-only preflight inside _checked_file verified the selected dates
            # while this transaction owns the publication lock. All cooperating writers wait.
            receipt=self.write([q],connection=c)[0]
            need(receipt['status']=='inserted','file gap no longer insertable')
        return {**pre,'kind':'moex-d1-file-gap-insert','written':True,'receipt':receipt}
