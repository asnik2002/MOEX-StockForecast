"""Read-only remediation and batched evidence coverage with schema 15."""
import json
from datetime import timezone
from model import need,digest,keymeta
from review420 import sha
from repository450 import ArchiveReconciliationRepository
from remediation451 import compact,compare_plans,classify

class RemediationRepository(ArchiveReconciliationRepository):
    def health(self):return {**super().health(),'archiveRemediation':True}
    def import_remediation(self,x):
        need(isinstance(x,dict) and set(x)=={'comparison'},'exact remediation fields')
        q=x['comparison'];need(isinstance(q,dict),'comparison object required')
        return compact(self.archive_calendar_comparison(q),q)
    def import_remediation_delta(self,x):
        need(isinstance(x,dict) and set(x)=={'comparison','planSha256'} and sha(x['planSha256']),'exact baseline fields required')
        q=x['comparison'];need(isinstance(q,dict) and q.get('originId') is not None,'capture a historical origin first')
        old=self.import_remediation({'comparison':q})
        need(old['planSha256']==x['planSha256'],'baseline digest mismatch; use original captured report')
        new=self.import_remediation({'comparison':{**q,'originId':None}})
        return compare_plans(old,new)
    def import_coverage(self,x):
        need(isinstance(x,dict) and set(x)=={'originId','anchor','after','limit','key'},'exact coverage fields')
        need(type(x['limit']) is int and 1<=x['limit']<=50 and type(x['after']) is int and x['after']>=0,'invalid coverage cursor')
        need(x['anchor'] is None and x['after']==0 or type(x['anchor']) is int and x['anchor']>=0,'invalid anchor')
        k=x['key'];need(isinstance(k,str) and len(k)<=512,'invalid key')
        if k:keymeta(k)
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            p,t=self._cutoff(c,x)
            upper=p if p is not None else c.execute('SELECT COALESCE(max(id),0) FROM moex417.publication').fetchone()[0]
            anchor=upper if x['anchor'] is None else x['anchor'];need(anchor<=upper,'anchor beyond snapshot')
            batches=c.execute("""SELECT b.id,b.series_key,b.digest,b.publication,b.row_count,
              (SELECT count(*) FROM moex416.revision r WHERE r.batch_id=b.id),s.meta,b.migration,
              EXISTS(SELECT 1 FROM moex425.sync_receipt z WHERE z.series_key=b.series_key AND z.batch_digest=b.digest
                AND z.publication<=%s AND (%s::timestamptz IS NULL OR z.observed_at<=%s))
              FROM moex416.batch b JOIN moex416.series s ON s.key=b.series_key
              WHERE b.id>%s AND b.publication<=%s AND (%s::timestamptz IS NULL OR b.known_at<=%s)
              AND (%s='' OR b.series_key=%s) ORDER BY b.id LIMIT %s""",(anchor,t,t,x['after'],anchor,t,t,k,k,x['limit']+1)).fetchall()
            page=batches[:x['limit']];pubs=sorted({b[3] for b in page})
            eventrows=c.execute("""WITH bounded AS (
              SELECT p.pub,e.job_id,e.request_sha,e.payload_text,e.digest
              FROM unnest(%s::bigint[]) AS p(pub)
              CROSS JOIN LATERAL (SELECT job_id,request_sha,payload_text,digest FROM moex448.import_event
              WHERE publication=p.pub AND phase='committed'
              AND (%s::timestamptz IS NULL OR recorded_at<=%s) ORDER BY job_id LIMIT 51) e
              ), sized AS (SELECT *,sum(octet_length(payload_text)) OVER (ORDER BY pub,job_id) AS bytes FROM bounded)
              SELECT pub,job_id,request_sha,CASE WHEN bytes<=16777216 THEN payload_text ELSE NULL END,digest
                FROM sized ORDER BY pub,job_id""",(pubs,t,t)).fetchall() if pubs else []
            events={}
            for pub,i,h,raw,d in eventrows:events.setdefault(pub,[]).append((i,h,raw,d))
            # Decode each committed event once per page, with a strict bounded event count.
            index={};badpub=set();limited=set()
            for pub,ev in events.items():
                if len(ev)>50 or any(raw is None for i,h,raw,d in ev):limited.add(pub);continue
                for i,h,raw,d in ev:
                    try:
                        v=json.loads(raw);need(digest([i,'committed',h,v])==d,'journal digest mismatch')
                        receipts=v['receipts'];need(isinstance(receipts,list) and 1<=len(receipts)<=8,'receipt bounds')
                        for r in receipts:
                            need(isinstance(r,dict) and isinstance(r['key'],str) and sha(r['digest']),'receipt identity')
                            index.setdefault((pub,r['key'],r['digest']),[]).append((i,r))
                    except (ValueError,KeyError,TypeError,OverflowError):badpub.add(pub)
            out=[];groups={}
            for bid,key,h,pub,n,actual,meta,migration,sync in page:
                refs=index.get((pub,key,h),[]);links=[i for i,r in refs]
                bad=pub in badpub or any(r.get('rows')!=n or r.get('status')!='inserted' for i,r in refs)
                state,reason=classify(n,actual,links,bad,migration,meta['provider'],sync)
                if pub in limited and state!='inconsistent':state,reason='unverified','evidence-read-budget-exceeded'
                out.append({'batchId':bid,'key':key,'publication':pub,'digest':h,'rows':n,'actualRows':actual,
                    'jobs':links,'state':state,'classification':reason})
                g=groups.setdefault(key,{'key':key,'meta':meta,'linked':0,'unlinked':0,'inconsistent':0,'unverified':0,'rows':0,'classifications':{}})
                g[state]+=1;g['rows']+=actual;g['classifications'][reason]=g['classifications'].get(reason,0)+1
            return {'anchor':anchor,'originId':x['originId'],'next':out[-1]['batchId'] if len(batches)>x['limit'] else None,
                'batches':out,'pageGroups':list(groups.values()),'note':'Bounded page; classifications indicate stored evidence only, not proof of market completeness. Row-count check; use batch integrity for hashes.'}
