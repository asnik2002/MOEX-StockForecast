"""Filtered keyset journal and evidence inspection; no raw bytes returned."""
import json,re
from datetime import timezone
from model import need,digest
from repository448 import ImportEvidenceRepository,jobid,bound
def page_args(x):
    need(isinstance(x,dict) and set(x)=={'originId','anchor','after','limit','phase','prefix'},'exact journal page fields required')
    need(type(x['limit']) is int and 1<=x['limit']<=50,'page size 1–50')
    need(x['phase'] in ('','prepared','committed','rejected'),'invalid phase')
    need(isinstance(x['prefix'],str) and re.fullmatch(r'[a-f0-9]{0,32}',x['prefix']),'invalid ID prefix')
    a=x['anchor'];need(a is None or type(a) is int and a>=0,'invalid anchor')
    z=x['after']
    need(z is None or isinstance(z,list) and len(z)==2 and a is not None and type(z[0]) is int and 0<=z[0]<=a and jobid(z[1]),'invalid cursor')
    return x
class ImportLifecycleRepository(ImportEvidenceRepository):
    def health(self):
        old=super().health()
        with self.connect() as c:
            need(c.execute('SELECT version FROM moex449.schema_version').fetchall()==[(15,)],'apply schema 15 and grants')
            r=c.execute("""SELECT has_schema_privilege(current_user,'moex449','CREATE'),
               has_table_privilege(current_user,'moex449.retention_receipt','INSERT,UPDATE,DELETE,TRUNCATE'),
               has_table_privilege(current_user,'moex449.schema_version','INSERT,UPDATE,DELETE,TRUNCATE')""").fetchone()
            need(r and not any(r),'unsafe lifecycle runtime grants')
        return {**old,'version':15,'archiveImportLifecycle':True}
    def import_page(self,x):
        q=page_args(x)
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            pub,t=self._cutoff(c,q)
            upper=pub if pub is not None else c.execute('SELECT COALESCE(max(id),0) FROM moex417.publication').fetchone()[0]
            anchor=upper if q['anchor'] is None else q['anchor']
            need(anchor<=upper,'anchor beyond current snapshot')
            after=q['after'];a,j=after if after else (None,None)
            rows=c.execute("""WITH latest AS (
              SELECT DISTINCT ON(job_id) job_id,phase,publication FROM moex448.import_event
              WHERE publication<=%s AND (%s::timestamptz IS NULL OR recorded_at<=%s)
              AND job_id LIKE %s ORDER BY job_id,publication DESC
            ) SELECT job_id,publication FROM latest
              WHERE (%s='' OR phase=%s) AND (%s::bigint IS NULL OR publication<%s OR (publication=%s AND job_id>%s))
              ORDER BY publication DESC,job_id LIMIT %s""",
              (anchor,t,t,q['prefix']+'%',q['phase'],q['phase'],a,a,a,j,q['limit']+1)).fetchall()
            jobs=[self._get(c,i,anchor,t) for i,p in rows[:q['limit']]]
            nxt=[rows[q['limit']-1][1],rows[q['limit']-1][0]] if len(rows)>q['limit'] else None
            return {'anchor':anchor,'originId':q['originId'],'jobs':jobs,'next':nxt}
    def import_verify(self,x):
        need(isinstance(x,dict) and set(x)=={'id'},'exact verify fields')
        i=jobid(x['id'])
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            rows=c.execute('SELECT phase,request_sha,payload_text,digest,raw_text FROM moex448.import_event WHERE job_id=%s ORDER BY publication',(i,)).fetchall()
            need(rows,'unknown job');events=[];hashes=set();rawstate='not-retained';prepared=None
            for phase,h,p,d,raw in rows:
                v=json.loads(p);need(digest([i,phase,h,v])==d,'event digest mismatch');hashes.add(h)
                events.append({'phase':phase,'sha256':d})
                if phase=='prepared':prepared=v
                if raw is not None:
                    actual,files=bound(json.loads(raw));need(actual==h and files==v['files'],'raw CSV fingerprint mismatch');rawstate='verified'
            need(len(hashes)==1,'request hashes disagree')
            rr=c.execute('SELECT request_sha,raw_sha,cutoff,receipt_sha FROM moex449.retention_receipt WHERE job_id=%s',(i,)).fetchone()
            if rr:
                h,raw,cutoff,d=rr;need(h in hashes and digest([i,h,raw,cutoff.astimezone(timezone.utc).isoformat()])==d and rawstate!='verified' and prepared and prepared['rawStored'],'retention receipt mismatch')
                rawstate='purged'
            elif prepared and prepared['rawStored']:need(rawstate=='verified','retained bytes missing without receipt')
            return {'id':i,'events':events,'rawState':rawstate,'consistent':True,'note':'Integrity only; not exchange authenticity.'}
