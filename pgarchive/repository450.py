"""Bounded read-only D1 receipt reconciliation and evidence coverage."""
import base64,hashlib,json
from datetime import timezone
from model import canonical,digest,need,row,keymeta
from review420 import sha
from repository449 import ImportLifecycleRepository,page_args
from repository448 import jobid,bound

def receipt_check(receipt,actual,dates):
    problems=[]
    if actual is None:return ['missing-batch']
    if receipt.get('status')!='inserted':problems.append('receipt-status')
    if receipt.get('rows')!=actual['declared'] or actual['declared']!=len(actual['dates']):problems.append('row-count')
    if sorted(dates)!=actual['dates']:problems.append('date-mismatch')
    if actual['badHashes']:problems.append('revision-hash')
    if not actual['batchHashOK']:problems.append('batch-hash')
    return problems

class ArchiveReconciliationRepository(ImportLifecycleRepository):
    def health(self):return {**super().health(),'archiveReconciliation':True}
    def _single(self,x,kind):
        f='base64' if kind=='csv' else 'file'
        need(isinstance(x,dict) and set(x)=={'request',f,'approval'} and sha(x['approval']),'preview approval required')
        h=digest(x);i=digest(['single450',kind,h])[:32]
        with self.connect() as c:
            self.lock(c);old=self._get(c,i)
            if old:
                need(old['requestSha256']==h and old['status']=='committed' and old['data'].get('kind')==kind,'single audit ID conflict')
                return old['data']['response']
            now=c.execute('SELECT clock_timestamp()').fetchone()[0].astimezone(timezone.utc)
            q,pre=(self._checked_csv if kind=='csv' else self._checked_file)({k:v for k,v in x.items() if k!='approval'},now)
            need(pre['approval']==x['approval'],'file or archive changed since preview')
            r=self.write([q],connection=c)[0];need(r['status']=='inserted','gap no longer insertable')
            response={**pre,'kind':'moex-d1-'+('csv' if kind=='csv' else 'file')+'-gap-insert','written':True,'receipt':r,'auditId':i}
            fingerprint={'sha256':pre['rawSha256'],'bytes':len(base64.b64decode(x[f])),'basis':'raw-CSV'} if kind=='csv' else {'sha256':digest(x[f]),'bytes':len(canonical(x[f]).encode()),'basis':'canonical-JSON'}
            self._event(c,i,'committed',h,{'kind':kind,'files':[fingerprint],'preview':{**pre,'entries':[{**pre,'key':q['key']} ]},'retained':False,'rawStored':False,'receipts':[r],'rows':r['rows'],'response':response})
            return response
    def file_append(self,x):return self._single(x,'json')
    def csv_append(self,x):return self._single(x,'csv')
    def csv_batch_append(self,x):
        # Route legacy direct batch commits through the same atomic evidence protocol.
        need(isinstance(x,dict) and set(x)=={'items','approval'} and sha(x['approval']),'batch approval required')
        h,files=bound(x['items']);i=digest(['direct-batch450',h,x['approval']])[:32]
        with self.connect() as c:
            self.lock(c);old=self._get(c,i)
            if old:
                need(old['requestSha256']==h and old['status']=='committed' and old['data'].get('kind')=='direct-batch','batch audit ID conflict')
                return old['data']['response']
            from datetime import datetime
            now=c.execute('SELECT clock_timestamp()').fetchone()[0].astimezone(timezone.utc)
            batches,pre=self._batch_plan(x['items'],now);need(pre['ready'] and pre['approval']==x['approval'],'batch changed; preview again')
            receipts=self.write(batches,connection=c);need(len(receipts)==len(batches) and all(r['status']=='inserted' for r in receipts),'batch not entirely inserted')
            response={**pre,'kind':'moex-d1-csv-batch-insert','written':True,'receipts':receipts,'auditId':i}
            self._event(c,i,'committed',h,{'kind':'direct-batch','files':files,'preview':pre,'retained':False,'rawStored':False,'receipts':receipts,'rows':pre['rows'],'response':response})
            return response
    def _inspect_batch(self,c,k,h,p):
        b=c.execute("""SELECT b.id,b.row_count,b.from_day::text,b.to_day::text,b.attempted_ms,b.confirmed,b.migration,b.quality,b.dimensions,s.meta
          FROM moex416.batch b JOIN moex416.series s ON s.key=b.series_key WHERE b.series_key=%s AND b.digest=%s AND b.publication=%s""",(k,h,p)).fetchone()
        if not b:return None
        bid,n,a,z,at,confirmed,migration,quality,dimensions,meta=b
        rr=c.execute('SELECT market_day::text,row_hash,payload,retrieved_at FROM moex416.revision WHERE batch_id=%s ORDER BY market_day',(bid,)).fetchall()
        bad=0;rows=[]
        for day,rh,payload,ts in rr:
            try:
                r=row(payload,meta);rows.append(r)
                from datetime import datetime
                if r['date']!=day or digest(r)!=rh or datetime.fromisoformat(r['retrievedAt'])!=ts:bad+=1
            except (ValueError,TypeError,KeyError,OverflowError):bad+=1
        reconstructed={'meta':meta,'key':k,'window':{'from':a,'to':z},'rows':rows,'at':at,'complete':confirmed,'migration':migration,'quality':quality,'dimensions':dimensions}
        return {'id':bid,'declared':n,'dates':[r[0] for r in rr],'badHashes':bad,'batchHashOK':digest(reconstructed)==h}
    def import_reconcile(self,x):
        need(isinstance(x,dict) and set(x)=={'id','originId'},'exact reconciliation fields')
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            pub,t=self._cutoff(c,x);j=self._get(c,jobid(x['id']),pub,t);need(j,'job not visible at snapshot')
            if j['status']!='committed':return {'id':j['id'],'state':'not-committed','consistent':None,'repairPlan':[]}
            v=j['data'];rr=v.get('receipts',[]);entries=v.get('preview',{}).get('entries',[])
            need(isinstance(rr,list) and len(rr)<=8 and isinstance(entries,list) and len(entries)<=8,'journal receipt limit')
            problems=[];details=[];seen=set()
            if not rr or len(rr)!=len(entries):problems.append('receipt-entry-count')
            for idx,r in enumerate(rr):
                k,h=r['key'],r['digest'];ref=(k,h)
                e=entries[idx] if idx<len(entries) else {}
                a=self._inspect_batch(c,k,h,j['publication'])
                issues=receipt_check(r,a,e.get('dates',[]))
                if e.get('key')!=k:issues.append('series-mismatch')
                if ref in seen:issues.append('duplicate-receipt')
                seen.add(ref);details.append({'key':k,'digest':h,'actual':a,'issues':issues})
            actual=set(c.execute('SELECT series_key,digest FROM moex416.batch WHERE publication=%s',(j['publication'],)).fetchall())
            if actual-seen:problems.append('unreceipted-batches-in-publication')
            if v.get('rows')!=sum(r.get('rows',0) for r in rr):problems.append('job-row-total')
            ok=not problems and not any(d['issues'] for d in details)
            return {'id':j['id'],'publication':j['publication'],'consistent':ok,'state':'matched' if ok else 'discrepancy','issues':problems,'details':details,'repairPlan':[] if ok else ['Preserve original evidence and verified backup','Investigate batch and source fingerprints; do not overwrite revisions','Re-preview only genuinely missing dates against current comparison; require explicit approval'],'readOnly':True}
    def import_batch_integrity(self,x):
        need(isinstance(x,dict) and set(x)=={'batchId','originId'} and type(x['batchId']) is int and x['batchId']>0,'exact batch integrity fields')
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            pub,t=self._cutoff(c,x)
            b=c.execute("""SELECT series_key,digest,publication FROM moex416.batch WHERE id=%s
               AND (%s::bigint IS NULL OR publication<=%s) AND (%s::timestamptz IS NULL OR known_at<=%s)""",(x['batchId'],pub,pub,t,t)).fetchone()
            need(b,'batch not visible at snapshot')
            k,h,p=b;a=self._inspect_batch(c,k,h,p)
            ok=a['declared']==len(a['dates']) and a['badHashes']==0 and a['batchHashOK']
            return {'key':k,'digest':h,'publication':p,'actual':a,'consistent':ok,'readOnly':True,'note':'Revision integrity, not exchange authenticity.'}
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
              (SELECT count(*) FROM moex416.revision r WHERE r.batch_id=b.id),s.meta
              FROM moex416.batch b JOIN moex416.series s ON s.key=b.series_key
              WHERE b.id>%s AND b.publication<=%s AND (%s::timestamptz IS NULL OR b.known_at<=%s)
              AND (%s='' OR b.series_key=%s) ORDER BY b.id LIMIT %s""",(x['after'],anchor,t,t,k,k,x['limit']+1)).fetchall()
            out=[];groups={}
            for bid,key,h,pub,n,actual,meta in batches[:x['limit']]:
                jobs=c.execute("""SELECT job_id FROM moex448.import_event WHERE publication=%s AND phase='committed'
                    AND (%s::timestamptz IS NULL OR recorded_at<=%s) ORDER BY job_id LIMIT 51""",(pub,t,t)).fetchall()
                links=[];bad=len(jobs)>50
                for (i,) in jobs[:50]:
                    try:
                        j=self._get(c,i,anchor,t)
                        for r in j['data']['receipts']:
                            if r.get('key')==key and r.get('digest')==h:
                                links.append(i)
                                if r.get('rows')!=n or r.get('status')!='inserted':bad=True
                    except (ValueError,TypeError,KeyError):bad=True
                state='inconsistent' if bad or n!=actual or len(links)>1 else 'linked' if links else 'unlinked'
                out.append({'batchId':bid,'key':key,'publication':pub,'digest':h,'rows':n,'actualRows':actual,'jobs':links,'state':state})
                g=groups.setdefault(key,{'key':key,'meta':meta,'linked':0,'unlinked':0,'inconsistent':0,'rows':0});g[state]+=1;g['rows']+=actual
            return {'anchor':anchor,'originId':x['originId'],'next':out[-1]['batchId'] if len(batches)>x['limit'] else None,'batches':out,'pageGroups':list(groups.values()),'note':'Page only. Unlinked may be legacy or ordinary download; not proof of missing market data. Row-count check only; use reconcile for hashes.'}
    def _export_events(self,j,q,anchor):
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            _,t=self._cutoff(c,q)
            pubs=c.execute('SELECT publication FROM moex448.import_event WHERE job_id=%s AND publication<=%s AND (%s::timestamptz IS NULL OR recorded_at<=%s) ORDER BY publication',(j['id'],anchor,t,t)).fetchall()
            return [self._get(c,j['id'],p,t) for (p,) in pubs]
    def import_export(self,x):
        q=page_args(x);jobs=[];anchor=q['anchor'];cursor=q['after']
        # One bounded journal page per call, exact continuation; avoids oversized transfers.
        page=self.import_page(q);anchor=page['anchor']
        for j in page['jobs']:
            j={**j,'events':self._export_events(j,q,anchor)}
            if len(canonical(jobs+[j]).encode())>2*1024*1024:
                need(jobs,'single journal item exceeds export limit')
                return {'anchor':anchor,'originId':q['originId'],'jobs':jobs,'next':cursor,'complete':False}
            jobs.append(j);cursor=[j['publication'],j['id']]
        return {'anchor':anchor,'originId':q['originId'],'jobs':jobs,'next':page['next'],'complete':page['next'] is None}
