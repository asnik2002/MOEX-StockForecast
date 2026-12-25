from repository424 import QualityRepository
from source425 import plan,coverage,archive_rows
from model import need,canonical,digest,batch,keymeta,row
from review420 import sha
from datetime import date,timedelta,timezone
class VerifiedRepository(QualityRepository):
    def health(self):
        super().health()
        with self.connect() as c:
            need(c.execute('SELECT version FROM moex425.schema_version').fetchall()==[(10,)],'apply upgrade_425.sql')
            r=c.execute("SELECT has_schema_privilege(current_user,'moex425','CREATE'), EXISTS(SELECT 1 FROM unnest(ARRAY['sync_receipt','schema_version']) t WHERE has_table_privilege(current_user,'moex425.'||t,'UPDATE,DELETE,TRUNCATE'))").fetchone();need(not any(r),'runtime too privileged')
        with self.connect() as c:
            need(c.execute('SELECT version FROM moex426.schema_version').fetchall()==[(11,)],'apply upgrade_426.sql')
            r=c.execute("SELECT has_schema_privilege(current_user,'moex426','CREATE'), EXISTS(SELECT 1 FROM unnest(ARRAY['verified_link','schema_version']) t WHERE has_table_privilege(current_user,'moex426.'||t,'UPDATE,DELETE,TRUNCATE'))").fetchone();need(not any(r),'runtime too privileged')
        return {'version':11,'storage':'PostgreSQL','logicalPIT':True,'economicReplay':True,'sourcePackets':True,'syncReceipts':True,'verifiedLinks':True}
    def write(self,batches,preview=False,connection=None):
        # Only this bridge's reviewed sync path may append to a managed series.
        from contextlib import nullcontext
        with (nullcontext(connection) if connection is not None else self.connect()) as c:
            self.lock(c)
            for b in batches:need(not c.execute('SELECT 1 FROM moex425.sync_receipt WHERE series_key=%s LIMIT 1',(b['key'],)).fetchone(),'managed source series: use sync')
            return super().write(batches,preview,connection=c)
    def sync_head(self,x):
        need(set(x)=={'key'},'key only');keymeta(x['key'])
        with self.connect() as c:
            r=c.execute('SELECT id,payload_text,digest FROM moex425.sync_receipt WHERE series_key=%s ORDER BY publication DESC LIMIT 1',(x['key'],)).fetchone()
            if not r:return {'id':None,'nextFrom':None}
            q=self.decode(r[1:]);return {'id':r[0],'nextFrom':(date.fromisoformat(q['coveredTo'])+timedelta(days=1)).isoformat(),'coveredFrom':q['coveredFrom'],'coveredTo':q['coveredTo']}
    def verified_sync(self,x):return self.sync(x,verified=True)
    def _review_bound(self,c,req):
        from automation426 import review_document
        from hashlib import sha256
        raw,h,provider=c.execute('SELECT raw,sha256,provider FROM moex419.evidence WHERE id=%s',(req['reviewEvidenceId'],)).fetchone()
        expected=canonical(review_document(req)).encode()
        need(provider=='review-document' and bytes(raw)==expected and sha256(bytes(raw)).hexdigest()==h,'review document must bind exact page hashes, scope and head')
    def _link(self,c,q,low,high,evidence):
        from reference418 import reference
        e=reference('series_link',dict(isin=q['context']['isin'],source='reviewed-sync-426',externalId=digest([q['key'],low,high]),evidence=evidence,seriesType='D1',seriesKey=q['key'],validFrom=low,validTo=high))
        need(c.execute("SELECT 1 FROM moex418.reference WHERE kind='security' AND isin=%s LIMIT 1",(e['isin'],)).fetchone(),'register reviewed security ISIN first')
        for raw,h in c.execute("""SELECT payload_text,digest FROM (SELECT DISTINCT ON(logical_key) logical_key,payload_text,digest FROM moex418.reference WHERE kind='series_link' ORDER BY logical_key,publication DESC) q WHERE (payload_text::jsonb)->>'seriesKey'=%s""",(q['key'],)).fetchall():
            other=self.decode((raw,h))
            overlap=low<=(other.get('validTo') or '9999-12-31') and other['validFrom']<=high
            need(not overlap or other['isin']==e['isin'],'conflicting ISIN link, manual correction required')
        return e
    def sync(self,x,verified=False):
        need(set(x)=={'request','preview','expectedApproval'} and type(x['preview']) is bool,'explicit sync preview')
        req=x['request'];q=plan(req);i,k=q['id'],q['key'];need(len(canonical(req).encode())<=25165824,'request limit')
        with self.connect() as c:
            self.lock(c);self._doc(c,req['reviewEvidenceId'])
            if verified:self._review_bound(c,req)
            done=c.execute('SELECT payload_text,digest,request_text,request_digest,publication FROM moex425.sync_receipt WHERE id=%s',(i,)).fetchone()
            if done:
                need(self.decode(done[2:4])==req,'sync retry integrity');r=self.decode(done[:2])
                if verified:need(c.execute('SELECT 1 FROM moex426.verified_link WHERE sync_id=%s',(i,)).fetchone(),'legacy receipt is not a verified sync')
                if not x['preview']:need(x['expectedApproval']==r['approval'],'retry approval mismatch')
                return {**r,'publication':done[4],'idempotent':True}
            head=c.execute('SELECT id,payload_text,digest FROM moex425.sync_receipt WHERE series_key=%s ORDER BY publication DESC LIMIT 1',(k,)).fetchone()
            need((head[0] if head else None)==req['expectedPrevious'],'stale sync head')
            # Prevent a preexisting generic series from masquerading as reviewed sync.
            if not head:need(not c.execute('SELECT 1 FROM moex416.series WHERE key=%s',(k,)).fetchone(),'unmanaged series collision')
            elif c.execute('SELECT 1 FROM moex416.batch b WHERE b.series_key=%s AND NOT EXISTS(SELECT 1 FROM moex425.sync_receipt s WHERE s.series_key=b.series_key AND s.batch_digest=b.digest) LIMIT 1',(k,)).fetchone():raise ValueError('unreviewed write detected in managed series')
            p,t=c.execute('SELECT coalesce(max(id),0),clock_timestamp() FROM moex417.publication').fetchone();t=t.astimezone(timezone.utc).replace(microsecond=t.microsecond//1000*1000)
            cal=self._calendar_records(c,'calendar',q['context']['market']+'|'+q['context']['board']+'|'+q['zone'],p,t)
            cv=coverage(q,cal,t)
            low,high=q['from'],q['to']
            if head:
                h=self.decode(head[1:]);need(date.fromisoformat(low)<=date.fromisoformat(h['coveredTo'])+timedelta(days=1) and date.fromisoformat(high)>=date.fromisoformat(h['coveredFrom'])-timedelta(days=1),'disjoint sync window; fill gap first');low=min(low,h['coveredFrom']);high=max(high,h['coveredTo'])
            rr=c.execute("""SELECT DISTINCT ON(r.market_day) r.payload,r.row_hash FROM moex416.revision r JOIN moex416.batch b ON b.id=r.batch_id WHERE r.series_key=%s AND r.market_day BETWEEN %s AND %s ORDER BY r.market_day,b.publication DESC,b.id DESC""",(k,q['from'],q['to'])).fetchall()
            old={}
            for raw,h in rr:need(digest(row(raw,q['meta']))==h,'archive row corrupt');old[raw['date']]=raw
            extra=sorted(set(old)-{r['date'] for r in q['rows']});cv['archiveUnexpected']=extra;cv['complete']=cv['complete'] and not extra
            changes=archive_rows(q,t,old)
            # Reviewed link covers only the current verified request, not unreviewed previous windows.
            link=self._link(c,q,q['from'],q['to'],req['reviewEvidenceId']) if verified else None
            basis=[i,cv,[{k:v for k,v in r.items() if k!='retrievedAt'} for r in changes]]
            if verified:basis.append(link['payload'])
            approval=digest(basis)
            result={'id':i,'key':k,'approval':approval,'coverage':cv,'cursorTotal':q['cursorTotal'],'changedRows':len(changes),'unchangedRows':len(q['rows'])-len(changes),'coveredFrom':low,'coveredTo':high,'pageHashes':q['hashes'],'preview':x['preview']}
            if verified:result['verifiedLink']=link['payload']
            if x['preview']:return result
            need(cv['complete'] and x['expectedApproval']==approval,'incomplete or stale sync preview')
            b=batch({'meta':q['meta'],'window':{'from':q['from'],'to':q['to']},'rows':changes,'at':int(t.timestamp()*1000),'complete':True,'quality':{'sourceRows':len(q['rows']),'validRows':len(q['rows'])}})
            # Preserve instrument dimensions on an unchanged observation/empty delta.
            if not changes and q['rows']:
                b['dimensions']={k:v for k,v in archive_rows(q,t,{})[0].items() if k in ('board','currency','unit','adjustment','venue')}
            w=super().write([b],connection=c)[0];need(w['status']=='inserted','unexpected duplicate sync batch; repeat preview')
            result['archiveBatchDigest']=w['digest'];result['preview']=False
            raw=canonical(result);n=c.execute('INSERT INTO moex425.sync_receipt(id,series_key,previous,evidence_id,batch_digest,payload_text,digest,request_text,request_digest) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING publication',(i,k,req['expectedPrevious'],req['reviewEvidenceId'],w['digest'],raw,digest(result),canonical(req),i)).fetchone()[0]
            if verified:
                ref=c.execute('INSERT INTO moex418.reference(kind,logical_key,isin,payload_text,digest) VALUES(%s,%s,%s,%s,%s) RETURNING id',(link['kind'],link['key'],link['isin'],link['raw'],link['sha256'])).fetchone()[0]
                c.execute('INSERT INTO moex426.verified_link(sync_id,reference_id,evidence_id,payload_text,digest) VALUES(%s,%s,%s,%s,%s)',(i,ref,req['reviewEvidenceId'],link['raw'],link['sha256']))
        return {**result,'publication':n,'idempotent':False}
    def sync_snapshot(self,x):
        need(set(x)=={'keys','originId'} and isinstance(x['keys'],list) and 1<=len(x['keys'])<=10 and len(set(x['keys']))==len(x['keys']) and type(x['originId']) is int,'snapshot scope')
        for k in x['keys']:keymeta(k)
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ ONLY')
            o=c.execute('SELECT publication,captured_at FROM moex419.origin WHERE id=%s',(x['originId'],)).fetchone();need(o,'origin missing');p,t=o;t=t.astimezone(timezone.utc).replace(microsecond=t.microsecond//1000*1000)
            rr=c.execute('SELECT id,request_text,request_digest,publication,observed_at FROM moex425.sync_receipt WHERE series_key=ANY(%s::text[]) AND publication<=%s AND observed_at<=%s ORDER BY publication LIMIT 101',(x['keys'],p,t)).fetchall();need(len(rr)<=100,'snapshot receipt limit')
            out=[];size=0;zones=set();visible_keys=set()
            for i,raw,h,n,at in rr:
                req=self.decode((raw,h));q=plan(req);need(q['id']==i,'request identity');zones.add(q['zone']);visible_keys.add(q['key']);size+=len(raw.encode());need(size<=64*1024*1024,'snapshot raw limit')
                out.extend({**r,'source':q['sourceId'],'final':True,'evidenceId':req['reviewEvidenceId'],'knownAt':at.astimezone(timezone.utc).isoformat(timespec='milliseconds'),'publication':n} for r in q['rows']);need(len(out)<=50000,'snapshot rows limit')
            need(len(canonical(out).encode())<=24*1024*1024,'snapshot response limit')
            need(visible_keys==set(x['keys']),'one or more series unavailable at origin');scopes={(r['market'],r['board']) for r in out};need(len(scopes)==1,'select one market/board with visible data');m,b=next(iter(scopes));need(len(zones)==1,'mixed zones');zone=next(iter(zones))
            cal=self._calendar_records(c,'calendar',m+'|'+b+'|'+zone,p,t)
        return {'origin':{'cutoff':t.isoformat(timespec='milliseconds'),'publication':p},'rows':out,'calendar':cal}
