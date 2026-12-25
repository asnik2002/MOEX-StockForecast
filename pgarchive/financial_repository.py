import base64,json,hashlib
from model import need,canonical,digest,day,keymeta
from reference419 import evidence,preview,reviewed
from adjust419 import adjusted
from integrity_repository import IntegrityRepository
class FinancialRepository(IntegrityRepository):
    def health(self):
        super().health()
        with self.connect() as c:
            need(c.execute('SELECT version FROM moex419.schema_version').fetchall()==[(4,)],'apply upgrade_419.sql first')
            r=c.execute("""SELECT has_schema_privilege(current_user,'moex419','CREATE'), EXISTS(
                SELECT 1 FROM unnest(ARRAY['evidence','observation','action','origin','variant','schema_version']) t
                WHERE has_table_privilege(current_user,'moex419.'||t,'UPDATE,DELETE,TRUNCATE'))""").fetchone()
            need(not any(r),'runtime role too privileged')
        return {'version':4,'storage':'PostgreSQL','logicalPIT':True,'financialReference':True}
    def evidence_import(self,x):
        e=evidence(x['provider'],x['base64'],x['context']);p=preview(e)
        h=digest([e['provider'],e['sha256'],e['context']]);p['evidenceId']=h
        need(type(x.get('preview')) is bool,'preview required')
        if x['preview']:return p
        need(x.get('evidenceId')==h,'preview identity mismatch')
        with self.connect() as c:
            self.lock(c)
            c.execute('INSERT INTO moex419.evidence(id,provider,raw,sha256,context_text) VALUES(%s,%s,%s,%s,%s) ON CONFLICT(id) DO NOTHING',(h,e['provider'],e['raw'],e['sha256'],canonical(e['context'])))
            pub,raw,sha,ctx,source=c.execute('SELECT publication,raw,sha256,context_text,provider FROM moex419.evidence WHERE id=%s',(h,)).fetchone()
            need(bytes(raw)==e['raw'] and sha==e['sha256'] and ctx==canonical(e['context']) and source==e['provider'],'evidence reconciliation failed')
            vals=[(h,i,r['isin'],canonical(r),digest(r)) for i,r in enumerate(e['items'])]
            with c.cursor() as cur:
                cur.executemany('INSERT INTO moex419.observation(evidence_id,ordinal,isin,payload_text,digest) VALUES(%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING',vals)
            got=c.execute('SELECT evidence_id,ordinal,isin,payload_text,digest FROM moex419.observation WHERE evidence_id=%s ORDER BY ordinal',(h,)).fetchall()
            need(got==vals,'observation reconciliation failed')
        return {**p,'publication':pub,'committed':True}
    def observation_list(self,x):
        from reference418 import isin_check
        isin=x['isin'];after=x.get('after',0);need(isin_check(isin) and type(after) is int and after>=0,'invalid observation query')
        with self.connect() as c:
            p=self.check_marker(c,x.get('publication'))
            rows=c.execute("""SELECT e.id,e.provider,e.publication,o.ordinal,o.payload_text,o.digest FROM moex419.observation o
                JOIN moex419.evidence e ON e.id=o.evidence_id WHERE o.isin=%s AND e.publication<=%s
                ORDER BY e.publication,o.ordinal LIMIT 101 OFFSET %s""",(isin,p,after)).fetchall()
            return {'publication':p,'next':after+100 if len(rows)>100 else None,'items':[dict(evidenceId=h,provider=src,publication=pub,ordinal=i,value=self.decode((raw,sha))) for h,src,pub,i,raw,sha in rows[:100]]}
    def evidence_get(self,h):
        with self.connect() as c:
            r=c.execute('SELECT provider,raw,sha256,context_text,publication,observed_at FROM moex419.evidence WHERE id=%s',(h,)).fetchone()
            need(r,'evidence not found')
            provider,raw,sha,ctx,p,t=r;e=evidence(provider,base64.b64encode(raw).decode(),json.loads(ctx))
            need(e['sha256']==sha and digest([provider,sha,json.loads(ctx)])==h,'evidence checksum mismatch')
            return {**preview(e),'evidenceId':h,'publication':p,'observedAt':t.isoformat(),'base64':base64.b64encode(raw).decode()}
    def action_review(self,x):
        v=reviewed(x);a=v['action'];raw=canonical(v);h=digest(v)
        with self.connect() as c:
            self.lock(c)
            ev=c.execute('SELECT provider FROM moex419.evidence WHERE id=%s',(v['evidenceId'],)).fetchone()
            # Dividend record-date feed cannot independently establish ex-date. Require separate reviewed source document.
            need(ev and ev[0]=='review-document','reviewed source document with effective date required')
            need(c.execute("SELECT 1 FROM moex418.reference WHERE kind='security' AND isin=%s LIMIT 1",(a['isin'],)).fetchone(),'register security first')
            old=c.execute('SELECT publication,payload_text,digest FROM moex419.action WHERE logical_key=%s ORDER BY publication DESC LIMIT 1',(v['key'],)).fetchone()
            if old and self.decode(old[1:])==v:return {'status':'duplicate','publication':old[0],'key':v['key']}
            p=c.execute('INSERT INTO moex419.action(logical_key,isin,evidence_id,payload_text,digest) VALUES(%s,%s,%s,%s,%s) RETURNING publication',(v['key'],a['isin'],v['evidenceId'],raw,h)).fetchone()[0]
            return {'status':'inserted','publication':p,'key':v['key']}
    def origin_capture(self):
        with self.connect() as c:
            self.lock(c);p=self.check_marker(c,None)
            i,t=c.execute('INSERT INTO moex419.origin(publication) VALUES(%s) RETURNING id,captured_at',(p,)).fetchone()
            return {'id':i,'publication':p,'cutoff':t.isoformat()}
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
             WHERE r.series_key=%s AND b.publication<=%s AND b.known_at<=%s AND r.market_day<=%s
             ORDER BY r.market_day,r.retrieved_at DESC,r.batch_id DESC LIMIT 20001""",(k,p,t,t.date())).fetchall()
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
        result=adjusted(rows,actions,isin,t.isoformat(),p,x['mode'])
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
    def variant_get(self,x):
        with self.connect() as c:
            r=c.execute('SELECT payload_text,digest FROM moex419.variant WHERE id=%s',(x['variant'],)).fetchone()
            need(r,'variant not found');v=self.decode(r)
            need(digest(v['manifest'])==v['variant'] and digest(v['adjusted'])==v['manifest']['adjustedHash'],'derived integrity failure')
            return v
