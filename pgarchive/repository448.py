"""Durable explicit import jobs, append-only events and atomic receipts."""
import base64,binascii,hashlib,json,re
from datetime import datetime,timezone
from model import canonical,digest,need
from repository447 import ArchiveBatchGapRepository,MAX_FILES,MAX_BYTES,LIMIT
ID=re.compile(r'[a-f0-9]{32}')
def jobid(v):
    need(isinstance(v,str) and ID.fullmatch(v),'invalid import job id');return v
def bound(items):
    need(isinstance(items,list) and 1<=len(items)<=MAX_FILES,'1–8 CSV files required')
    need(len(canonical(items).encode())<=3*1024*1024,'request size limit')
    total=0;files=[]
    for x in items:
        need(isinstance(x,dict) and set(x)=={'comparison','base64'} and isinstance(x['comparison'],dict),'invalid import item')
        s=x['base64'];need(isinstance(s,str) and len(s)<=4*((LIMIT+2)//3),'file limit')
        try:r=base64.b64decode(s,validate=True)
        except (ValueError,binascii.Error):raise ValueError('invalid base64') from None
        need(0<len(r)<=LIMIT,'file size limit');total+=len(r)
        files.append({'sha256':hashlib.sha256(r).hexdigest(),'bytes':len(r),'comparisonSha256':digest(x['comparison'])})
    need(total<=MAX_BYTES,'total CSV limit')
    return digest(items),files
class ImportEvidenceRepository(ArchiveBatchGapRepository):
    def health(self):
        old=super().health()
        with self.connect() as c:
            need(c.execute('SELECT version FROM moex448.schema_version').fetchall()==[(14,)],'apply schema 14 and grants')
            r=c.execute("""SELECT has_schema_privilege(current_user,'moex448','CREATE'),
              has_table_privilege(current_user,'moex448.import_event','UPDATE,DELETE,TRUNCATE'),
              has_table_privilege(current_user,'moex448.schema_version','INSERT,UPDATE,DELETE,TRUNCATE'),
              has_table_privilege(current_user,'moex448.import_event','INSERT')""").fetchone()
            need(r and not any(r[:3]) and r[3],'invalid import journal runtime privileges')
        return {**old,'version':14,'archiveImportEvidence':True}
    def _event(self,c,i,phase,h,p,raw=None):
        c.execute("""INSERT INTO moex448.import_event(job_id,phase,request_sha,payload_text,digest,raw_text)
                     VALUES(%s,%s,%s,%s,%s,%s)""",(i,phase,h,canonical(p),digest([i,phase,h,p]),canonical(raw) if raw is not None else None))
        return self._get(c,i)
    def _get(self,c,i,pub=None,cutoff=None,raw=False):
        r=c.execute("""SELECT phase,request_sha,payload_text,digest,publication,recorded_at,
          raw_text IS NOT NULL,CASE WHEN %s THEN raw_text ELSE NULL END
          FROM moex448.import_event WHERE job_id=%s AND (%s::bigint IS NULL OR publication<=%s)
          AND (%s::timestamptz IS NULL OR recorded_at<=%s) ORDER BY publication DESC LIMIT 1""",
          (raw,i,pub,pub,cutoff,cutoff)).fetchone()
        if not r:return None
        phase,h,s,d,p,t,has_raw,b=r;v=json.loads(s)
        need(digest([i,phase,h,v])==d,'import journal integrity mismatch')
        ans={'id':i,'status':phase,'requestSha256':h,'publication':p,'recordedAt':t.isoformat(),'evidenceSha256':d,'retained':has_raw or v.get('retained',False),'data':v}
        if b is not None:
            items=json.loads(b);need(bound(items)[0]==h,'retained CSV integrity mismatch');ans['items']=items
        return ans
    def import_prepare(self,x):
        need(isinstance(x,dict) and set(x)=={'id','items','retain'} and type(x['retain']) is bool,'exact prepare fields required')
        i=jobid(x['id']);items=x['items'];h,files=bound(items)
        with self.connect() as c:
            self.lock(c);old=self._get(c,i)
            if old:
                need(old['requestSha256']==h and old['retained']==x['retain'],'job ID already bound to other request')
                return old
            try:_,pre=self._batch_plan(items,datetime.now(timezone.utc))
            except ValueError as e:pre={'ready':False,'error':str(e)[:250]}
            keep=x['retain'] and pre['ready']
            # retain is the requested policy even if validation rejected; rawStored is actual state.
            p={'files':files,'preview':pre,'retained':x['retain'],'rawStored':keep}
            return self._event(c,i,'prepared' if pre['ready'] else 'rejected',h,p,items if keep else None)
    def import_commit(self,x):
        need(isinstance(x,dict) and set(x) in ({'id','approval'},{'id','approval','items'}),'exact commit fields required')
        i=jobid(x['id'])
        with self.connect() as c:
            self.lock(c);old=self._get(c,i,raw=True);need(old,'unknown import job')
            h=old['requestSha256'];v=old['data'];pre=v['preview']
            need(pre.get('approval') and x['approval']==pre['approval'],'approval differs from prepared job')
            if 'items' in x:need(bound(x['items'])[0]==h,'CSV request does not match job')
            if old['status']!='prepared':
                old.pop('items',None);return old
            items=x.get('items',old.get('items'));need(items is not None,'resend original CSV or use retained job')
            try:
                with c.transaction():
                    now=c.execute('SELECT clock_timestamp()').fetchone()[0].astimezone(timezone.utc)
                    batches,checked=self._batch_plan(items,now)
                    need(checked['ready'] and checked['approval']==pre['approval'],'batch changed; new preview required')
                    receipts=self.write(batches,connection=c)
                    need(len(receipts)==len(batches) and all(r['status']=='inserted' for r in receipts),'batch not entirely inserted')
                    return self._event(c,i,'committed',h,{**v,'receipts':receipts,'rows':checked['rows']})
            except ValueError as e:
                # Savepoint rolled back all quote inserts. Publish rejection separately in same outer transaction.
                return self._event(c,i,'rejected',h,{**v,'error':str(e)[:250]})
    def _cutoff(self,c,x):
        oid=x.get('originId')
        if oid is None:return None,None
        need(type(oid) is int and oid>0,'invalid origin')
        r=c.execute('SELECT publication,captured_at FROM moex419.origin WHERE id=%s',(oid,)).fetchone()
        need(r,'unknown origin');return r
    def import_status(self,x):
        need(isinstance(x,dict) and set(x)=={'id','originId'},'exact status fields required')
        with self.connect() as c:
            p,t=self._cutoff(c,x);return self._get(c,jobid(x['id']),p,t)
    def import_history(self,x):
        need(isinstance(x,dict) and set(x)=={'originId'},'exact history fields required')
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            p,t=self._cutoff(c,x)
            ids=c.execute("""SELECT job_id FROM moex448.import_event WHERE (%s::bigint IS NULL OR publication<=%s)
              AND (%s::timestamptz IS NULL OR recorded_at<=%s) GROUP BY job_id ORDER BY max(publication) DESC,job_id LIMIT 101""",(p,p,t,t)).fetchall()
            return {'originId':x['originId'],'truncated':len(ids)>100,'jobs':[self._get(c,i[0],p,t) for i in ids[:100]]}
