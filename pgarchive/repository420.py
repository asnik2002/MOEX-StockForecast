from financial_repository import FinancialRepository
from model import need,canonical,digest,keymeta
from adjust419 import adjusted
from review420 import reconciliation,coverage,resolve,coverage_status
from reference418 import isin_check
from datetime import timezone
class ModelRepository(FinancialRepository):
    def health(self):
        super().health()
        with self.connect() as c:
            need(c.execute('SELECT version FROM moex420.schema_version').fetchall()==[(5,)],'apply upgrade_420.sql first')
            r=c.execute("""SELECT has_schema_privilege(current_user,'moex420','CREATE'), EXISTS(
              SELECT 1 FROM unnest(ARRAY['reconciliation','coverage','schema_version']) t
              WHERE has_table_privilege(current_user,'moex420.'||t,'UPDATE,DELETE,TRUNCATE'))""").fetchone()
            need(not any(r),'runtime role too privileged')
        return {'version':5,'storage':'PostgreSQL','logicalPIT':True,'financialReference':True,'originModels':True}
    def origins(self,x):
        after=x.get('after',0);limit=x.get('limit',100)
        need(type(after) is int and after>=0 and type(limit) is int and 1<=limit<=100,'invalid page')
        with self.connect() as c:
            r=c.execute('SELECT id,publication,captured_at FROM moex419.origin WHERE id>%s ORDER BY id LIMIT %s',(after,limit+1)).fetchall()
        return {'items':[dict(id=i,publication=p,cutoff=t.astimezone(timezone.utc).isoformat()) for i,p,t in r[:limit]],'next':r[limit-1][0] if len(r)>limit else None}
    def snapshots(self,x):
        ids=x['originIds'];need(isinstance(ids,list) and 1<=len(ids)<=15 and all(type(i) is int and i>0 for i in ids) and ids==sorted(set(ids)),'1–15 strictly increasing origin ids required')
        need(isin_check(x['isin']) and x['mode'] in ('raw','split','total-return'),'invalid identity/mode')
        # Each variant independently checks immutable origin, link, row and action hashes.
        # Persist=false: no partial write if a later origin fails.
        items=[];size=0
        for i in ids:
            v=self.variant(dict(seriesKey=x['seriesKey'],isin=x['isin'],mode=x['mode'],originId=i,persist=False,cashFlow=x.get("cashFlow",False)))
            size+=len(canonical(v).encode());need(size<=24*1024*1024,'snapshot response exceeds 24 MiB')
            items.append(v)
        need(all(items[i]['manifest']['publication']<=items[i+1]['manifest']['publication'] and items[i]['manifest']['cutoff']<items[i+1]['manifest']['cutoff'] for i in range(len(items)-1)),'nonmonotonic database origins')
        return {'items':items}

    def variant(self,x):
        k=x['seriesKey'];keymeta(k);i=x['originId'];isin=x['isin'];need(type(i) is int and i>0,'recorded origin required')
        with self.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            o=c.execute('SELECT publication,captured_at FROM moex419.origin WHERE id=%s',(i,)).fetchone();need(o,'origin not found');p,t=o;from datetime import timezone;t=t.astimezone(timezone.utc)
            # No inferred mapping: explicit D1 link covering all series dates at recorded origin.
            links=c.execute("""SELECT payload_text,digest FROM (SELECT DISTINCT ON(logical_key) logical_key,payload_text,digest FROM moex418.reference
             WHERE kind='series_link' AND publication<=%s ORDER BY logical_key,publication DESC) q WHERE (payload_text::jsonb)->>'seriesKey'=%s""",(p,k)).fetchall()
            links=[self.decode(z) for z in links];need(links,'no PIT link to ISIN')
            rr=c.execute("""SELECT DISTINCT ON(r.market_day) r.payload,r.row_hash,b.known_at,b.publication,b.migration FROM moex416.revision r JOIN moex416.batch b ON b.id=r.batch_id
             WHERE r.series_key=%s AND b.publication<=%s AND b.known_at<=%s AND r.market_day<%s AND r.retrieved_at<=%s
             ORDER BY r.market_day,b.publication DESC,r.batch_id DESC LIMIT 20001""",(k,p,t,t.date(),t)).fetchall()
            need(0<len(rr)<=20000,'no PIT data or row limit')
            rows=[]
            for r,h,at,pub,migration in rr:
                from model import row
                need(digest(row(r,keymeta(k)))==h,'raw checksum mismatch')
                matches={l['isin'] for l in links if l['validFrom']<=r['date']<=(l.get('validTo') or '9999-12-31')}
                need(matches=={isin},'missing/ambiguous PIT ISIN mapping')
                rows.append({**r,'isin':isin,'seriesKey':k,'knownAt':at.isoformat(),'publication':pub,'migration':migration})
            aa=c.execute("""SELECT DISTINCT ON(logical_key) payload_text,digest,publication,observed_at FROM moex419.action
             WHERE isin=%s AND publication<=%s AND observed_at<=%s ORDER BY logical_key,publication DESC LIMIT 5001""",(isin,p,t)).fetchall()
            need(len(aa)<=5000,'action count limit')
            actions=[{**self.decode((raw,h)),'publication':pub,'knownAt':at.isoformat()} for raw,h,pub,at in aa]
            reviews=self._reviews(c,'reconciliation',isin,p)
            covers=self._reviews(c,'coverage',isin,p)
        resolved,applied=resolve(actions,reviews,t.isoformat(),p)
        result=adjusted(rows,resolved,isin,t.isoformat(),p,x['mode'])
        result['manifest'].update(algorithm='420-equity-v1',allActionsHash=digest(actions),reconciliations=applied,coverage=coverage_status(result['raw'],covers,p))
        cash=x.get('cashFlow',False);need(type(cash) is bool,'cashFlow must be boolean')
        if cash:
            from cash420 import index
            result['cashFlow']=index(result['raw'],[a for a in resolved if (a['action'].get('announcementDate') or '')<=t.date().isoformat()])
            result['manifest']['cashFlowHash']=digest(result['cashFlow'])
        result['variant']=digest(result['manifest'])
        persist=x.get('persist',False);need(type(persist) is bool,'persist must be boolean')
        if persist:
            # Derived immutable data only; raw remains in D1 tables.
            val={k:v for k,v in result.items() if k!='raw'};raw=canonical(val);h=digest(val)
            with self.connect() as c:
                self.lock(c)
                c.execute('INSERT INTO moex419.variant(id,origin_id,payload_text,digest) VALUES(%s,%s,%s,%s) ON CONFLICT(id) DO NOTHING',(result['variant'],i,raw,h))
                got=c.execute('SELECT payload_text,digest FROM moex419.variant WHERE id=%s',(result['variant'],)).fetchone()
                need(self.decode(got)==val,'variant reconciliation failed')
        return {**result,'persisted':persist}
    def _reviews(self,c,table,isin,p):
        need(table in ('reconciliation','coverage'),'invalid review kind')
        rs=c.execute('SELECT id,publication,payload_text,digest FROM moex420.'+table+' WHERE isin=%s AND publication<=%s ORDER BY publication LIMIT 5001',(isin,p)).fetchall()
        need(len(rs)<=5000,'review count limit')
        return [dict(id=i,publication=q,value=self.decode((raw,h))) for i,q,raw,h in rs]
    def review(self,kind,x):
        need(kind in ('reconciliation','coverage'),'invalid review kind')
        value=(reconciliation if kind=='reconciliation' else coverage)(x);i=digest(value)
        with self.connect() as c:
            self.lock(c)
            ev=c.execute('SELECT provider FROM moex419.evidence WHERE id=%s',(value['evidenceId'],)).fetchone()
            need(ev and ev[0]=='review-document','review document required')
            if kind=='reconciliation':
                from review420 import economics
                aa=[]
                for m in value['members']:
                    r=c.execute('SELECT payload_text,digest FROM moex419.action WHERE logical_key=%s AND publication=%s AND isin=%s',(m['key'],m['publication'],value['isin'])).fetchone()
                    need(r,'review revision not found');aa.append(self.decode(r))
                need(all(a['action']['status']=='confirmed' and economics(a)==economics(aa[0]) for a in aa),'economic terms conflict')
            c.execute('INSERT INTO moex420.'+kind+'(id,isin,payload_text,digest) VALUES(%s,%s,%s,%s) ON CONFLICT(id) DO NOTHING',(i,value['isin'],canonical(value),digest(value)))
            p,raw,h=c.execute('SELECT publication,payload_text,digest FROM moex420.'+kind+' WHERE id=%s',(i,)).fetchone()
            need(self.decode((raw,h))==value,'review reconciliation failed')
        return {'id':i,'publication':p,'value':value,'trust':'operator-reviewed, not independently audited'}
