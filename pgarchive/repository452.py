"""Capture consistent model readiness inputs in one read-only SQL transaction."""
from datetime import timezone
from model import need,digest,row,keymeta
from calendar_compare442 import boundary
from reference418 import reference
from review420 import sha
from repository451 import RemediationRepository
from model_gate452 import request,evaluate,run

class ModelGateRepository(RemediationRepository):
    def health(self):return {**super().health(),'archiveModelGate':True}
    def import_model_readiness(self,x):
        q=x;m=request(q);k=q['key'];lo=q['from'];hi=q['to'];zone=q['calendarZone']
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            p,t=self._cutoff(c,q);need(t is not None,'captured origin required')
            origin={'id':q['originId'],'publication':p,'cutoff':t.astimezone(timezone.utc).isoformat()}
            raw=c.execute("""SELECT DISTINCT ON(r.market_day) r.market_day::text,r.payload,r.row_hash,b.publication,b.known_at,b.migration,r.retrieved_at,b.id
              FROM moex416.revision r JOIN moex416.batch b ON b.id=r.batch_id AND b.series_key=r.series_key
              WHERE r.series_key=%s AND r.market_day BETWEEN %s AND %s AND b.publication<=%s AND b.known_at<=%s AND r.retrieved_at<=%s
              ORDER BY r.market_day,r.retrieved_at DESC,r.batch_id DESC LIMIT 1097""",(k,lo,hi,p,t,t)).fetchall()
            need(len(raw)<=1096,'row range limit');rows=[]
            for d,v,h,pub,at,migration,retrieved,bid in raw:
                r=row(v,m);need(r['date']==d and digest(r)==h,'archive candle integrity failure')
                from calendar_compare442 import timestamp
                need(timestamp(r['retrievedAt'])==retrieved,'retrieval timestamp mismatch')
                rows.append({**r,'rowSha256':h,'publication':pub,'knownAt':at.astimezone(timezone.utc).isoformat(),'migration':migration,'batchId':bid})
            scope='|'.join((m['group'],m['board'],zone))
            ca=c.execute("""SELECT DISTINCT ON(logical_key) logical_key,id,publication,observed_at,payload_text,digest,evidence_id
              FROM moex421.record WHERE kind='calendar' AND scope=%s AND logical_key BETWEEN %s AND %s
              AND publication<=%s AND observed_at<=%s ORDER BY logical_key,publication DESC,id DESC LIMIT 1113""",
              (scope,boundary(lo,-8),boundary(hi,8),p,t)).fetchall()
            need(len(ca)<=1112,'calendar range limit');calendar=[]
            for d,i,n,at,s,h,e in ca:
                v=self.decode((s,h))
                need(v['date']==d and v['market']==m['group'] and v['board']==m['board'] and v['zone']==zone and v['evidenceId']==e and digest(['calendar',scope,d,v])==i,'calendar record identity mismatch')
                calendar.append({**v,'id':i,'publication':n,'knownAt':at.astimezone(timezone.utc).isoformat()})
            lr=c.execute("""SELECT payload_text,digest,publication FROM
              (SELECT DISTINCT ON(logical_key) logical_key,payload_text,digest,publication FROM moex418.reference
               WHERE kind='series_link' AND publication<=%s ORDER BY logical_key,publication DESC) a
              WHERE payload_text::jsonb->>'seriesKey'=%s ORDER BY logical_key LIMIT 1001""",(p,k)).fetchall()
            need(len(lr)<=1000,'ISIN link limit');links=[{**self.decode((s,h)),'publication':n,'sha256':h} for s,h,n in lr]
            aa=c.execute("""SELECT DISTINCT ON(logical_key) payload_text,digest,publication,observed_at FROM moex419.action
               WHERE isin=%s AND publication<=%s AND observed_at<=%s ORDER BY logical_key,publication DESC LIMIT 5001""",(q['isin'],p,t)).fetchall()
            need(len(aa)<=5000,'action limit');actions=[]
            for s,h,n,at in aa:
                v=self.decode((s,h));r=reference('corporate_action',v['action'])
                need(r['key']==v['key'] and r['isin']==q['isin'],'corporate action identity mismatch')
                actions.append({**v,'publication':n,'knownAt':at.astimezone(timezone.utc).isoformat()})
        return evaluate(q,origin,rows,calendar,links,actions)
    def import_model_run(self,x):
        need(isinstance(x,dict) and set(x)=={'request','reportSha256','params'} and sha(x['reportSha256']),'exact model run fields')
        report=self.import_model_readiness(x['request'])
        need(report['reportSha256']==x['reportSha256'],'model readiness report changed; re-evaluate')
        return run(report,x['params'])
